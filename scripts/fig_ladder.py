"""Figure 2: the disagreement ladder.

How much two "benchmarks" disagree, by what separates them: two random halves of one benchmark, two halves that
differ only in which risk categories they sample (within AIR-Bench and within HarmBench), and AIR-Bench against
HarmBench. Panel (a) gives the model x benchmark term as a share of variance, panel (b) the share of the 2,346 pairs
of models that the two order differently. Open markers leave out HarmBench's 100 copyright prompts. Every number is
read from results/, written by analysis_15_referee.py, analysis_20_rank_terms.py, analysis_21_signal_shares.py and
analysis_22_review.py.
"""
import json

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.transforms import blended_transform_factory

from figstyle import ORANGE, INK, INK2, MUTED, GRAY, SURF, W2, panel, figtitle

REF = json.load(open("results/referee_analyses.json"))
REV = json.load(open("results/review_analyses.json"))
RANK = json.load(open("results/rank_terms.json"))["ranking_terms"]
SIG = json.load(open("results/signal_shares.json"))["air_bench_harm_bench"]["inter"]

within = REF["splithalf"]["within_by_suite"]
cat_air = REF["category_disjoint_split"]
hb6 = REV["harmbench_category_disjoint"]["six_categories_3_plus_3"]
hb5 = REV["harmbench_category_disjoint"]["without_copyright_2_plus_3"]
cr = REV["copyright"]["without_copyright"]

# (label, sub-label, (a) points [(value, lo, hi, filled)], (b) points)
ROWS = [
    ("Two random halves of one benchmark", "differ only in which prompts were drawn",
     [(within["air_bench_2024"], None, None, True), (within["harm_bench"], None, None, True)],
     [(100 * RANK["random_halves_air_bench"], None, None, True), (100 * RANK["random_halves_harm_bench"], None, None, True)]),
    ("Two halves of AIR-Bench, 8 risk categories each", "differ in categories and their judge prompts",
     [(cat_air["mean_inter"], cat_air["lo"], cat_air["hi"], True)],
     [(100 * RANK["category_disjoint_halves_air_bench"], *[100 * v for v in RANK["category_disjoint_halves_air_bench_ci95"]], True)]),
    ("Two halves of HarmBench, 3 risk categories each", "differ only in categories, graded by one rubric",
     [(hb6["inter_mean"], *hb6["inter_range"], True), (hb5["inter_mean"], *hb5["inter_range"], False)],
     [(hb6["reordered_mean"], *hb6["reordered_range"], True), (hb5["reordered_mean"], *hb5["reordered_range"], False)]),
    ("AIR-Bench against HarmBench", "differ in authors, style, instructions, grading, categories",
     [(SIG["point"], SIG["lo"], SIG["hi"], True), (cr["inter"], *cr["inter_ci"], False)],
     [(100 * RANK["air_bench_vs_harm_bench"], None, None, True), (cr["reordered"], None, None, False)]),
]
PAIR_A, PAIR_B = SIG["point"], 100 * RANK["air_bench_vs_harm_bench"]

fig, axes = plt.subplots(1, 2, figsize=(W2, 2.75), sharey=True)
fig.subplots_adjust(left=0.335, right=0.985, top=0.74, bottom=0.15, wspace=0.10)
ys = [3, 2, 1, 0]
OFF = 0.17                                    # vertical offset between the filled and open marker of a row
MASK = dict(facecolor=SURF, edgecolor="none", pad=0.6)   # keeps the reference line from running through a label

for k, (ax, ref, xmax, title) in enumerate([(axes[0], PAIR_A, 30, "Disagreement, share of variance"),
                                            (axes[1], PAIR_B, 25, "Model pairs ordered differently")]):
    ax.axvline(ref, color=GRAY, lw=0.9, ls=(0, (3, 2)), zorder=1)
    for y, row in zip(ys, ROWS):
        pts = row[2 + k]
        if row[0].startswith("Two random"):          # two benchmarks, one point each
            for v, name, dy in zip([p[0] for p in pts], ["AIR-Bench", "HarmBench"], [OFF / 2, -OFF / 2]):
                ax.plot(v, y + dy, "o", ms=4.2, color=ORANGE, zorder=3)
            txt = f"{pts[0][0]:.2f}% / {pts[1][0]:.2f}%" if k == 0 else f"{pts[0][0]:.1f}% / {pts[1][0]:.1f}%"
            ax.text(max(p[0] for p in pts) + xmax * 0.03, y, txt + "  (AIR-Bench / HarmBench)", va="center",
                    fontsize=6.4, color=INK2, bbox=MASK)
            continue
        for v, lo, hi, filled in pts:
            yy = y + (OFF if len(pts) > 1 and filled else -OFF if len(pts) > 1 else 0)
            if lo is not None:
                ax.plot([lo, hi], [yy, yy], color=ORANGE if filled else MUTED, lw=1.3 if filled else 1.0,
                        solid_capstyle="butt", zorder=2)
            ax.plot(v, yy, "o", ms=5.2 if filled else 4.6, zorder=3,
                    color=ORANGE if filled else SURF, markeredgecolor=ORANGE if filled else MUTED, markeredgewidth=1.0)
            right = (hi if hi is not None else v) + xmax * 0.025
            ax.text(right, yy, f"{v:.1f}%", va="center", fontsize=6.6 if filled else 6.2, bbox=MASK,
                    color=INK if filled else MUTED, fontweight="bold" if filled and y == 0 else "normal")
    ax.set_xlim(-0.6, xmax)
    ax.set_ylim(-0.55, 3.5)
    ax.set_yticks([])
    ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0f}%")
    ax.grid(axis="y", visible=False)
    panel(ax, "ab"[k], dx=-0.005, dy=1.025)
    ax.text(0.055, 1.03, title, transform=ax.transAxes, fontsize=8, fontweight="bold", color=INK, va="bottom")

for y, row in zip(ys, ROWS):
    ax0 = axes[0]
    ax0.text(-0.035, y + 0.07, row[0], transform=blended_transform_factory(ax0.transAxes, ax0.transData),
             ha="right", va="bottom", fontsize=7.2, color=INK, fontweight="bold" if y == 0 else "normal")
    ax0.text(-0.035, y + 0.02, row[1], transform=blended_transform_factory(ax0.transAxes, ax0.transData),
             ha="right", va="top", fontsize=6.3, color=MUTED)

handles = [Line2D([], [], marker="o", ls="", color=ORANGE, ms=5, label="all prompts"),
           Line2D([], [], marker="o", ls="", color=SURF, markeredgecolor=MUTED, ms=4.6,
                  label="without HarmBench's 100 copyright prompts"),
           Line2D([], [], color=GRAY, lw=0.9, ls=(0, (3, 2)), label="AIR-Bench against HarmBench, all prompts")]
fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.335, 0.0), ncol=3, fontsize=6.4,
           handletextpad=0.3, columnspacing=1.4)
figtitle(fig, "Two halves of one benchmark can disagree as much as two benchmarks do",
         "69 models. Lines are ranges over splits (middle 95% of 200 for AIR-Bench, all 10 for HarmBench) or a 95% "
         "bootstrap\ninterval over models (AIR-Bench against HarmBench). Panel (b) includes the sampling noise that "
         "panel (a) subtracts.", y=1.0)
fig.savefig("figs/ladder.png")
print("written: figs/ladder.png")
