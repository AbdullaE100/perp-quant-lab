"""Deterministic single-coin backtest engine for signal research.
Usage: python3 engine.py --coin BTCUSDT --tf 4h --signal mom --p L=24
Outputs one JSON line of IS/OOS stats INCLUDING leverage/liquidation modeling.

Position convention: target position in [-1,+1] (fraction of capital, 1x notional).
Costs: taker 5 bps per side * |position change|. Split 70/30 IS/OOS.
Leverage realism: reports max single-holding adverse move and whether a 10x
account would have been liquidated (adverse move * lev > ~90% with 10% maint).
"""
import argparse, json, sys, os
import numpy as np, pandas as pd

TF_BARS = {"1h":24*365, "2h":12*365, "4h":6*365, "6h":4*365, "12h":2*365, "1d":365}
_DIR = os.path.dirname(os.path.abspath(__file__))  # research/ dir, CWD-independent

def load(coin, tf):
    df = pd.read_csv(os.path.join(_DIR, f"hourly_{coin}.csv"), index_col=0, parse_dates=True)
    if tf != "1h":
        rule = tf.replace("h","H").replace("1d","1D")
        df = df.resample(rule).agg({"open":"first","high":"max","low":"min","close":"last","vol":"sum"}).dropna()
    return df

def ema(s,n): return s.ewm(span=n, adjust=False).mean()
def rsi(s,n=14):
    d=s.diff(); up=d.clip(lower=0); dn=(-d).clip(lower=0)
    ru=up.ewm(alpha=1/n,adjust=False).mean(); rd=dn.ewm(alpha=1/n,adjust=False).mean()
    return 100-100/(1+ru/rd.replace(0,np.nan))

def make_signal(df, sig, p, split):
    c=df["close"]; ret=c.pct_change()
    pos=pd.Series(0.0,index=df.index)
    if sig=="mom":                       # time-series momentum: sign of past L return
        L=int(p.get("L",24)); pos=np.sign(c/c.shift(L)-1)
    elif sig=="mom_vt":                  # vol-targeted momentum (continuous)
        L=int(p.get("L",24)); vol=ret.rolling(L).std()
        raw=(c/c.shift(L)-1)/vol; pos=raw.clip(-3,3)/3
    elif sig=="macross":                 # EMA fast/slow trend
        f=int(p.get("f",12)); s=int(p.get("s",48)); pos=np.sign(ema(c,f)-ema(c,s))
    elif sig=="donchian":                # channel breakout (trend)
        L=int(p.get("L",48)); hi=c.rolling(L).max(); lo=c.rolling(L).min()
        pos=pd.Series(np.where(c>=hi.shift(1),1,np.where(c<=lo.shift(1),-1,np.nan)),index=c.index).ffill().fillna(0)
    elif sig=="rsi_mr":                  # RSI mean-reversion (contrarian)
        n=int(p.get("n",14)); lo=float(p.get("lo",30)); hi=float(p.get("hi",70))
        r=rsi(c,n); pos=pd.Series(np.where(r<lo,1,np.where(r>hi,-1,np.nan)),index=c.index).ffill().fillna(0)
    elif sig=="boll_mr":                 # Bollinger mean-reversion
        n=int(p.get("n",20)); k=float(p.get("k",2)); m=c.rolling(n).mean(); sd=c.rolling(n).std()
        pos=pd.Series(np.where(c<m-k*sd,1,np.where(c>m+k*sd,-1,np.nan)),index=c.index).ffill().fillna(0)
    elif sig=="mom_volfilter":           # momentum only in calm vol regime
        L=int(p.get("L",24)); vq=float(p.get("vq",0.7)); vol=ret.rolling(L).std()
        thr=vol.rolling(500,min_periods=50).quantile(vq); pos=np.sign(c/c.shift(L)-1)*(vol<thr).astype(float)
    elif sig=="tod":                     # hour-of-day seasonality (fit IS, apply all)
        hours=df.index.hour; isr=ret.iloc[:split]
        hm=pd.Series(isr.values,index=df.index[:split].hour).groupby(level=0).mean()
        good=set(hm[hm>0].index); bad=set(hm[hm<0].index)
        pos=pd.Series([1.0 if h in good else (-1.0 if h in bad else 0.0) for h in hours],index=df.index)
    else:
        raise SystemExit(f"unknown signal {sig}")
    return pd.Series(pos,index=df.index).fillna(0.0)

def backtest(df, pos, tf, fee=0.0005):
    ret=df["close"].pct_change()
    gross=pos.shift(1)*ret
    turn=pos.diff().abs().fillna(0)
    net=(gross-turn*fee).dropna()
    # per-holding adverse move for liquidation check: position return each bar
    barpnl=(pos.shift(1)*ret).dropna()
    return net, turn, barpnl

def stats(net, bars_per_year):
    if len(net)<30 or net.std()==0: return None
    ann=np.sqrt(bars_per_year)
    sharpe=net.mean()/net.std()*ann
    t=net.mean()/(net.std()/np.sqrt(len(net)))
    eq=(1+net).cumprod()
    dd=(eq/eq.cummax()-1).min()
    ann_ret=(eq.iloc[-1]**(bars_per_year/len(net))-1)
    calmar=ann_ret/abs(dd) if dd<0 else 0
    return dict(sharpe=round(sharpe,2), t=round(t,2), ann_ret=round(ann_ret*100,1),
                maxdd=round(dd*100,1), calmar=round(calmar,2), n=len(net))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--coin",required=True); ap.add_argument("--tf",default="4h")
    ap.add_argument("--signal",required=True); ap.add_argument("--p",default="")
    a=ap.parse_args()
    p=dict(kv.split("=") for kv in a.p.split(",") if kv) if a.p else {}
    df=load(a.coin,a.tf); n=len(df); split=int(n*0.7)
    pos=make_signal(df,a.signal,p,split)
    net,turn,barpnl=backtest(df,pos,a.tf)
    bpy=TF_BARS.get(a.tf,6*365)
    full=stats(net,bpy); is_=stats(net.iloc[:split],bpy); oos=stats(net.iloc[split:],bpy)
    # leverage realism
    worst_bar=float(barpnl.min())               # most negative single-bar position return
    liq_10x = worst_bar*10 <= -0.90              # liquidated at 10x (90% adverse w/ maint)
    # max leverage keeping full-sample maxDD under 50% (near-ruin) and no single-bar liquidation
    dd_full=abs(full["maxdd"])/100 if full else 1
    lev_dd = 0.50/dd_full if dd_full>0 else 0
    lev_liq = 0.85/abs(worst_bar) if worst_bar<0 else 99
    safe_lev=round(max(0,min(lev_dd,lev_liq)),1)
    out=dict(coin=a.coin,tf=a.tf,signal=a.signal,p=p,
             full=full,is_=is_,oos=oos,
             avg_exposure=round(float(pos.abs().mean()),2),
             turnover_per_bar=round(float(turn.mean()),3),
             worst_bar_pct=round(worst_bar*100,1),
             liquidated_at_10x=bool(liq_10x),
             max_safe_leverage=safe_lev)
    print(json.dumps(out))

if __name__=="__main__": main()
