// Model-facing market names (used in the prompt and the tool enum) mapped to
// their Binance USDⓈ-M Futures contract + precision filters (from testnet
// exchangeInfo). qtyStep/qtyPrecision round order size; minNotional is the
// exchange floor below which an order is rejected.
//
// BTC (min $50) and ETH (min $20) are intentionally excluded for a $100 test —
// formula-sized positions rarely reach their minimum notional. Add them back if
// TEST_CAPITAL_USD is raised well above $100.
export const MARKETS = {
    "SOL":  { binanceSymbol: "SOLUSDT",  qtyStep: 0.01,  qtyPrecision: 2, minNotional: 5 },
    "BNB":  { binanceSymbol: "BNBUSDT",  qtyStep: 0.01,  qtyPrecision: 2, minNotional: 5 },
    "XRP":  { binanceSymbol: "XRPUSDT",  qtyStep: 0.1,   qtyPrecision: 1, minNotional: 5 },
    "DOGE": { binanceSymbol: "DOGEUSDT", qtyStep: 1,     qtyPrecision: 0, minNotional: 5 },
    "ADA":  { binanceSymbol: "ADAUSDT",  qtyStep: 1,     qtyPrecision: 0, minNotional: 5 },
    "AVAX": { binanceSymbol: "AVAXUSDT", qtyStep: 1,     qtyPrecision: 0, minNotional: 5 },
    "LINK": { binanceSymbol: "LINKUSDT", qtyStep: 0.01,  qtyPrecision: 2, minNotional: 5 },
    "SUI":  { binanceSymbol: "SUIUSDT",  qtyStep: 0.1,   qtyPrecision: 1, minNotional: 5 },
    "LTC":  { binanceSymbol: "LTCUSDT",  qtyStep: 0.001, qtyPrecision: 3, minNotional: 5 },
    "ZEC":  { binanceSymbol: "ZECUSDT",  qtyStep: 0.001, qtyPrecision: 3, minNotional: 5 },
    "HYPE": { binanceSymbol: "HYPEUSDT", qtyStep: 0.01,  qtyPrecision: 2, minNotional: 5 },
    "WLD":  { binanceSymbol: "WLDUSDT",  qtyStep: 1,     qtyPrecision: 0, minNotional: 5 },
    "APT":  { binanceSymbol: "APTUSDT",  qtyStep: 0.1,   qtyPrecision: 1, minNotional: 5 },
} as const;

export type MarketSymbol = keyof typeof MARKETS;
