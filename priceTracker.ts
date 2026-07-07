// Logs the SCOPED account value (TEST_CAPITAL + open unrealized PnL) to the
// portfolioSize table every 2 minutes, so the dashboard chart tracks the $100
// test slice rather than the full testnet wallet balance.
import { getPositions } from "./binance";
import { TEST_CAPITAL_USD } from "./config";
import { PrismaClient } from "./generated/prisma/client";
const prisma = new PrismaClient();

async function record() {
    const models = await prisma.models.findMany();
    const unrealized = (await getPositions()).reduce((s, p) => s + p.unrealizedPnl, 0);
    const scopedValue = (TEST_CAPITAL_USD + unrealized).toFixed(2);
    for (const model of models) {
        await prisma.portfolioSize.create({
            data: { modelId: model.id, netPortfolio: scopedValue },
        });
    }
    console.log(`[priceTracker] logged scoped account value $${scopedValue}`);
}

record().catch((e) => console.error("[priceTracker] error:", e));
setInterval(() => record().catch((e) => console.error("[priceTracker] error:", e)), 1000 * 60 * 2);
