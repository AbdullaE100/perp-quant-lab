import type { Account } from "./accounts";
import { DRY_RUN, EXCHANGE_LEVERAGE, MAX_CONCURRENT_POSITIONS, MAX_NOTIONAL_USD } from "./config";
import { MARKETS, type MarketSymbol } from "./markets";
import { getMarkPrice, getPositions, placeMarketOrder, setLeverage } from "./binance";

// Rounds a quantity DOWN to the symbol's lot step and formats to its precision.
function roundQty(quantity: number, step: number, precision: number): number {
    const rounded = Math.floor(quantity / step) * step;
    return Number(rounded.toFixed(precision));
}

export async function createPosition(_account: Account, symbol: string, side: "LONG" | "SHORT", quantity: number) {
    const market = MARKETS[symbol as MarketSymbol];
    if (!market) {
        console.error(`createPosition: unknown market "${symbol}" — skipping`);
        return;
    }

    // Enforce the concurrent-position cap and no-duplicate-symbol rule in code,
    // independent of the model.
    const openPositions = await getPositions();
    if (openPositions.some((p) => p.symbol === market.binanceSymbol)) {
        console.warn(`Skip ${side} ${symbol}: a position on ${symbol} is already open.`);
        return;
    }
    if (openPositions.length >= MAX_CONCURRENT_POSITIONS) {
        console.warn(`Skip ${side} ${symbol}: already at max ${MAX_CONCURRENT_POSITIONS} concurrent positions.`);
        return;
    }

    const price = await getMarkPrice(market.binanceSymbol);

    // Hard notional cap enforced in code, independent of the model. Clamp size
    // down so quantity * price never exceeds MAX_NOTIONAL_USD.
    let qty = quantity;
    if (qty * price > MAX_NOTIONAL_USD) {
        qty = MAX_NOTIONAL_USD / price;
        console.warn(`Notional cap: requested ${quantity} ${symbol} ($${(quantity * price).toFixed(0)}) clamped to ${qty.toFixed(4)} ($${MAX_NOTIONAL_USD}).`);
    }

    qty = roundQty(qty, market.qtyStep, market.qtyPrecision);
    const notional = qty * price;

    if (qty <= 0 || notional < market.minNotional) {
        console.warn(`Skip ${side} ${symbol}: size ${qty} (notional $${notional.toFixed(2)}) below exchange minimum $${market.minNotional}.`);
        return;
    }

    if (DRY_RUN) {
        console.log(`[DRY_RUN] Would open ${side} ${qty} ${market.binanceSymbol} (~$${notional.toFixed(2)} @ ${price}). No order sent.`);
        return;
    }

    await setLeverage(market.binanceSymbol, EXCHANGE_LEVERAGE);
    const binanceSide = side === "LONG" ? "BUY" : "SELL";
    const response = await placeMarketOrder(market.binanceSymbol, binanceSide, qty.toString());
    console.log(`Opened ${side} ${qty} ${market.binanceSymbol}:`, JSON.stringify({ orderId: response.orderId, status: response.status, avgPrice: response.avgPrice }));
}
