import { createOpenAI } from '@ai-sdk/openai';
import { streamText } from 'ai';
import { z } from 'zod';
import { PROMPT } from './prompt';
import { type Account } from './accounts';
import { getIndicators } from './stockData';
import { getOpenPositions } from './openPositions';
import { MARKETS } from './markets';
import { createPosition } from './createPosition';
import { closePosition } from './cancelOrder';
import { PrismaClient, ToolCallType } from './generated/prisma/client';
import { getPortfolio } from './getPortfolio';
import { EXCHANGE_LEVERAGE, MAX_CONCURRENT_POSITIONS, TEST_CAPITAL_USD } from './config';
const prisma = new PrismaClient();

export const invokeAgent = async (account: Account) => {
  const openai = createOpenAI({
    apiKey: process.env['OPENAI_API_KEY'] ?? '',
  });

  const formatTf = (label: string, ind: Awaited<ReturnType<typeof getIndicators>>) => `
    ${label}:
    Last close - ${ind.lastClose}
    Mid prices - [${ind.midPrices.join(",")}]
    EMA20 - [${ind.ema20s.join(",")}]
    EMA50 (latest) - ${ind.ema50}
    MACD - [${ind.macd.join(",")}]
    RSI14 - [${ind.rsi.join(",")}]
    ATR14 - ${ind.atr} (${ind.atrPct}% of price)`;

  // Deterministic market order; a single market's data failure must not kill
  // the invocation — the prompt tells the model to skip unavailable markets.
  const marketBlocks = await Promise.all(Object.keys(MARKETS).map(async marketSlug => {
    try {
      const intradayIndicators = await getIndicators("15m", MARKETS[marketSlug as keyof typeof MARKETS].binanceSymbol);
      const longTermIndicators = await getIndicators("1h", MARKETS[marketSlug as keyof typeof MARKETS].binanceSymbol);
      return `
    MARKET - ${marketSlug}${formatTf("Entry timing (15m candles) (oldest → latest)", intradayIndicators)}
${formatTf("Trend regime (1h candles) (oldest → latest)", longTermIndicators)}
`;
    } catch (err) {
      console.error(`Indicator fetch failed for ${marketSlug}:`, err);
      return `
    MARKET - ${marketSlug}
    DATA UNAVAILABLE — do not trade this market this invocation.
`;
    }
  }));
  const ALL_INDICATOR_DATA = marketBlocks.join("");
  
  const portfolio = await getPortfolio(account);
  console.log(`Real testnet USDT balance: ${portfolio.total} (strategy sized against $${TEST_CAPITAL_USD} test capital)`);

  const openPositions = await getOpenPositions(account.apiKey, account.accountIndex);

  // Scope the account to TEST_CAPITAL_USD so the strategy sizes for the test
  // slice, not the full testnet balance. Account value = test capital + open
  // PnL; available cash = test capital − margin tied up in open positions.
  const positionsForCalc = openPositions ?? [];
  const unrealizedPnl = positionsForCalc.reduce((s, p) => s + Number(p.unrealizedPnl || 0), 0);
  const marginUsed = positionsForCalc.reduce((s, p) => s + Number(p.positionValue || 0), 0) / EXCHANGE_LEVERAGE;
  const accountValue = TEST_CAPITAL_USD + unrealizedPnl;
  const availableCash = Math.max(0, TEST_CAPITAL_USD - marginUsed);
  const modelInvocation = await prisma.invocations.create({
    data: {
      modelId: account.id,
      response: "",
    },
  });
  // The model is stateless: without its own action history it cannot obey the
  // no-revenge-re-entry rule or know when it entered. Pull recent tool calls.
  const recentToolCalls = await prisma.toolCalls.findMany({
    where: {
      invocation: { modelId: account.id },
      createdAt: { gte: new Date(Date.now() - 1000 * 60 * 60 * 48) },
    },
    orderBy: { createdAt: "desc" },
    take: 20,
  });
  const RECENT_ACTIONS = recentToolCalls.length
    ? recentToolCalls.map(tc => {
        const ageMin = Math.round((Date.now() - tc.createdAt.getTime()) / 60000);
        return `  - ${ageMin} min ago: ${tc.toolCallType}${tc.metadata ? ` ${tc.metadata}` : ""}`;
      }).join("\n")
    : "  (none in the last 48h)";

  // Function replacements: a plain string replacement would interpret `$$`/`$&`
  // patterns inside injected values (prices, JSON) and corrupt the prompt.
  const fill = (template: string, values: Record<string, string>) =>
    Object.entries(values).reduce((acc, [k, v]) => acc.replace(`{{${k}}}`, () => v), template);

  const enrichedPrompt = fill(PROMPT, {
    INVOKATION_TIMES: account.invocationCount.toString(),
    OPEN_POSITIONS: openPositions?.map((position) => `${position.symbol} ${position.position} ${position.sign}`).join(", ") ?? "",
    PORTFOLIO_VALUE: `$${accountValue.toFixed(2)}`,
    ALL_INDICATOR_DATA,
    AVAILABLE_CASH: `$${availableCash.toFixed(2)}`,
    CURRENT_ACCOUNT_VALUE: `$${accountValue.toFixed(2)}`,
    CURRENT_ACCOUNT_POSITIONS: JSON.stringify(openPositions),
    RECENT_ACTIONS,
    STARTING_CAPITAL: `$${TEST_CAPITAL_USD.toFixed(2)}`,
    DRAWDOWN_FLOOR: `$${(TEST_CAPITAL_USD * 0.94).toFixed(2)}`,
    MAX_POSITIONS: MAX_CONCURRENT_POSITIONS.toString(),
  })

  console.log(enrichedPrompt)

  const response = streamText({
    model: openai(account.modelName),
    prompt: enrichedPrompt,
    // Max reasoning depth for gpt-5.5 (accepted: none|minimal|low|medium|high|xhigh).
    providerOptions: { openai: { reasoningEffort: 'xhigh' } },
    tools: {
      createPosition: {
        description: 'Open a position in the given market',
        inputSchema: z.object({
          symbol: z.enum(Object.keys(MARKETS)).describe('The symbol to open the position at'),
          side: z.enum(["LONG", "SHORT"]),
          quantity: z.number().describe('The quantity of the position to open.'),
        }),
        execute: async ({ symbol, side, quantity }) => {
          // NOTE: the upstream repo deliberately inverted the AI's side here
          // ("do the opposite of what the AI infers"). That has been removed so
          // the executed trade matches the model's decision. Re-add the flip if
          // you actually want the fade-the-AI strategy.
          await createPosition(account, symbol, side, quantity);
          await prisma.toolCalls.create({
            data: {
              invocationId: modelInvocation.id,
              toolCallType: ToolCallType.CREATE_POSITION,
              metadata: JSON.stringify({ symbol, side, quantity }),
            },
          });
          return `Position opened successfully for ${quantity} ${symbol}`;
        },
      },
      closePosition: {
        description: 'Close one open position, identified by its market symbol',
        inputSchema: z.object({
          symbol: z.enum(Object.keys(MARKETS)).describe('The market whose position to close'),
        }),
        execute: async ({ symbol }) => {
          await closePosition(account, symbol);
          await prisma.toolCalls.create({
            data: {
              invocationId: modelInvocation.id,
              toolCallType: ToolCallType.CLOSE_POSITION,
              metadata: JSON.stringify({ symbol }),
            },
          });
          return `Position closed for ${symbol}`;
        },
      },
    },
  });

  await response.consumeStream();
  await prisma.models.update({
    where: { id: account.id },
    data: { invocationCount: { increment: 1 } },
  });
  await prisma.invocations.update({
    where: { id: modelInvocation.id },
    data: { response: (await response.text).trim() },
  });
  return response.text;
};

async function main() {
    const models = await prisma.models.findMany();

    for (const model of models) {
        // One model's failure (API hiccup, LLM error) must not kill the loop
        // or block the other models.
        try {
            await invokeAgent({
                apiKey: model.lighterApiKey,
                modelName: model.openRoutermodelName,
                name: model.name,
                invocationCount: model.invocationCount,
                id: model.id,
                accountIndex: model.accountIndex
            });
        } catch (err) {
            console.error(`invokeAgent failed for model "${model.name}":`, err);
        }
    }
}

setInterval(() => {
    main().catch((err) => console.error("main() failed:", err));
}, 1000 * 60 * 5);

main().catch((err) => console.error("main() failed:", err));