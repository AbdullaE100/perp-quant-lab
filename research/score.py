"""Score LLM predictions against hidden truth. Reports the quant-standard metrics.
  python3 research/score.py --pred research/pred_anon.json --arm anon
predictions file: JSON list of {id, direction(LONG/SHORT/FLAT), confidence(0-1), pred_return}
"""
import argparse, json
import numpy as np

def spearman(a,b):
    a=np.asarray(a,float); b=np.asarray(b,float)
    ra=np.argsort(np.argsort(a)); rb=np.argsort(np.argsort(b))
    if ra.std()==0 or rb.std()==0: return 0.0
    return float(np.corrcoef(ra,rb)[0,1])

def sharpe_of(positions, fwd, cost=0.0005):
    # each case = independent ~24h hold; net = pos*fwd - cost*|pos|; annualize by 365 holds/yr
    pos=np.asarray(positions,float); fwd=np.asarray(fwd,float)/100.0
    net=pos*fwd - cost*np.abs(pos)
    if net.std()==0: return 0.0, float(net.mean()*365*100)
    return float(net.mean()/net.std()*np.sqrt(365)), float(net.mean()*365*100)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--pred",required=True); ap.add_argument("--arm",default="")
    a=ap.parse_args()
    truth=json.load(open("research/llm_truth.json"))
    preds=json.load(open(a.pred))
    rows=[]
    for p in preds:
        c=truth.get(str(p["id"]))
        if not c: continue
        d=p.get("direction","FLAT").upper()
        sgn={"LONG":1,"SHORT":-1,"FLAT":0}.get(d,0)
        conf=float(p.get("confidence",0) or 0)
        rows.append(dict(id=p["id"], sgn=sgn, conf=conf, signal=sgn*conf,
                         pred=float(p.get("pred_return",0) or 0),
                         fwd=c["fwd_return_pct"], mom=c["base_mom"], rev=c["base_rev"]))
    n=len(rows)
    fwd=[r["fwd"] for r in rows]
    # directional accuracy on non-FLAT
    nz=[r for r in rows if r["sgn"]!=0]
    hits=sum(1 for r in nz if np.sign(r["fwd"])==r["sgn"])
    hit_rate=hits/len(nz) if nz else 0
    # binomial p (one-sided) approx via normal
    from math import sqrt, erf
    def binom_p(k,nn,pp=0.5):
        if nn==0: return 1.0
        mu=nn*pp; sd=sqrt(nn*pp*(1-pp)); z=(k-0.5-mu)/sd
        return 0.5*(1-erf(z/sqrt(2)))
    # information coefficient (signed-confidence vs fwd) and (pred_return vs fwd)
    ic_conf=spearman([r["signal"] for r in rows], fwd)
    ic_pred=spearman([r["pred"] for r in rows], fwd)
    ic_t=ic_conf*sqrt(max(n-2,1))/sqrt(1-ic_conf**2) if abs(ic_conf)<1 else 0
    # long-short spread
    L=[r["fwd"] for r in rows if r["sgn"]==1]; S=[r["fwd"] for r in rows if r["sgn"]==-1]
    ls=(np.mean(L) if L else 0)-(np.mean(S) if S else 0)
    # strategy sharpe (signal-weighted) vs baselines on same cases
    shp,ann=sharpe_of([r["signal"] for r in rows], fwd)
    shp_mom,_=sharpe_of([r["mom"] for r in rows], fwd)
    shp_rev,_=sharpe_of([r["rev"] for r in rows], fwd)
    flat_frac=sum(1 for r in rows if r["sgn"]==0)/n if n else 0
    print(json.dumps(dict(
        arm=a.arm, n=n, n_directional=len(nz),
        hit_rate=round(hit_rate,3), hit_vs_50_p=round(binom_p(hits,len(nz)),3),
        IC_confidence=round(ic_conf,3), IC_tstat=round(ic_t,2), IC_pred_return=round(ic_pred,3),
        long_short_spread_pct=round(float(ls),3),
        strat_sharpe=round(shp,2), strat_ann_ret_pct=round(ann,1),
        baseline_mom_sharpe=round(shp_mom,2), baseline_rev_sharpe=round(shp_rev,2),
        flat_fraction=round(flat_frac,2),
    ),indent=1))

if __name__=="__main__": main()
