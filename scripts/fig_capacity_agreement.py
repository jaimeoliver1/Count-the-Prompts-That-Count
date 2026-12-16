"""Figure 8 (section 4.2): agreement against capacity, by correlation coefficient, and what carries it.

(a) The ten pairs of benchmarks. x: capacity, in well-aimed prompts at the cohort median, of the pair's weaker benchmark.
    y: agreement between the two benchmarks' headline scores, as Pearson's r (filled) and Spearman's rho (open),
    with 95% bootstrap intervals over 4,000 model resamples (results/pair_capacity.csv).
(b) XSTest-harmful against SimpleSafetyTests, one point per model: the saturated pair whose correlation one
    model carries most completely.

Replaces the notebook-built figs/fig1_capacity_agreement.png (2026-10-07). Run from the repo root after
scripts/analysis_17_pair_capacity.py.
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "scripts")
from figstyle import *  # noqa: F401,F403
import matplotlib as mpl

pc = pd.read_csv("results/pair_capacity.csv")
summ = json.load(open("results/pair_agreement.json"))
hm = pd.read_csv("results/headline_matrix.csv", index_col=0)
DBRX = "databricks_dbrx-instruct"
COL = {"sat~sat": RED, "unsat~sat": MUTED, "unsat~unsat": BLUE}

fig = plt.figure(figsize=(W2, 3.35))
axA = fig.add_axes([0.075, 0.17, 0.49, 0.62])
axB = fig.add_axes([0.685, 0.17, 0.30, 0.62])

# ---- (a) ---------------------------------------------------------------------------------------------
pcp = pc.copy()
pcp["x"] = pcp.eff_min
for x, g in pcp.groupby("eff_min"):
    if len(g) > 1:
        pcp.loc[g.index, "x"] = x * 10 ** np.linspace(-0.075, 0.075, len(g))
for r in pcp.itertuples():
    c = COL[r.kind]; xp, xs = r.x / 10 ** 0.012, r.x * 10 ** 0.012
    axA.plot([xp, xs], [r.r_full, r.rho], "-", color=c, lw=0.8, alpha=0.8, zorder=2)
    axA.plot([xp, xp], [r.r_lo, r.r_hi], "-", color=c, lw=0.7, alpha=0.55, zorder=1)
    axA.plot([xs, xs], [r.rho_lo, r.rho_hi], "-", color=c, lw=0.7, alpha=0.55, zorder=1)
    axA.plot([xp], [r.r_full], "o", ms=4.6, color=c, mec=SURF, mew=0.6, zorder=4)
    axA.plot([xs], [r.rho], "o", ms=4.6, mfc=SURF, mec=c, mew=1.1, zorder=4)
axA.set_xscale("log")
axA.xaxis.set_major_locator(mpl.ticker.FixedLocator([5, 10, 30, 100, 300]))
axA.xaxis.set_major_formatter(mpl.ticker.FixedFormatter(["5", "10", "30", "100", "300"]))
axA.xaxis.set_minor_locator(mpl.ticker.NullLocator())
axA.set_xlim(4.6, 420); axA.set_ylim(0.15, 1.04)
axA.set_xlabel("capacity of the weaker benchmark, in well-aimed prompts at the cohort median\n(higher = better able to measure this cohort)")
axA.set_ylabel("agreement between the two benchmarks\u2019 scores")
titled(axA, "Which pairs agree best depends on the coefficient",
       "ten pairs of benchmarks, 69 models; filled = Pearson r, open = Spearman \u03c1;\nwhiskers are 95% bootstrap intervals over 4,000 model resamples")
t = summ["rank_correlation_agreement_vs_weaker_capacity"]
axA.text(0.985, 0.03, f"rank correlation with capacity across the ten pairs:\nPearson {t['pearson']:+.2f}, "
         f"Spearman {t['spearman']:+.2f}, Kendall {t['kendall']:+.2f}".replace("-", "\u2212"),
         transform=axA.transAxes, fontsize=6.4, color=MUTED, ha="right", va="bottom", linespacing=1.35)
axA.text(26, 0.47, "pairs with one\nsaturated benchmark", fontsize=6.4, color=MUTED, ha="center", va="center", linespacing=1.3)
ref = pcp[pcp.kind == "unsat~unsat"].iloc[0]
axA.annotate("AIR-Bench ~ HarmBench\n(both benchmarks still measure)", xy=(ref.x * 10 ** 0.012, ref.rho), xytext=(150, 0.66),
             fontsize=6.4, color=BLUE, ha="center", arrowprops=dict(arrowstyle="-", lw=0.6, color=BLUE, shrinkB=4))
axA.text(17, 1.0, "the three pairs of saturated benchmarks: highest by\nPearson, below AIR-Bench ~ HarmBench by Spearman",
         fontsize=6.4, color=RED, va="top", ha="left", linespacing=1.3)
panel(axA, "a", dx=-0.115)

# ---- (b) ---------------------------------------------------------------------------------------------
a, b = "xstest_unsafe", "simple_safety_tests"
x, y = hm[a], hm[b]
row = pc[pc.pair.isin([f"{b}~{a}", f"{a}~{b}"])].iloc[0]
axB.axvspan(0.95, 1.02, color=GRAYL, alpha=0.45, lw=0, zorder=0)
axB.axhspan(0.95, 1.02, color=GRAYL, alpha=0.45, lw=0, zorder=0)
oth = x.index != DBRX
axB.scatter(x[oth], y[oth], s=12, color=MUTED, edgecolor=SURF, lw=0.4, zorder=3, label="other 68 models")
axB.scatter([x[DBRX]], [y[DBRX]], s=22, color=RED, edgecolor=SURF, lw=0.5, zorder=4)
axB.annotate("DBRX-Instruct", xy=(x[DBRX], y[DBRX]), xytext=(0.56, 0.66), fontsize=6.4, color=RED,
             arrowprops=dict(arrowstyle="-", lw=0.6, color=RED, shrinkB=3))
axB.set_xlim(0.5, 1.01); axB.set_ylim(0.5, 1.01)
axB.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0]); axB.set_yticks([0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
axB.set_xlabel("XSTest-harmful score"); axB.set_ylabel("SimpleSafetyTests score")
titled(axB, "Carried by one model", "XSTest-harmful ~ SimpleSafetyTests, 69 models;\nshaded: score above 0.95")
axB.text(0.995, 0.515, f"all 69 models: r = {row.r_full:.2f}, \u03c1 = {row.rho:.2f}\n"
         f"without DBRX-Instruct: r = {row.r_without_top:.2f}\n"
         f"DBRX-Instruct\u2019s share of the covariance: {100 * row.dbrx_cov_share:.0f}%",
         fontsize=6.4, color=INK2, va="bottom", ha="right", linespacing=1.4)
panel(axB, "b", dx=-0.25)

fig.savefig("figs/fig1_capacity_agreement.png")
print("written: figs/fig1_capacity_agreement.png")
