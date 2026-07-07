import { getPositions } from "./binance";
import { MARKETS } from "./markets";

// Binance contract symbol (SOLUSDT) -> model-facing name (SOL).
const BINANCE_TO_NAME: Record<string, string> = Object.fromEntries(
    Object.entries(MARKETS).map(([name, m]) => [m.binanceSymbol, name])
);

// Returns open positions in the shape the prompt/index consume. Signature keeps
// the original (apiKey, accountIndex) args for call-site compatibility, but auth
// now comes from env inside the Binance client, so they are unused.
export async function getOpenPositions(_apiKey: string, _accountIndex: string) {
    const positions = await getPositions();
    return positions.map((p) => ({
        symbol: BINANCE_TO_NAME[p.symbol] ?? p.symbol,
        position: Math.abs(p.positionAmt).toString(),
        sign: p.positionAmt > 0 ? "LONG" : "SHORT",
        avgEntryPrice: p.entryPrice.toString(),
        positionValue: Math.abs(p.notional).toFixed(2),
        unrealizedPnl: p.unrealizedPnl.toFixed(2),
        realizedPnl: "0",
        liquidationPrice: p.liquidationPrice.toString(),
        totalFundingPaidOut: "0",
    }));
}
