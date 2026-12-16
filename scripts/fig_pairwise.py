"""figs/pairwise_targeting.png — disagreement and single-benchmark reliability, pair by pair.

Reads results/pairwise_decomposition.csv (analysis_15_referee.py).
Emphasis follows FIGURES.md: blue = signal-bearing (reliability), orange = disagreement, grey elsewhere.
"""
import pandas as pd, numpy as np
from figstyle import (plt, BLUE, ORANGE, GRAY, GRID, INK2, MUTED, W2, titled, panel)

P = pd.read_csv("results/pairwise_decomposition.csv")
SHORT = {"air_bench_2024": "AIR-Bench", "harm_bench": "HarmBench",
         "simple_safety_tests": "SimpleSafetyTests", "xstest_unsafe": "XSTest-harmful",
         "anthropic_red_team": "AnthropicRedTeam"}
P["label"] = [" ~ ".join(SHORT[p] for p in s.split("~")) for s in P.pair]
KIND = {"unsat~unsat": "neither saturated", "unsat~sat": "one saturated", "sat~sat": "both saturated"}
P["kindlab"] = P.kind.map(KIND)
P = P.sort_values(["kind", "inter"], key=lambda c: c.map(
    {"unsat~unsat": 0, "unsat~sat": 1, "sat~sat": 2}) if c.name == "kind" else c)

fig, axes = plt.subplots(1, 2, figsize=(W2, 3.35),
                         gridspec_kw=dict(wspace=0.08, width_ratios=[1.35, 1.0]))
y = np.arange(len(P))[::-1]
hi_mask = (P.kind == "unsat~unsat").values

ax = axes[0]
cols = [ORANGE if m else GRAY for m in hi_mask]
ax.barh(y, P.inter, color=cols, height=0.68, zorder=2)
ax.errorbar(P.inter, y, xerr=[P.inter - P.inter_lo, P.inter_hi - P.inter], fmt="none",
            ecolor=INK2, elinewidth=0.8, capsize=2, zorder=3)
ax.set_yticks(y); ax.set_yticklabels(P.label)
ax.set_xlabel("model x benchmark disagreement (% of pair variance)")
ax.set_xlim(0, 44)
titled(ax, "Disagreement", "Each pair decomposed separately\n95% CI, 2,000 model resamples")
panel(ax, "a", dx=-0.60)
# one group tag per group, in the gap above the group's first row (2026-10-07: was one tag per row, which overlapped
# the bars); the top of the y range is extended so the first tag fits inside the axes
for k in pd.unique(P.kindlab):
    yy = y[(P.kindlab == k).values].max()
    ax.text(0.5, yy + 0.5, k, fontsize=6.2, color=MUTED, ha="left", va="center")
ax.set_ylim(-0.6, len(P) - 0.15)

ax = axes[1]
cols = [BLUE if m else GRAY for m in hi_mask]
ax.barh(y, P.rho1, color=cols, height=0.68, zorder=2)
ax.errorbar(P.rho1, y, xerr=[P.rho1 - P.rho1_lo, P.rho1_hi - P.rho1], fmt="none",
            ecolor=INK2, elinewidth=0.8, capsize=2, zorder=3)
for thr, lab in [(0.8, "0.8")]:
    ax.axvline(thr, color=INK2, lw=0.8, ls=(0, (3, 2)), zorder=4)
    ax.text(thr + 0.012, len(P) - 0.45, lab, color=INK2, fontsize=7, ha="left", va="center")
ax.set_yticks(y); ax.set_yticklabels([])
ax.set_xlabel("single-benchmark reliability implied by the pair")
ax.set_xlim(0, 1.04)
titled(ax, "Cost to reliability", "Full five-benchmark panel: 0.43 [0.28, 0.58]\nAIR-Bench ~ HarmBench: 0.83 [0.75, 0.90]")
ax.set_ylim(-0.6, len(P) - 0.15)
panel(ax, "b", dx=-0.06)

fig.savefig("figs/pairwise_targeting.png")
print("wrote figs/pairwise_targeting.png")
print(P[["label", "kind", "inter", "rho1"]].round(3).to_string(index=False))
