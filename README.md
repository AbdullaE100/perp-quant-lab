# Perp Quant Lab

A research and live-trading stack for crypto perpetual futures, built around a single stubborn rule: **a strategy doesn't count until it survives out-of-sample, after fees.** Everything here — the backtester, the factor sweeps, the LLM experiments, the live Binance bot — exists to separate edges that are real from edges that only look real on a favourable stretch of history.

Most of what it found was negative. That turned out to be the point.

![Market-neutral momentum strategy versus Bitcoin, out-of-sample Sharpe 1.62](research/images/equity_curve.png)

---

## What the research actually found

Three questions got asked properly, with a strict train/test split and realistic taker costs (5 bps per side). The answers are worth stating up front, because they shaped everything downstream.

**1. One classic factor holds up: risk-adjusted cross-sectional momentum.**
Rank ~40 liquid perps each day by their trailing 14-day return divided by volatility, go long the top and short the bottom, dollar-neutral. Over 2022–2026 that returns an out-of-sample Sharpe of **1.62** (full-sample 1.32, t = 2.68), with a beta to Bitcoin of **−0.02** — genuinely market-neutral, not repackaged long exposure. It compounds to ~5× versus Bitcoin's ~2× over the same window. Dividing momentum by volatility, rather than using raw momentum, is what lifts the Sharpe from 0.9 to 1.6; the effect is not subtle.

![Out-of-sample Sharpe by factor variant](research/images/factor_comparison.png)

**2. Single-coin directional trading at 10× leverage is a liquidation machine.**
An exhaustive sweep — 936 configurations across 6 coins, 4 timeframes, and 8 signal families — found **zero** configs that paired a Sharpe above 1 with a drawdown shallower than −40%, and **zero** that survive 10× without being liquidated. The best-looking single-coin signal (an RSI mean-reversion on XRP, Sharpe 2.36) turns out to be one lucky quarter carrying four flat ones; its worst day is −39%, which liquidates a 10× account four times over. Honest maximum leverage on anything in that search: about 0.5–0.7×.

![936 single-coin configs by Sharpe and drawdown — none are both profitable and survivable at 10x](research/images/leverage_reality.png)

**3. The language model cannot predict direction — it can only recall.**
This one had a control most "AI trading" demos skip. The model was shown 192 out-of-sample market snapshots in two forms: *anonymized* (normalized path, scale-free indicators, no coin or date) and *labeled* (real coin, date, price). On anonymized snapshots its directional hit-rate was **48.4%** — worse than a coin flip — with an information coefficient of 0.005, i.e. none. On labeled snapshots it jumped to 53.9%. Split that by the model's training cutoff and the trick is exposed: on pre-cutoff dates it can *recall* what happened (56% hit-rate); on genuinely unseen 2026 dates it drops back to exactly **50%**. A one-line momentum rule (Sharpe 1.41) beat the model's honest predictions (0.88).

![LLM directional accuracy: anonymized vs labeled, split by training cutoff](research/images/llm_skill.png)

The takeaway the whole repo is organized around: **the edge lives in the systematic strategy, not in the model's judgement.** The LLM is useful for plumbing and monitoring. It is not an alpha source, and the experiment folder proves it rather than asserting it.

Full write-up with the equity curve and per-factor breakdown lives in [`research/`](research/).

---

## How it fits together

```
Binance klines ──► indicators / factors ──► strategy ──► order execution ──► Postgres
   (market data)     (EMA, RSI, MACD,        (trend or   (Binance USDⓈ-M     (invocations,
                      ATR, XS-momentum)       factor)      testnet or live)    trades, PnL)
                                                                                    │
                                                              dashboard ◄───────────┘
                                                          (Express API + React)
```

- **Exchange adapter** ([`binance.ts`](binance.ts)) — a thin HMAC-signed REST client. Klines, balances, positions, market orders, leverage. No SDK dependency.
- **Strategies** — a systematic trend-follower and the market-neutral cross-sectional momentum book ([`scripts/crossmom.ts`](scripts/crossmom.ts)). An optional LLM layer ([`index.ts`](index.ts)) can drive discretionary decisions, but the research above is the reason it's optional.
- **Safety rails** — a global `DRY_RUN` switch that blocks every order, a hard notional cap independent of what any strategy requests, and a drawdown floor that flattens and halts.
- **Persistence & dashboard** — Prisma + Postgres record every decision; a small Express API and React front-end plot the equity curve and recent activity.

The default posture is paranoid on purpose. `DRY_RUN` defaults to on, the exchange defaults to testnet, and leverage is capped in code, not left to the model's discretion.

---

## Quickstart

Requires [Bun](https://bun.com). Postgres is bundled — no system install needed.

```bash
bun install
cp .env.example .env          # fill in Binance testnet + OpenAI keys

bun run scripts/db.ts &       # start the local embedded Postgres (port 5433)
bunx prisma migrate deploy    # apply schema
bunx prisma generate          # generate the client
bun run scripts/seed.ts       # seed one agent row
```

Then, in order of increasing commitment:

```bash
# Nothing leaves the machine. Full decision loop, orders only logged.
DRY_RUN=true bun run index.ts

# Place the market-neutral book on testnet (fake money, cannot be liquidated at 1x).
bun run scripts/crossmom.ts            # preview the ranking + target book
bun run scripts/crossmom.ts --execute  # send the orders

# Live dashboard at http://localhost:5173
bun run backend.ts &
cd frontend && bun install && bun run dev
```

Keys go in `.env`, which is gitignored. Testnet keys come from [testnet.binancefuture.com](https://testnet.binancefuture.com) and trade fake USDT.

---

## Reproducing the research

The `research/` folder is self-contained Python (numpy + pandas). Data is fetched fresh from Binance's public API, so nothing stale is committed.

```bash
python3 research/fetch.py          # 40-coin daily panel + funding
python3 research/fetch_hourly.py   # hourly majors for the single-coin study

python3 research/backtest.py       # cross-sectional factor sweep, IS vs OOS
python3 research/backtest2.py      # survivors: vol-scaling, blends, cost curves
python3 research/sweep.py --signal mom   # single-coin grid for one signal family
python3 research/robust.py --coin ETHUSDT --tf 4h --signal mom_vt --p L=168  # walk-forward + cross-coin

python3 research/build_cases.py    # build the LLM prediction test set (leakage-proof)
python3 research/score.py --pred research/pred_anon.json --arm anon
```

Open [`research/edge-report.html`](research/edge-report.html) in a browser for the visual summary.

---

## Layout

```
index.ts              LLM decision loop (optional discretionary layer)
binance.ts            signed REST client for Binance USDⓈ-M futures
config.ts             env-driven config + the safety switches
markets.ts            tradable universe + lot/precision rules
indicators.ts         EMA, RSI, MACD, ATR (Wilder), mid-price
stockData.ts          klines → indicator sets
createPosition.ts     order placement (notional cap, DRY_RUN guard)
cancelOrder.ts        per-symbol and flatten-all closes
prompt.ts             the strategy the LLM is asked to follow
scripts/
  db.ts               embedded Postgres launcher
  seed.ts             seed an agent row
  crossmom.ts         market-neutral cross-sectional momentum book
  monitor.ts          standalone status snapshotter (STATUS.md)
research/             the backtests, sweeps, and LLM experiments
frontend/             React dashboard
prisma/               schema + migrations
backend.ts            read-only API for the dashboard
```

---

## Honest limitations

Nothing here is a money printer, and the code says so in more places than the marketing usually does.

- The winning factor is **regime-dependent**. Split its out-of-sample run into thirds and the Sharpes are 0.34, 3.00, −0.97 — it is in a drawdown as of mid-2026. Momentum crashes are a known failure mode, not a bug.
- The backtest universe is **survivorship-biased** (only currently-listed perps), which flatters historical returns.
- Costs model taker fees but not funding carry or slippage on thinner alts, so live net will run below the paper number.
- A backtest is a hypothesis. The only evidence that counts is a forward paper-trade on testnet, which is exactly what the live bot is for.

Started from [hkirat/ai-trading-agent](https://github.com/hkirat/ai-trading-agent) and rebuilt around Binance and the research pipeline.

## License

MIT. See [LICENSE](LICENSE).
