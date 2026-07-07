"""Adversarial robustness checks for a single config. Deterministic.
Usage: python3 research/robust.py --coin XRPUSDT --tf 4h --signal rsi_mr --p n=14,lo=30,hi=70
Reports: walk-forward Sharpe across folds, cross-coin generalization, param sensitivity.
"""
import argparse, json
import numpy as np, pandas as pd
from engine import load, make_signal, backtest, stats, TF_BARS

ALLCOINS=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT"]

def one(coin,tf,sig,p,lo=None,hi=None):
    df=load(coin,tf); n=len(df); split=int(n*0.7)
    pos=make_signal(df,sig,p,split)
    net,turn,barpnl=backtest(df,pos,tf); bpy=TF_BARS.get(tf,6*365)
    seg=net.iloc[lo:hi] if (lo is not None or hi is not None) else net
    s=stats(seg,bpy)
    return s["sharpe"] if s else 0.0

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--coin",required=True); ap.add_argument("--tf",required=True)
    ap.add_argument("--signal",required=True); ap.add_argument("--p",default="")
    a=ap.parse_args()
    p=dict(kv.split("=") for kv in a.p.split(",") if kv) if a.p else {}

    df=load(a.coin,a.tf); n=len(df)
    # 1) walk-forward: 5 sequential folds
    folds=[]
    for i in range(5):
        lo=int(n*i/5); hi=int(n*(i+1)/5)
        folds.append(round(one(a.coin,a.tf,a.signal,p,lo,hi),2))
    # 2) cross-coin generalization (full-sample sharpe each coin)
    cross={}
    for c in ALLCOINS:
        try: cross[c]=round(one(c,a.tf,a.signal,p),2)
        except Exception: cross[c]=None
    # 3) param sensitivity: perturb each numeric param +/-1 step-ish
    neigh=[]
    for k,v in p.items():
        try:
            fv=float(v)
            for mult in (0.7,1.3):
                pp=dict(p); pp[k]=type(v)(fv*mult) if '.' in str(v) else int(fv*mult)
                neigh.append(round(one(a.coin,a.tf,a.signal,pp),2))
        except Exception: pass
    pos_folds=sum(1 for f in folds if f>0)
    pos_coins=sum(1 for v in cross.values() if v and v>0)
    print(json.dumps(dict(
        coin=a.coin,tf=a.tf,signal=a.signal,p=p,
        walk_forward_folds=folds, folds_positive=f"{pos_folds}/5",
        cross_coin=cross, coins_positive=f"{pos_coins}/{len(ALLCOINS)}",
        param_neighbors=neigh,
        neighbor_min=min(neigh) if neigh else None,
    )))

if __name__=="__main__": main()
