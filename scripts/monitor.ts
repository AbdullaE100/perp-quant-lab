// Standalone monitoring process. Runs independently of the trading loop and of
// any assistant wake-ups: every INTERVAL it snapshots decisions, trades, open
// positions and PnL to STATUS.md (overwritten) and appends a compact line to
// monitor-history.log. Run:  bun run scripts/monitor.ts
import { PrismaClient } from "../generated/prisma/client";
import { getPositions, getUsdtBalance } from "../binance";
import { MARKETS } from "../markets";
import { TEST_CAPITAL_USD, EXCHANGE_LEVERAGE } from "../config";
import { writeFileSync, appendFileSync } from "node:fs";

const prisma = new PrismaClient();
const INTERVAL_MS = 1000 * 60 * 10; // 10 minutes
const STATUS = new URL("../STATUS.md", import.meta.url).pathname;
const HISTORY = new URL("../monitor-history.log", import.meta.url).pathname;
const BINANCE_TO_NAME: Record<string, string> = Object.fromEntries(
  Object.entries(MARKETS).map(([n, m]) => [m.binanceSymbol, n])
);

async function snapshot() {
  const [invocations, toolCalls, positions, bal] = await Promise.all([
    prisma.invocations.count(),
    prisma.toolCalls.findMany({ orderBy: { createdAt: "desc" }, take: 200 }),
    getPositions().catch(() => []),
    getUsdtBalance().catch(() => ({ balance: 0, available: 0 })),
  ]);

  const opens = toolCalls.filter((t) => t.toolCallType === "CREATE_POSITION");
  const closes = toolCalls.filter((t) => t.toolCallType === "CLOSE_POSITION");
  const last24hOpens = opens.filter((t) => t.createdAt.getTime() > Date.now() - 864e5).length;

  const unrealized = positions.reduce((s, p) => s + p.unrealizedPnl, 0);
  const marginUsed = positions.reduce((s, p) => s + Math.abs(p.notional), 0) / EXCHANGE_LEVERAGE;
  const accountValue = TEST_CAPITAL_USD + unrealized;

  const posLines = positions.length
    ? positions.map((p) => {
        const name = BINANCE_TO_NAME[p.symbol] ?? p.symbol;
        const dir = p.positionAmt > 0 ? "LONG" : "SHORT";
        return `| ${name} | ${dir} | ${Math.abs(p.positionAmt)} | ${p.entryPrice} | ${p.unrealizedPnl.toFixed(2)} | ${p.liquidationPrice} |`;
      }).join("\n")
    : "| — | — | — | — | — | — |";

  const recent = toolCalls.slice(0, 8).map((t) => {
    const age = Math.round((Date.now() - t.createdAt.getTime()) / 60000);
    return `- ${age}m ago: ${t.toolCallType} ${t.metadata ?? ""}`;
  }).join("\n") || "- (none)";

  const stampMin = Math.round(Date.now() / 60000); // avoids new Date() locale churn
  const md = `# Live Status (auto-updated every 10 min)

_snapshot @ epoch-min ${stampMin}_

## Summary
- Invocations (cycles): **${invocations}**
- Trades opened total: **${opens.length}** · closed: **${closes.length}** · opened last 24h: **${last24hOpens}**
- Open positions: **${positions.length}**
- Testnet wallet balance: **${bal.balance.toFixed(2)} USDT**
- Scoped account value ($${TEST_CAPITAL_USD} + open PnL): **$${accountValue.toFixed(2)}**
- Open unrealized PnL: **$${unrealized.toFixed(2)}** · margin in use: ~$${marginUsed.toFixed(2)}

## Open positions
| Market | Side | Qty | Entry | uPnL | Liq |
|---|---|---|---|---|---|
${posLines}

## Recent actions
${recent}
`;
  writeFileSync(STATUS, md);
  appendFileSync(HISTORY, `min=${stampMin} cycles=${invocations} opens=${opens.length} closes=${closes.length} openPos=${positions.length} acctVal=${accountValue.toFixed(2)} uPnL=${unrealized.toFixed(2)}\n`);
  console.log(`[monitor] cycles=${invocations} opens=${opens.length} openPos=${positions.length} acctVal=$${accountValue.toFixed(2)} uPnL=$${unrealized.toFixed(2)}`);
}

await snapshot();
setInterval(() => { snapshot().catch((e) => console.error("[monitor] error:", e)); }, INTERVAL_MS);
