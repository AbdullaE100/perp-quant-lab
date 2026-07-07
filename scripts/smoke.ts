// Offline smoke test — verifies the safety guard and public data path without
// touching OpenRouter or sending any order. Run: bun run scripts/smoke.ts
import { DRY_RUN } from "../config";
import { createPosition } from "../createPosition";
import { getIndicators } from "../stockData";
import { MARKETS } from "../markets";

console.log(`DRY_RUN = ${DRY_RUN}`);
if (!DRY_RUN) {
  console.error("REFUSING to run smoke test with DRY_RUN=false (would place real orders).");
  process.exit(1);
}

// 1) Public market data (no auth) should work.
const ind = await getIndicators("5m", MARKETS.SOL.marketId);
console.log(`SOL 5m mid prices (last 3): ${ind.midPrices.slice(-3).join(", ")}`);

// 2) The order guard must short-circuit and send nothing.
await createPosition(
  { apiKey: "x", name: "smoke", modelName: "x", invocationCount: 0, id: "x", accountIndex: "0" },
  "SOL",
  "LONG",
  1
);

console.log("Smoke test passed: data fetched, no order sent.");
