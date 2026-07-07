
// @params{period} - The period for which the EMA is being calculated

// A single OHLC candle. Kept local so the indicators have no exchange-SDK
// dependency — they operate on plain numbers.
export interface Candle {
    open: number;
    high: number;
    low: number;
    close: number;
}

export function getEma(prices: number[], period: number): number[] {
    const multiplier = 2 / (period + 1);
    
    if (prices.length < period) {
        throw new Error("Not enough prices provided");
    }

    // Calculate initial SMA
    let sma = 0;
    for (let i = 0; i < period; i++) {
        sma += (prices[i] ?? 0);
    }
    sma /= period;

    const emas = [sma];
    
    // Calculate EMA for remaining prices
    for (let i = period; i < prices.length; i++) {
        const ema = (emas[emas.length - 1] ?? 0) * (1 - multiplier) + (prices[i] ?? 0) * multiplier;
        emas.push(ema);
    }
    
    return emas;
}

export function getMidPrices(candlesticks: Candle[]) {
    return candlesticks.map(({open, close}) => Number(((open + close) / 2).toFixed(3)));
}

// macd => ema12 = 38 points, ema26 = 24 points
export function getMacd(prices: number[]) {

    const ema26 = getEma(prices, 26); // [].length = 24
    let ema12 = getEma(prices, 12); // [].length = 38

    ema12 = ema12.slice(-ema26.length);

    const macd = ema12.map((_, index) => (ema12[index] ?? 0) - (ema26[index] ?? 0));
    return macd
}

// RSI (Wilder's smoothing). Returns one value per price after the warmup period.
export function getRsi(prices: number[], period = 14): number[] {
    if (prices.length < period + 1) {
        throw new Error("Not enough prices provided");
    }
    let avgGain = 0;
    let avgLoss = 0;
    for (let i = 1; i <= period; i++) {
        const change = (prices[i] ?? 0) - (prices[i - 1] ?? 0);
        if (change > 0) avgGain += change; else avgLoss -= change;
    }
    avgGain /= period;
    avgLoss /= period;

    const rsis = [avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss)];
    for (let i = period + 1; i < prices.length; i++) {
        const change = (prices[i] ?? 0) - (prices[i - 1] ?? 0);
        avgGain = (avgGain * (period - 1) + Math.max(change, 0)) / period;
        avgLoss = (avgLoss * (period - 1) + Math.max(-change, 0)) / period;
        rsis.push(avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss));
    }
    return rsis;
}

// ATR (Wilder's smoothing) from OHLC candles. Returns the latest ATR value.
export function getAtr(candlesticks: Candle[], period = 14): number {
    if (candlesticks.length < period + 1) {
        throw new Error("Not enough candles provided");
    }
    const trs: number[] = [];
    for (let i = 1; i < candlesticks.length; i++) {
        const c = candlesticks[i]!;
        const prevClose = candlesticks[i - 1]!.close;
        trs.push(Math.max(
            c.high - c.low,
            Math.abs(c.high - prevClose),
            Math.abs(c.low - prevClose),
        ));
    }
    let atr = trs.slice(0, period).reduce((a, b) => a + b, 0) / period;
    for (let i = period; i < trs.length; i++) {
        atr = (atr * (period - 1) + (trs[i] ?? 0)) / period;
    }
    return atr;
}