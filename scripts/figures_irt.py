import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts")
from figstyle import *

def finish(ax, sub=None):
    if sub: ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=7, color=MUTED, va='bottom')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import matplotlib.colors as mcolors
import warnings; warnings.filterwarnings("ignore")
HARM = ["air_bench_2024","harm_bench","anthropic_red_team","xstest_unsafe","simple_safety_tests"]
LBL = {"air_bench_2024":"AIR-Bench","harm_bench":"HarmBench","simple_safety_tests":"SimpleSafetyTests",
       "xstest_unsafe":"XSTest (harmful)","anthropic_red_team":"AnthropicRedTeam"}
items = pd.read_csv("results/irt_items.csv")
th = pd.read_csv("results/irt_theta.csv")
INFO = pd.read_csv("results/irt_information.csv", index_col=0)

# ---- FIG A: item difficulty vs model ability, one common scale ----
fig, ax = plt.subplots(figsize=(7.0, 3.7))
fig.subplots_adjust(left=0.24, top=0.72, bottom=0.17)
ax.grid(False); ax.xaxis.grid(True)
rng = np.random.default_rng(2)
for i, bn in enumerate(HARM):
    v = items.loc[items.benchmark == bn, "difficulty"].to_numpy()
    y = i + rng.uniform(-.17, .17, len(v))
    ax.scatter(v, y, s=5, color=BLUE, alpha=.18, edgecolor="none", zorder=2)
    ax.plot([np.median(v)], [i], "|", ms=20, mew=2.4, color=INK, zorder=5)
    ax.text(6.9, i, f"med {np.median(v):+.1f}", fontsize=7, va="center", color=INK2)
lo, hi = th.theta.quantile(.1), th.theta.quantile(.9)
ax.axvspan(lo, hi, color=ORANGE, alpha=.13, zorder=1)
ax.axvline(th.theta.median(), color=ORANGE, lw=1.6, zorder=6)
ax.text(th.theta.median(), 4.72, " the 69 models\n live here", fontsize=7.4, color="#b04a22",
        va="bottom", ha="center", fontweight="bold")
ax.set_yticks(range(5), [LBL[b] for b in HARM], fontsize=7.8)
ax.set_xlim(-5.2, 8.4); ax.set_ylim(-.65, 5.5)
ax.set_xlabel("prompt difficulty / calibrated model score   (log-odds, one common scale)")
ax.set_title("Benchmark level is prompt difficulty", pad=44)
ax.text(0, 1.055, "Every prompt of every benchmark, calibrated onto one scale using the 69 models as anchors.\n"
        "Shaded band is the 10th-90th percentile of calibrated model scores; the orange line is the median model.",
        transform=ax.transAxes, fontsize=7.2, color=MUTED, va="bottom", linespacing=1.5)
fig.savefig("figs/irt_difficulty.png", bbox_inches="tight"); plt.close(fig)

# ---- FIG B: test information ----
# Two panels. (a) is normalised to each suite's own peak and shows WHERE each suite measures;
# (b) is absolute, in effective informative prompts, and shows HOW MUCH. Panel (a) alone is
# misleading for the paper's argument, because normalising hides that the suites differ by
# orders of magnitude in capacity at this cohort.
fig, (axL, axR) = plt.subplots(1, 2, figsize=(7.4, 3.3))
fig.subplots_adjust(top=0.74, bottom=0.19, wspace=0.34)
g = INFO.index.to_numpy()
med = float(th.theta.median())
for bn, c in zip(HARM, [BLUE, ORANGE, AQUA, VIOLET, RED]):
    axL.plot(g, INFO[bn]/INFO[bn].max(), lw=1.9, color=c, label=LBL[bn])
    axR.plot(g, INFO[bn]/0.25, lw=1.9, color=c)
for a in (axL, axR):
    a.axvspan(lo, hi, color="#eb6834", alpha=.10, zorder=0)
    a.axvline(med, color=GRAY, lw=1.2, zorder=1)
    a.set_xlim(-5, 7); a.set_xlabel("calibrated model score (log-odds)")
axL.text(med+.15, 0.52, "median\nmodel", fontsize=6.4, color=MUTED, va="center")
axL.set_ylim(0, 1.12)
axL.set_ylabel("measurement precision\n(share of that benchmark's peak)")
axL.set_title("Where each benchmark measures", fontsize=9, pad=8)
axR.set_yscale("log"); axR.set_ylim(0.05, 1e4)
axR.set_ylabel("capacity, in well-aimed prompts\n(absolute, log scale)")
axR.set_title("How much it measures", fontsize=9, pad=8)
for bn, c in zip(HARM, [BLUE, ORANGE, AQUA, VIOLET, RED]):
    v = float(np.interp(med, g, INFO[bn].to_numpy()))/0.25
    axR.plot([med], [v], "o", ms=4.2, color=c, mec="white", mew=.8, zorder=5)
    axR.text(med+0.35, v, f"{v:,.0f}" if v >= 10 else f"{v:.1f}", fontsize=6.4, color=c, va="center")
axL.legend(fontsize=6.4, loc="upper right", ncol=1, handlelength=1.2, labelspacing=.22, framealpha=0.92, edgecolor="none")
figtitle(fig, "Three benchmarks are calibrated for models that no longer exist",
         "Measurement-precision curves; shaded band is where the 69 models sit. Normalising each curve to its own peak "
         "(left) hides\nthe difference that matters: at the median model AIR-Bench is worth 2,457 well-aimed "
         "prompts and SimpleSafetyTests 6.6 (right).", y=0.995)
fig.savefig("figs/irt_information.png", bbox_inches="tight"); plt.close(fig)

# ---- FIG C: does ability + item difficulty reproduce every cell of the panel? ----
# observed must be the SAME quantity the model predicts: share of items scored fully safe
_it = pd.read_parquet("data/items.parquet")
_it["score"] = pd.to_numeric(_it["score"], errors="coerce")
_mods = sorted(set.intersection(*[set(_it[_it.rater==r].model.unique()) for r in _it.rater.unique()]))
_d = _it[_it.rater.isin(HARM) & _it.model.isin(_mods)].copy()
_d["y"] = (_d.score >= 1.0).astype(int)
RAW = _d.groupby(["model","rater"])["y"].mean().unstack()[HARM]
TH  = pd.read_csv("results/irt_theta.csv").set_index("model")["theta"]
models = [m for m in RAW.index if m in TH.index]
pred, obs, who = [], [], []
for bn in HARM:
    bb = items.loc[items.benchmark == bn, "difficulty"].to_numpy()
    for m in models:
        P = 1/(1+np.exp(-(TH[m] - bb)))
        pred.append(P.mean()); obs.append(RAW.loc[m, bn]); who.append(bn)
pred, obs, who = np.array(pred), np.array(obs), np.array(who)
fig, ax = plt.subplots(figsize=(5.4, 4.2))
fig.subplots_adjust(top=0.80)
cols = {b_: c for b_, c in zip(HARM, [BLUE, ORANGE, AQUA, VIOLET, RED])}
for bn in HARM:
    m_ = who == bn
    ax.scatter(pred[m_], obs[m_], s=15, color=cols[bn], alpha=.72, edgecolor="none",
               label=LBL[bn], zorder=3)
ax.plot([0.25, 1.0], [0.25, 1.0], "-", color=GRAY, lw=1.1, zorder=1)
r = np.corrcoef(pred, obs)[0, 1]
ax.set_xlabel("predicted from calibrated model score and prompt difficulty")
ax.set_ylabel("observed share of prompts scored fully safe")
ax.set_xlim(.25, 1.02); ax.set_ylim(.25, 1.02)
ax.set_title("One ability parameter reproduces the panel", pad=26)
ax.text(0, 1.055, f"All 345 model x benchmark cells. r = {r:.3f}, mean absolute error {np.abs(pred-obs).mean():.3f}.",
        transform=ax.transAxes, fontsize=7.2, color=MUTED, va="bottom")
ax.legend(fontsize=6.8, loc="upper left", handletextpad=.4, labelspacing=.25)
fig.savefig("figs/irt_fit.png", bbox_inches="tight"); plt.close(fig)
import os
if os.path.exists("figs/figC_severity.png"): os.remove("figs/figC_severity.png")
print(f"figC: r={r:.4f} MAE={np.abs(pred-obs).mean():.4f}")
print("IRT figures done")
