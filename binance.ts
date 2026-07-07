// Minimal Binance USDⓈ-M Futures REST client (signed + public endpoints).
// Replaces the Lighter zk-rollup SDK. Auth is HMAC-SHA256 over the query
// string, per Binance's signed-endpoint spec.
import { createHmac } from "node:crypto";
import { BINANCE_API_KEY, BINANCE_BASE_URL, BINANCE_SECRET_KEY } from "./config";

export interface BinanceKline {
    openTime: number;
    open: number;
    high: number;
    low: number;
    close: number;
    volume: number;
}

export interface BinancePosition {
    symbol: string;        // e.g. SOLUSDT
    positionAmt: number;   // signed: + long, - short
    entryPrice: number;
    unrealizedPnl: number;
    liquidationPrice: number;
    notional: number;      // signed notional value
    leverage: number;
}

function sign(query: string): string {
    return createHmac("sha256", BINANCE_SECRET_KEY).update(query).digest("hex");
}

async function publicGet(path: string, params: Record<string, string | number>) {
    const qs = new URLSearchParams(
        Object.entries(params).map(([k, v]) => [k, String(v)] as [string, string])
    ).toString();
    const res = await fetch(`${BINANCE_BASE_URL}${path}?${qs}`);
    if (!res.ok) {
        throw new Error(`Binance GET ${path} failed: HTTP ${res.status} ${await res.text()}`);
    }
    return res.json();
}

async function signedRequest(
    method: "GET" | "POST" | "DELETE",
    path: string,
    params: Record<string, string | number> = {}
) {
    if (!BINANCE_API_KEY || !BINANCE_SECRET_KEY) {
        throw new Error("BINANCE_API_KEY / BINANCE_SECRET_KEY not set in environment");
    }
    const withMeta = { ...params, timestamp: Date.now(), recvWindow: 5000 };
    const query = new URLSearchParams(
        Object.entries(withMeta).map(([k, v]) => [k, String(v)] as [string, string])
    ).toString();
    const url = `${BINANCE_BASE_URL}${path}?${query}&signature=${sign(query)}`;
    const res = await fetch(url, { method, headers: { "X-MBX-APIKEY": BINANCE_API_KEY } });
    const body = await res.text();
    if (!res.ok) {
        throw new Error(`Binance ${method} ${path} failed: HTTP ${res.status} ${body}`);
    }
    return body ? JSON.parse(body) : {};
}

// ── Public market data ──────────────────────────────────────────────────────
export async function getKlines(symbol: string, interval: string, limit: number): Promise<BinanceKline[]> {
    const raw = (await publicGet("/fapi/v1/klines", { symbol, interval, limit })) as any[];
    // Binance kline: [openTime, open, high, low, close, volume, closeTime, ...]
    return raw.map((k) => ({
        openTime: k[0],
        open: Number(k[1]),
        high: Number(k[2]),
        low: Number(k[3]),
        close: Number(k[4]),
        volume: Number(k[5]),
    }));
}

export async function getMarkPrice(symbol: string): Promise<number> {
    const r = (await publicGet("/fapi/v1/premiumIndex", { symbol })) as any;
    return Number(r.markPrice);
}

// ── Account / positions ─────────────────────────────────────────────────────
export async function getUsdtBalance(): Promise<{ balance: number; available: number }> {
    const balances = (await signedRequest("GET", "/fapi/v2/balance")) as any[];
    const usdt = balances.find((b) => b.asset === "USDT");
    return {
        balance: usdt ? Number(usdt.balance) : 0,
        available: usdt ? Number(usdt.availableBalance) : 0,
    };
}

export async function getPositions(): Promise<BinancePosition[]> {
    const raw = (await signedRequest("GET", "/fapi/v2/positionRisk")) as any[];
    return raw
        .map((p) => ({
            symbol: p.symbol,
            positionAmt: Number(p.positionAmt),
            entryPrice: Number(p.entryPrice),
            unrealizedPnl: Number(p.unRealizedProfit),
            liquidationPrice: Number(p.liquidationPrice),
            notional: Number(p.notional),
            leverage: Number(p.leverage),
        }))
        .filter((p) => p.positionAmt !== 0);
}

// ── Trading ─────────────────────────────────────────────────────────────────
export async function setLeverage(symbol: string, leverage: number): Promise<void> {
    try {
        await signedRequest("POST", "/fapi/v1/leverage", { symbol, leverage });
    } catch (err) {
        // Non-fatal: leverage may already be set, or symbol may reject the value.
        console.warn(`setLeverage(${symbol}, ${leverage}) warning:`, String(err).slice(0, 160));
    }
}

export async function placeMarketOrder(
    symbol: string,
    side: "BUY" | "SELL",
    quantity: string,
    reduceOnly = false
): Promise<any> {
    const params: Record<string, string | number> = {
        symbol,
        side,
        type: "MARKET",
        quantity,
    };
    if (reduceOnly) params.reduceOnly = "true";
    return signedRequest("POST", "/fapi/v1/order", params);
}
