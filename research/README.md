# Research

Three studies, each with the same discipline: a strict in-sample / out-of-sample split, realistic taker costs (5 bps per side), and no metric reported that a random walk could have produced by luck. Everything is plain Python (numpy + pandas) and pulls its own data from Binance's public API.

## 1. Cross-sectional factor validation

`backtest.py`, `backtest2.py`, `backtest3.py`

Forty liquid perps, daily bars, 2022–2026. Each day the universe is ranked by a candidate signal; the strategy goes long the top and short the bottom, dollar-neutral, rank-weighted. Split is 70/30 in-sample/out-of-sample, and out-of-sample is the only number that gets to matter.

What survived:

| Signal | IS Sharpe | OOS Sharpe | Verdict |
|---|---|---|---|
| Vol-scaled cross-sectional momentum, 14d | 1.21 | **1.62** | keep |
| Raw cross-sectional momentum, 14d | 1.07 | 0.86 | weaker |
| Cross-sectional momentum, 30d | 1.32 | 0.01 | overfit |
| Short-term reversal, 1d | −1.49 | −3.04 | inverted |

Two results the data forced. Longer lookbacks overfit — 30-day momentum has the best in-sample Sharpe on the board and is dead out-of-sample. And the textbook short-term reversal factor has the *wrong sign* here: at daily frequency these perps continue rather than revert. Dividing momentum by trailing volatility is the single biggest improvement, taking the out-of-sample Sharpe from 0.86 to 1.62.

The winner is market-neutral in the literal sense — beta to Bitcoin −0.02 — and the alpha lives entirely in the long-minus-short spread. The long leg alone has a Sharpe of 0.05. Neither leg is worth trading by itself.

![Sharpe by leg: long-only, short-only, and combined](images/leg_decomposition.png)

## 2. Single-coin leverage sweep

`engine.py`, `sweep.py`, `robust.py`

A directional backtester for one coin at a time, with leverage and liquidation modeled explicitly. It reports the usual Sharpe and drawdown, plus the worst single-bar move and whether a 10× account would have been liquidated by it.

The grid: 6 coins × 4 timeframes × 8 signal families (momentum, MA cross, Donchian breakout, RSI and Bollinger mean-reversion, vol-filtered momentum, time-of-day), 936 configurations in total. Across all of them, the count of configs that combined a Sharpe above 1 with a drawdown shallower than −40% was zero, and the count that survived 10× without liquidation was also zero.

`robust.py` is the adversarial check: walk-forward folds, cross-coin generalization, and parameter-neighbor stability. Run it on any candidate and the pattern is consistent — a headline out-of-sample Sharpe carried by a single recent fold, sitting on top of a negative in-sample Sharpe. That shape is the fingerprint of overfitting to a favourable regime, not a durable edge.

## 3. Can the model predict?

`build_cases.py`, `show_cases.py`, `score.py`

The design that matters: two arms. The model is trained on historical prices, so showing it a dated snapshot lets it recall the future instead of predicting it. To separate skill from recall, each of 192 out-of-sample snapshots is presented two ways.

- **Anonymized** — normalized price path and scale-free indicators. No coin, no date, no absolute price. Even MACD is expressed as a percentage of price so the coin can't be inferred from scale.
- **Labeled** — the same, plus coin, date, and price.

The forward outcomes live in a separate file the prediction path never reads, so there is nothing to leak.

| Arm | Hit-rate | Information coefficient | Strategy Sharpe |
|---|---|---|---|
| Anonymized (skill) | 48.4% | 0.005 | 0.88 |
| Labeled (skill + recall) | 53.9% | 0.105 | 1.84 |
| Momentum baseline | — | — | 1.41 |

Split the labeled arm by the model's training cutoff and the mechanism is plain: on recallable pre-cutoff dates the hit-rate is 56%, and on genuinely unseen 2026 dates it falls to exactly 50%. The apparent skill is memory. On anonymized data, where memory is useless, the model is worse than a coin flip, and a one-line momentum rule beats it.

## Reproduce

```bash
python3 fetch.py            # 40-coin daily panel + funding
python3 fetch_hourly.py     # hourly majors
python3 backtest.py         # factor sweep
python3 sweep.py --signal mom
python3 build_cases.py      # LLM test set
python3 score.py --pred pred_anon.json --arm anon
```

`edge-report.html` is the visual summary — open it in a browser.

## Caveats

The universe is survivorship-biased (currently-listed perps only). Costs exclude funding and alt slippage. The winning factor is regime-dependent and was in a drawdown at the end of the sample. None of this is investment advice; it is a record of what did and didn't survive testing.
