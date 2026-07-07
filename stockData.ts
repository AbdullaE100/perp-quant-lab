import { getAtr, getEma, getMacd, getMidPrices, getRsi } from "./indicators";
import { getKlines } from "./binance";

export interface IndicatorSet {
    lastClose: number;
    midPrices: number[];
    ema20s: number[];
    ema50: number;
    macd: number[];
    rsi: number[];
    atr: number;
    atrPct: number; // ATR as % of last close — volatility measure for sizing
}

// Adapts a Binance kline to the {open,high,low,close} shape the indicators expect.
// duration is any Binance kline interval (e.g. "15m", "1h").
export async function getIndicators(duration: string, binanceSymbol: string): Promise<IndicatorSet> {
    // 220 candles is plenty of warmup for EMA50 / RSI14 / ATR14 on both frames.
    const klines = await getKlines(binanceSymbol, duration, 220);
    const candles = klines.map((k) => ({ open: k.open, high: k.high, low: k.low, close: k.close })) as any[];
    const midPrices = getMidPrices(candles);
    const macd = getMacd(midPrices);
    const ema20s = getEma(midPrices, 20);
    const ema50s = getEma(midPrices, 50);
    const rsis = getRsi(midPrices, 14);
    const atr = getAtr(candles, 14);
    const lastClose = candles[candles.length - 1]?.close ?? 0;

    const round = (x: number) => Number(x.toFixed(4));
    return {
        lastClose: round(lastClose),
        midPrices: midPrices.slice(-10).map(round),
        ema20s: ema20s.slice(-10).map(round),
        ema50: round(ema50s[ema50s.length - 1] ?? 0),
        macd: macd.slice(-10).map(round),
        rsi: rsis.slice(-5).map(round),
        atr: round(atr),
        atrPct: round(lastClose ? (atr / lastClose) * 100 : 0),
    };
}
