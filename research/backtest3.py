"""Decompose the winning edge (vol-scaled XS-momentum 14d): long vs short leg,
market-neutrality (corr to BTC), and export equity curves for visualization."""
import numpy as np, pandas as pd, json
px = pd.read_csv("research/prices.csv", index_col=0, parse_dates=True).sort_index()
rets = px.pct_change(); ANN=np.sqrt(365); vol=rets.rolling(30).std()
FEE=0.0005
n=len(px); split=int(n*0.7); is_i,oos_i=px.index[:split],px.index[split:]

sig=(px.shift(1)/px.shift(15)-1)/vol.shift(1)     # vol-scaled 14d momentum

def rank_w(s, side="both"):
    r=s.rank(axis=1); r=r.sub(r.mean(axis=1),axis=0)
    w=r.div(r.abs().sum(axis=1),axis=0)*2.0
    w=w.fillna(0.0)
    if side=="long": w=w.clip(lower=0)
    if side=="short": w=w.clip(upper=0)
    return w
def perf(w):
    fwd=rets.shift(-1); gross=(w*fwd).sum(axis=1)
    tovr=w.diff().abs().sum(axis=1).fillna(0)
    return (gross-tovr*FEE).dropna()
def stats(s):
    if len(s)<20 or s.std()==0: return (0,0)
    return (s.mean()/s.std()*ANN, s.mean()/(s.std()/np.sqrt(len(s))))

both=perf(rank_w(sig,"both")); lng=perf(rank_w(sig,"long")); sht=perf(rank_w(sig,"short"))
btc=rets["BTCUSDT"].reindex(both.index)
print("Leg decomposition (OOS, net 5bps):")
for nm,s in [("long+short",both),("long-only",lng),("short-only",sht)]:
    o=stats(s.reindex(oos_i).dropna()); print(f"  {nm:<12} OOS Sharpe {o[0]:>5.2f}  t {o[1]:>5.2f}")
print(f"\nMarket-neutrality: corr(strategy, BTC daily ret) = {both.corr(btc):.3f}")
print(f"Beta to BTC = {(both.cov(btc)/btc.var()):.3f}")

# equity curves (cumulative, net)
eq=(1+both).cumprod()
bench=(1+btc.reindex(both.index).fillna(0)).cumprod()
out={"dates":[d.strftime("%Y-%m-%d") for d in both.index],
     "strategy":[round(x,4) for x in eq.tolist()],
     "btc":[round(x,4) for x in bench.tolist()],
     "split_date":is_i[-1].strftime("%Y-%m-%d"),
     "full_sharpe":round(stats(both)[0],2),"full_t":round(stats(both)[1],2),
     "oos_sharpe":round(stats(both.reindex(oos_i).dropna())[0],2)}
json.dump(out,open("research/equity.json","w"))
print(f"\nFull-sample: Sharpe {out['full_sharpe']}  t {out['full_t']}  | total return {eq.iloc[-1]:.2f}x vs BTC {bench.iloc[-1]:.2f}x")
print("exported research/equity.json")
