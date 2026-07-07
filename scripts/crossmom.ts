// Market-neutral cross-sectional momentum — the ONLY approach that survived the
// research (vs. every single-coin/10x config that liquidates). Long the top-2 by
// 7-day return, short the bottom-2, dollar-neutral, 1x gross. Cannot liquidate.
//   bun run scripts/crossmom.ts            (preview only)
//   bun run scripts/crossmom.ts --execute  (place testnet orders)
import { getKlines, getMarkPrice, getPositions, placeMarketOrder, setLeverage } from "../binance";
import { DRY_RUN } from "../config";

// 6-coin universe with testnet lot precision + min notional.
const UNIVERSE = [
  { name: "BTC", sym: "BTCUSDT", step: 0.001, prec: 3, min: 50 },
  { name: "ETH", sym: "ETHUSDT", step: 0.001, prec: 3, min: 20 },
  { name: "SOL", sym: "SOLUSDT", step: 0.01, prec: 2, min: 5 },
  { name: "BNB", sym: "BNBUSDT", step: 0.01, prec: 2, min: 5 },
  { name: "XRP", sym: "XRPUSDT", step: 0.1, prec: 1, min: 5 },
  { name: "DOGE", sym: "DOGEUSDT", step: 1, prec: 0, min: 5 },
];

const EQUITY = 400;               // demo book size (testnet); gross = EQUITY at 1x
const LEG = EQUITY / 4;           // 4 legs (2 long, 2 short), $100 each
const EXECUTE = process.argv.includes("--execute");

function roundQty(notional: number, price: number, step: number, prec: number) {
  return Number((Math.floor(notional / price / step) * step).toFixed(prec));
}

// 1) signal: trailing 7-day return per coin
const scored = [];
for (const c of UNIVERSE) {
  const kl = await getKlines(c.sym, "1d", 9);
  const ret7 = kl[kl.length - 1]!.close / kl[kl.length - 8]!.close - 1;
  scored.push({ ...c, ret7, price: kl[kl.length - 1]!.close });
}
scored.sort((a, b) => b.ret7 - a.ret7);

const longs = scored.slice(0, 2).map((c) => ({ ...c, side: "LONG" as const }));
const shorts = scored.slice(-2).map((c) => ({ ...c, side: "SHORT" as const }));
const book = [...longs, ...shorts];

console.log("=== 7-day return ranking ===");
scored.forEach((c, i) => {
  const tag = i < 2 ? "LONG " : i >= scored.length - 2 ? "SHORT" : "  -  ";
  console.log(`  ${tag} ${c.name.padEnd(4)} 7d=${(c.ret7 * 100).toFixed(1).padStart(6)}%  px=${c.price}`);
});

console.log(`\n=== target book (dollar-neutral, $${LEG}/leg, 1x gross $${EQUITY}) ===`);
const orders = book.map((c) => {
  const qty = roundQty(LEG, c.price, c.step, c.prec);
  const notional = qty * c.price;
  return { ...c, qty, notional };
});
orders.forEach((o) =>
  console.log(`  ${o.side} ${o.qty} ${o.sym}  (~$${o.notional.toFixed(0)}${o.notional < o.min ? "  ⚠ below min!" : ""})`)
);
const net = orders.reduce((s, o) => s + (o.side === "LONG" ? o.notional : -o.notional), 0);
console.log(`  net exposure: $${net.toFixed(0)} (target ~0)`);

if (!EXECUTE) {
  console.log("\nPreview only. Re-run with --execute to place testnet orders.");
  process.exit(0);
}
if (DRY_RUN) {
  console.log("\nDRY_RUN=true — set DRY_RUN=false to place real testnet orders.");
  process.exit(0);
}

console.log("\n=== executing on testnet (1x leverage) ===");
for (const o of orders) {
  if (o.notional < o.min) { console.log(`  skip ${o.sym}: below min notional`); continue; }
  await setLeverage(o.sym, 1);
  const resp = await placeMarketOrder(o.sym, o.side === "LONG" ? "BUY" : "SELL", o.qty.toString());
  console.log(`  ${o.side} ${o.qty} ${o.sym} -> orderId=${resp.orderId} status=${resp.status}`);
}
await new Promise((r) => setTimeout(r, 1500));
console.log("\n=== resulting positions ===");
console.log(JSON.stringify(await getPositions(), null, 1));
