"""Build test cases for the 'can the AI predict?' experiment.
Each case: a market snapshot at time t (context the model sees) + the HIDDEN
forward return. Two context arms:
  - anon : normalized path + indicators, NO coin/date/absolute price (pattern skill)
  - label: same PLUS coin, date, absolute prices (allows memorization)
Horizon = 6 bars (24h on 4h). OOS window only (2025+). Deterministic sample.
"""
import json
import numpy as np, pandas as pd

COINS=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT"]
TF="4h"; CTX=24; H=6; N_PER_COIN=32
rng=np.random.default_rng(42)

def resample(df):
    return df.resample("4H").agg({"open":"first","high":"max","low":"min","close":"last","vol":"sum"}).dropna()
def ema(s,n): return s.ewm(span=n,adjust=False).mean()
def rsi(s,n=14):
    d=s.diff(); up=d.clip(lower=0); dn=(-d).clip(lower=0)
    return (100-100/(1+up.ewm(alpha=1/n,adjust=False).mean()/dn.ewm(alpha=1/n,adjust=False).mean().replace(0,np.nan)))
def atr(df,n=14):
    pc=df["close"].shift(1)
    tr=pd.concat([df["high"]-df["low"],(df["high"]-pc).abs(),(df["low"]-pc).abs()],axis=1).max(axis=1)
    return tr.ewm(alpha=1/n,adjust=False).mean()

cases=[]
cid=0
for coin in COINS:
    df=resample(pd.read_csv(f"research/hourly_{coin}.csv",index_col=0,parse_dates=True))
    df["rsi"]=rsi(df["close"]); df["ema20"]=ema(df["close"],20); df["ema50"]=ema(df["close"],50)
    df["macd"]=ema(df["close"],12)-ema(df["close"],26); df["atr"]=atr(df)
    oos=df[df.index>=pd.Timestamp("2025-01-01")]
    valid=[i for i in range(CTX, len(oos)-H)]
    pick=rng.choice(valid, size=min(N_PER_COIN,len(valid)), replace=False)
    for i in sorted(pick):
        w=oos.iloc[i-CTX:i+1]; t=w.iloc[-1]; c=w["close"].values
        fwd=oos["close"].iloc[i+H]/c[-1]-1
        norm=[round(x/c[0],4) for x in c[-CTX:]]         # normalized path (starts ~1)
        r6=c[-1]/c[-7]-1; r12=c[-1]/c[-13]-1; r24=c[-1]/c[-CTX]-1
        feats=dict(
            norm_path=norm,
            ret_6bar_pct=round(r6*100,2), ret_12bar_pct=round(r12*100,2), ret_24bar_pct=round(r24*100,2),
            rsi14=round(float(t["rsi"]),1),
            macd_pct=round(float(t["macd"]/t["close"]*100),3),   # normalized: no price-scale leak
            ema20_vs_ema50_pct=round((t["ema20"]/t["ema50"]-1)*100,2),
            atr_pct=round(float(t["atr"]/t["close"]*100),2),
        )
        cases.append(dict(
            id=cid, coin=coin, date=str(oos.index[i].date()),
            last_price=round(float(c[-1]),4),
            feats=feats,
            fwd_return_pct=round(float(fwd*100),3),
            base_mom=int(np.sign(r24)),          # momentum baseline: sign of 24-bar return
            base_rev=int(-np.sign(r6)),          # short-term reversal baseline
        ))
        cid+=1

# Split: contexts (what agents may see, NO outcome) vs truth (only score.py).
contexts=[{k:c[k] for k in ("id","coin","date","last_price","feats")} for c in cases]
truth={str(c["id"]):{"fwd_return_pct":c["fwd_return_pct"],"base_mom":c["base_mom"],"base_rev":c["base_rev"]} for c in cases}
json.dump(contexts, open("research/llm_contexts.json","w"))
json.dump(truth, open("research/llm_truth.json","w"))
fwd=np.array([c["fwd_return_pct"] for c in cases])
print(f"built {len(cases)} cases | fwd ret mean {fwd.mean():.2f}% std {fwd.std():.2f}% | horizon {H} bars ({H*4}h)")
print(f"OOS coverage per coin ~{N_PER_COIN}; dates {min(c['date'] for c in cases)}..{max(c['date'] for c in cases)}")
