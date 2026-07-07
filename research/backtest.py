"""Rigorous cross-sectional factor backtest on the crypto perp universe.
- Dollar-neutral long/short, rank-weighted.
- Strict IS (first 70%) / OOS (last 30%) split. OOS is the real result.
- Realistic taker cost: 5 bps per side * turnover.
- Reports annualized Sharpe (net), t-stat, turnover. sqrt(365) annualization.
"""
import numpy as np, pandas as pd

px = pd.read_csv("research/prices.csv", index_col=0, parse_dates=True).sort_index()
rets = px.pct_change()
FEE = 0.0005          # 5 bps taker per side (Binance futures)
ANN = np.sqrt(365)

def rank_weights(signal):
    """Cross-sectional rank -> demeaned -> gross exposure 2 (1 long / 1 short)."""
    r = signal.rank(axis=1)                       # 1..N per row
    r = r.sub(r.mean(axis=1), axis=0)             # demean -> dollar neutral
    gross = r.abs().sum(axis=1)
    w = r.div(gross, axis=0) * 2.0                # sum|w| = 2
    return w.fillna(0.0)

def evaluate(signal, name):
    w = rank_weights(signal)
    # position held over next day; align weights_t with returns_{t+1}
    fwd = rets.shift(-1)
    gross_ret = (w * fwd).sum(axis=1)
    turnover = w.diff().abs().sum(axis=1).fillna(0.0)
    cost = turnover * FEE
    net = gross_ret - cost
    return net.dropna(), turnover.mean(), name

def stats(series):
    if series.std() == 0 or len(series) < 20: return (0,0,0)
    sharpe = series.mean() / series.std() * ANN
    tstat = series.mean() / (series.std() / np.sqrt(len(series)))
    ann_ret = series.mean() * 365 * 100
    return (sharpe, tstat, ann_ret)

# ---- split ----
n = len(px); split = int(n * 0.70)
is_idx, oos_idx = px.index[:split], px.index[split:]
print(f"IS: {is_idx[0].date()}..{is_idx[-1].date()} ({len(is_idx)}d)  |  OOS: {oos_idx[0].date()}..{oos_idx[-1].date()} ({len(oos_idx)}d)")
print(f"Universe: {px.shape[1]} assets | cost {FEE*1e4:.0f}bps/side\n")

def signal_xsmom(L, skip=1):
    return px.shift(skip) / px.shift(skip + L) - 1
def signal_strev(L):
    return -(px / px.shift(L) - 1)

configs = []
for L in [7,14,30,60,90,120]: configs.append((f"XS-MOM {L}d", signal_xsmom(L)))
for L in [1,2,3,5,7]:         configs.append((f"ST-REV {L}d", signal_strev(L)))

rows=[]
for name, sig in configs:
    net, tovr, _ = evaluate(sig, name)
    is_s = stats(net.reindex(is_idx).dropna())
    oos_s = stats(net.reindex(oos_idx).dropna())
    rows.append((name, is_s[0], is_s[1], oos_s[0], oos_s[1], oos_s[2], tovr))

print(f"{'factor':<12} {'IS_Shrp':>8} {'IS_t':>6} | {'OOS_Shrp':>8} {'OOS_t':>6} {'OOS_ret%':>8} {'turn/d':>7}")
print("-"*66)
for r in sorted(rows, key=lambda x: -x[3]):
    print(f"{r[0]:<12} {r[1]:>8.2f} {r[2]:>6.2f} | {r[3]:>8.2f} {r[4]:>6.2f} {r[5]:>8.1f} {r[6]:>7.2f}")
