// ── Exchange selection ──────────────────────────────────────────────────────
// This build targets Binance USDⓈ-M Futures (ported from the original Lighter
// integration). Testnet is fake money; mainnet is real.
export const BINANCE_TESTNET = process.env["BINANCE_TESTNET"] !== "false";
export const BINANCE_BASE_URL = BINANCE_TESTNET
  ? "https://testnet.binancefuture.com"
  : "https://fapi.binance.com";

export const BINANCE_API_KEY = process.env["BINANCE_API_KEY"] ?? "";
export const BINANCE_SECRET_KEY = process.env["BINANCE_SECRET_KEY"] ?? "";

// Legacy Lighter constants (unused by the Binance path, kept so any stray
// import still resolves).
export const API_KEY_INDEX = 2;
export const BASE_URL = BINANCE_BASE_URL;

// ── Safety ──────────────────────────────────────────────────────────────────
// When true (default) NO real orders are sent — the full decision loop runs and
// only logs what it WOULD do. Set DRY_RUN=false to actually place orders.
export const DRY_RUN = process.env["DRY_RUN"] !== "false";

// Capital the strategy is told it has, and sizes against. Keeps the bot to a
// small slice of the (much larger) testnet balance. Defaults to $100.
export const TEST_CAPITAL_USD = Number(process.env["TEST_CAPITAL_USD"] ?? "100");

// Hard ceiling on any single position's notional, enforced in code regardless
// of what the model requests: effective leverage never exceeds 2.5x capital.
export const MAX_NOTIONAL_USD = TEST_CAPITAL_USD * 2.5;

// Per-symbol leverage set on the exchange before ordering. Modest, so the
// liquidation price sits far away; the notional cap is the real risk control.
export const EXCHANGE_LEVERAGE = Number(process.env["EXCHANGE_LEVERAGE"] ?? "5");

// Max simultaneous open positions. Breadth (scanning many markets) is the safe
// way to raise trade frequency; this caps total concurrent exposure.
export const MAX_CONCURRENT_POSITIONS = Number(process.env["MAX_CONCURRENT_POSITIONS"] ?? "3");
