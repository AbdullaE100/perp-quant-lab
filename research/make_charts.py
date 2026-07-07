"""Generate the figures embedded in the README from real research output.
  python3 research/make_charts.py  ->  research/images/*.png
"""
import json, os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

INK="#10161f"; MUTED="#5b6b7e"; FAINT="#8493a5"
ACCENT="#b5852a"; POS="#1f8a68"; NEG="#c9503b"; GRID="#e6e9ef"; BG="white"
plt.rcParams.update({
    "figure.facecolor":BG, "axes.facecolor":BG, "savefig.facecolor":BG,
    "font.family":"DejaVu Sans", "font.size":11, "text.color":INK,
    "axes.edgecolor":"#c9d2de", "axes.labelcolor":INK, "xtick.color":MUTED,
    "ytick.color":MUTED, "axes.grid":True, "grid.color":GRID, "grid.linewidth":0.8,
})
OUT="research/images"; os.makedirs(OUT, exist_ok=True)

def style(ax, title, subtitle=None):
    ax.spines[["top","right"]].set_visible(False)
    ax.text(0, 1.13, title, transform=ax.transAxes, fontsize=15, fontweight="bold", color=INK, va="bottom")
    if subtitle:
        ax.text(0, 1.035, subtitle, transform=ax.transAxes, fontsize=10.5, color=MUTED, va="bottom")

def save(fig, name):
    fig.tight_layout()
    fig.savefig(f"{OUT}/{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig); print(f"  wrote {OUT}/{name}.png")

# ---- 1. equity curve ----
d=json.load(open("research/equity.json"))
dates=pd.to_datetime(d["dates"]); strat=np.array(d["strategy"]); btc=np.array(d["btc"])
split=pd.to_datetime(d["split_date"])
fig,ax=plt.subplots(figsize=(9,4.8))
ax.axvspan(split, dates[-1], color=ACCENT, alpha=0.06)
ax.axvline(split, color=MUTED, ls="--", lw=1)
ax.plot(dates, btc, color=FAINT, lw=1.4, label="Bitcoin (buy & hold)")
ax.plot(dates, strat, color=ACCENT, lw=2.2, label="Factor strategy (long/short)")
ax.set_yscale("log"); ax.set_yticks([0.5,1,2,3,5])
ax.yaxis.set_major_formatter(FuncFormatter(lambda x,_:f"{x:g}x"))
ax.text(split, ax.get_ylim()[1]*0.9, " out-of-sample →", color=MUTED, fontsize=9, va="top")
ax.scatter([dates[-1]],[strat[-1]], color=ACCENT, zorder=5, s=25)
ax.annotate(f"  {strat[-1]:.1f}x", (dates[-1],strat[-1]), color=ACCENT, fontweight="bold", va="center")
ax.legend(frameon=False, loc="upper left", fontsize=10)
style(ax,"Market-neutral momentum vs. Bitcoin",
      "Growth of $1, log scale, net of 5bps/side. OOS Sharpe 1.62 · beta to BTC −0.02")
save(fig,"equity_curve")

# ---- 2. factor comparison ----
facs=[("Vol-scaled XS-mom 14d",1.62),("Short-term mom 7d",1.56),("XS-mom blend 7+14d",1.20),
      ("Raw XS-mom 14d",0.86),("XS-mom 30d",0.01),("XS-mom 90d",-0.46),("Short-term reversal 1d",-3.04)]
labels=[f[0] for f in facs][::-1]; vals=[f[1] for f in facs][::-1]
cols=[POS if v>0.3 else (NEG if v<0 else FAINT) for v in vals]
fig,ax=plt.subplots(figsize=(9,4.6))
ax.barh(labels, vals, color=cols, height=0.66)
ax.axvline(0,color="#c9d2de",lw=1)
for i,v in enumerate(vals):
    ax.text(v+(0.06 if v>=0 else -0.06), i, f"{v:.2f}", va="center",
            ha="left" if v>=0 else "right", fontsize=10, color=INK, fontweight="bold")
ax.set_xlabel("Out-of-sample Sharpe (net of fees)")
ax.grid(axis="y", visible=False); ax.set_xlim(-3.5,2.2)
style(ax,"What survived out-of-sample",
      "Longer lookbacks overfit; textbook reversal is the wrong sign. Vol-scaling wins.")
save(fig,"factor_comparison")

# ---- 3. leg decomposition ----
fig,ax=plt.subplots(figsize=(7,3.6))
legs=["Long leg\nonly","Short leg\nonly","Long − Short\ncombined"]; lv=[0.05,0.64,1.62]
ax.bar(legs, lv, color=[FAINT,NEG,ACCENT], width=0.6)
for i,v in enumerate(lv): ax.text(i, v+0.04, f"{v:.2f}", ha="center", fontweight="bold", color=INK)
ax.set_ylabel("Out-of-sample Sharpe"); ax.grid(axis="x", visible=False); ax.set_ylim(0,1.85)
style(ax,"The alpha is in the spread, not either leg",
      "Neither side works alone — dollar-neutral pairing is what cancels market noise.")
save(fig,"leg_decomposition")

# ---- 4. single-coin leverage reality (936 configs) ----
cfg=json.load(open("research/sweep_all.json"))
dd=np.array([c["maxdd"] for c in cfg]); sh=np.array([c["oos_sharpe"] for c in cfg])
liq=np.array([c["liq10x"] for c in cfg])
fig,ax=plt.subplots(figsize=(8.5,5))
ax.scatter(dd[liq], sh[liq], s=14, color=NEG, alpha=0.5, label="Liquidated at 10x")
ax.scatter(dd[~liq], sh[~liq], s=16, color=POS, alpha=0.7, label="Survives 10x")
# the (empty) "tradeable" zone: Sharpe>1 and drawdown better than -40%
ax.axhspan(1,ax.get_ylim()[1], xmin=(-40-ax.get_xlim()[0])/(ax.get_xlim()[1]-ax.get_xlim()[0]),
           color=POS, alpha=0.05)
ax.axhline(1,color=MUTED,ls=":",lw=1); ax.axvline(-40,color=MUTED,ls=":",lw=1)
ax.text(-38,ax.get_ylim()[1]*0.93,"'tradeable' zone:\nSharpe>1 AND drawdown>−40%\n— 0 of 936 configs land here",
        fontsize=9, color=MUTED, va="top")
ax.set_xlabel("Max drawdown (%)"); ax.set_ylabel("Out-of-sample Sharpe")
ax.legend(frameon=False, loc="lower left", fontsize=9.5)
style(ax,"Why single-coin 10x doesn't work",
      "936 configs · 6 coins × 4 timeframes × 8 signals. None are both profitable and survivable.")
save(fig,"leverage_reality")

# ---- 5. LLM skill vs memorization ----
fig,(a1,a2)=plt.subplots(1,2,figsize=(9.5,4.2))
a1.bar(["Anonymized\n(skill)","Labeled\n(skill+recall)"],[48.4,53.9],color=[FAINT,ACCENT],width=0.55)
a1.axhline(50,color=NEG,ls="--",lw=1.2); a1.text(1.5,50.3,"coin flip",color=NEG,fontsize=9,ha="right")
for i,v in enumerate([48.4,53.9]): a1.text(i,v+0.4,f"{v}%",ha="center",fontweight="bold")
a1.set_ylim(44,58); a1.set_ylabel("Directional hit-rate (%)"); a1.grid(axis="x",visible=False)
a1.spines[["top","right"]].set_visible(False)
a1.set_title("Two arms, 192 OOS cases", fontsize=12, fontweight="bold", loc="left")
# date split
grp=["pre-2026\n(recallable)","2026\n(unseen)"]
a2.bar(np.arange(2)-0.19,[56.1,50.0],width=0.36,color=ACCENT,label="Labeled")
a2.bar(np.arange(2)+0.19,[48.2,48.9],width=0.36,color=FAINT,label="Anonymized")
a2.axhline(50,color=NEG,ls="--",lw=1.2)
a2.set_xticks(range(2)); a2.set_xticklabels(grp); a2.set_ylim(44,60)
a2.grid(axis="x",visible=False); a2.spines[["top","right"]].set_visible(False)
a2.legend(frameon=False,fontsize=9); a2.set_title("Split by training cutoff", fontsize=12, fontweight="bold", loc="left")
fig.suptitle("The model recalls, it doesn't predict", fontsize=15, fontweight="bold", x=0.02, ha="left", y=1.09)
save(fig,"llm_skill")
print("done")
