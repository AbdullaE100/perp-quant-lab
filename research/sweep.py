"""Sweep one signal class across coins x timeframes x params. Deterministic.
Usage: python3 research/sweep.py --signal mom
Prints a JSON array of results sorted by OOS Sharpe (best first)."""
import argparse, json
import numpy as np, pandas as pd
from engine import load, make_signal, backtest, stats, TF_BARS

COINS=["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT","XRPUSDT","DOGEUSDT"]
TFS=["1h","4h","12h","1d"]
GRID={
 "mom":       [{"L":L} for L in [6,12,24,48,96,168]],
 "mom_vt":    [{"L":L} for L in [12,24,48,96,168]],
 "macross":   [{"f":f,"s":s} for f,s in [(6,24),(12,48),(24,96),(12,72),(9,36),(20,100)]],
 "donchian":  [{"L":L} for L in [12,24,48,96,168]],
 "rsi_mr":    [{"n":n,"lo":lo,"hi":hi} for n,lo,hi in [(14,30,70),(14,20,80),(7,25,75),(21,35,65),(14,25,75)]],
 "boll_mr":   [{"n":n,"k":k} for n,k in [(20,2),(20,2.5),(50,2),(20,1.5),(50,2.5)]],
 "mom_volfilter":[{"L":L,"vq":vq} for L in [12,24,48] for vq in [0.6,0.8]],
 "tod":       [{}],
}

def run(coin,tf,sig,p):
    try:
        df=load(coin,tf); n=len(df); split=int(n*0.7)
        pos=make_signal(df,sig,p,split)
        net,turn,barpnl=backtest(df,pos,tf)
        bpy=TF_BARS.get(tf,6*365)
        full=stats(net,bpy); is_=stats(net.iloc[:split],bpy); oos=stats(net.iloc[split:],bpy)
        if not oos or not is_: return None
        worst=float(barpnl.min())
        dd=abs(full["maxdd"])/100 if full else 1
        safe_lev=round(max(0,min(0.50/dd if dd>0 else 0, 0.85/abs(worst) if worst<0 else 99)),1)
        return dict(coin=coin,tf=tf,signal=sig,p=p,
                    is_sharpe=is_["sharpe"],oos_sharpe=oos["sharpe"],oos_t=oos["t"],
                    oos_ret=oos["ann_ret"],maxdd=full["maxdd"],calmar=full["calmar"],
                    exposure=round(float(pos.abs().mean()),2),turn=round(float(turn.mean()),3),
                    worst_bar=round(worst*100,1),liq10x=bool(worst*10<=-0.90),safe_lev=safe_lev)
    except Exception as e:
        return None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--signal",required=True); a=ap.parse_args()
    res=[]
    for coin in COINS:
        for tf in TFS:
            for p in GRID[a.signal]:
                r=run(coin,tf,a.signal,p)
                if r: res.append(r)
    res.sort(key=lambda x:-x["oos_sharpe"])
    print(json.dumps(res))

if __name__=="__main__": main()
