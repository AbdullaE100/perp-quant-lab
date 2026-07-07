import type { Account } from "./accounts";
import { getUsdtBalance } from "./binance";

// Real USDT wallet balance on the (testnet) futures account. Note: the strategy
// is sized against TEST_CAPITAL_USD in index.ts, not this raw balance.
export async function getPortfolio(_account: Account): Promise<{ total: string; available: string }> {
    const { balance, available } = await getUsdtBalance();
    return { total: balance.toFixed(2), available: available.toFixed(2) };
}
