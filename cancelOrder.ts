import type { Account } from "./accounts";
import { DRY_RUN } from "./config";
import { MARKETS } from "./markets";
import { getPositions, placeMarketOrder } from "./binance";

const round = (n: number, p: number) => Number(n.toFixed(p));

// Precision by Binance contract symbol, for rounding close quantities.
const precBySymbol: Record<string, number> = Object.fromEntries(
    Object.values(MARKETS).map((m) => [m.binanceSymbol, m.qtyPrecision])
);

// Closes ONE market's position (reduce-only market order). `symbol` is the
// model-facing name (e.g. "SOL").
export async function closePosition(_account: Account, symbol: string) {
    const market = MARKETS[symbol as keyof typeof MARKETS];
    if (!market) {
        console.error(`closePosition: unknown market "${symbol}"`);
        return;
    }
    const positions = await getPositions();
    const pos = positions.find((p) => p.symbol === market.binanceSymbol);
    if (!pos || pos.positionAmt === 0) {
        console.log(`closePosition: no open ${symbol} position to close.`);
        return;
    }

    if (DRY_RUN) {
        console.log(`[DRY_RUN] Would close ${pos.positionAmt > 0 ? "LONG" : "SHORT"} ${Math.abs(pos.positionAmt)} ${symbol}. No order sent.`);
        return;
    }

    const qty = round(Math.abs(pos.positionAmt), market.qtyPrecision);
    const closeSide = pos.positionAmt > 0 ? "SELL" : "BUY";
    const response = await placeMarketOrder(pos.symbol, closeSide, qty.toString(), true);
    console.log(`Closed ${symbol} (${closeSide} ${qty}):`, JSON.stringify({ orderId: response.orderId, status: response.status }));
}

// Closes ALL open positions with reduce-only market orders. Sequential + awaited
// so a stop-loss close actually completes and any error surfaces.
export async function cancelAllOrders(_account: Account) {
    const positions = await getPositions();

    if (DRY_RUN) {
        const summary = positions.map((p) => `${p.positionAmt > 0 ? "LONG" : "SHORT"} ${Math.abs(p.positionAmt)} ${p.symbol}`).join(", ") || "none";
        console.log(`[DRY_RUN] Would close ALL positions: ${summary}. No order sent.`);
        return;
    }

    for (const p of positions) {
        const precision = precBySymbol[p.symbol] ?? 3;
        const qty = round(Math.abs(p.positionAmt), precision);
        if (qty <= 0) continue;
        // Opposite side, reduceOnly so it can only shrink/close the position.
        const closeSide = p.positionAmt > 0 ? "SELL" : "BUY";
        const response = await placeMarketOrder(p.symbol, closeSide, qty.toString(), true);
        console.log(`Closed ${p.symbol} (${closeSide} ${qty}):`, JSON.stringify({ orderId: response.orderId, status: response.status }));
    }
}
