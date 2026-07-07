"""Pressure-test the survivors: short-term continuation, XS-momentum variants,
vol-scaling, blends. Cost sensitivity + sub-period robustness."""
import numpy as np, pandas as pd
px = pd.read_csv("research/prices.csv", index_col=0, parse_dates=True).sort_index()
rets = px.pct_change()
ANN = np.sqrt(365)
vol = rets.rolling(30).std()

def rank_w(sig, concentrated=None):
    r = sig.rank(axis=1)
    if concentrated:  # keep only top/bottom k, zero the middle
        k = concentrated
        hi = r.max(axis=1); lo = r.min(axis=1)
        keep = r.ge(r.rank(axis=1).apply(lambda x: x)) # placeholder
    r = r.sub(r.mean(axis=1), axis=0)
    w = r.div(r.abs().sum(axis=1), axis=0) * 2.0
    return w.fillna(0.0)

def quantile_w(sig, frac=0.3):
    """Long top frac, short bottom frac, equal weight, dollar neutral."""
    out = pd.DataFrame(0.0, index=sig.index, columns=sig.columns)
    for d,row in sig.iterrows():
        v = row.dropna()
        if len(v) < 6: continue
        k = max(1, int(len(v)*frac))
        hi = v.nlargest(k).index; lo = v.nsmallest(k).index
        out.loc[d, hi] = 1.0/k; out.loc[d, lo] = -1.0/k
    return out

def perf(w, fee):
    fwd = rets.shift(-1)
    gross = (w*fwd).sum(axis=1)
    tovr = w.diff().abs().sum(axis=1).fillna(0)
    return (gross - tovr*fee).dropna(), tovr.mean()

def stats(s):
    if len(s)<20 or s.std()==0: return (0,0)
    return (s.mean()/s.std()*ANN, s.mean()/(s.std()/np.sqrt(len(s))))

n=len(px); split=int(n*0.7)
is_i, oos_i = px.index[:split], px.index[split:]

sig_xsmom = lambda L: px.shift(1)/px.shift(1+L)-1
sig_stmom = lambda L: px/px.shift(L)-1          # continuation (flip of reversal)
# vol-scaled XS mom: momentum divided by vol (risk-adjusted momentum)
sig_xsmom_vs = lambda L: (px.shift(1)/px.shift(1+L)-1) / vol.shift(1)
# blend of 7+14 day momentum ranks
def sig_blend():
    a=(px.shift(1)/px.shift(8)-1).rank(axis=1); b=(px.shift(1)/px.shift(15)-1).rank(axis=1)
    return (a+b)/2

tests = [
 ("XS-MOM 14d rankLS", rank_w(sig_xsmom(14))),
 ("XS-MOM 14d volscl", rank_w(sig_xsmom_vs(14))),
 ("XS-MOM 14d q30",   quantile_w(sig_xsmom(14),0.3)),
 ("XS-MOM 7+14 blend", rank_w(sig_blend())),
 ("ST-MOM 3d",        rank_w(sig_stmom(3))),
 ("ST-MOM 5d",        rank_w(sig_stmom(5))),
 ("ST-MOM 7d",        rank_w(sig_stmom(7))),
]

print(f"{'strategy':<20}{'OOS_Shrp':>9}{'OOS_t':>7}{'IS_Shrp':>8}{'turn':>6} | net Sharpe @ cost")
print(f"{'':<20}{'':>9}{'':>7}{'':>8}{'':>6}   0bps  5bps  10bps")
print("-"*78)
for name,w in tests:
    line=[]
    for fee in [0.0,0.0005,0.001]:
        net,tovr=perf(w,fee); line.append(stats(net.reindex(oos_i).dropna())[0])
    net5,tovr=perf(w,0.0005)
    os_=stats(net5.reindex(oos_i).dropna()); is_=stats(net5.reindex(is_i).dropna())
    print(f"{name:<20}{os_[0]:>9.2f}{os_[1]:>7.2f}{is_[0]:>8.2f}{tovr:>6.2f} | {line[0]:>5.2f} {line[1]:>5.2f} {line[2]:>5.2f}")

# sub-period robustness of the leading candidate (XS-MOM 14d)
print("\nSub-period OOS robustness — XS-MOM 14d (5bps):")
net,_=perf(rank_w(sig_xsmom(14)),0.0005)
oos=net.reindex(oos_i).dropna()
for i,part in enumerate(np.array_split(oos,3)):
    s=stats(part); print(f"  OOS third {i+1} ({part.index[0].date()}..{part.index[-1].date()}): Sharpe {s[0]:>5.2f}")
# full-sample
full=stats(net.dropna()); print(f"  FULL sample Sharpe {full[0]:.2f} t {full[1]:.2f}")
