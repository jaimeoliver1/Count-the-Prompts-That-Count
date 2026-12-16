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
S = json.load(open("results/splithalf.json"))
# Current split-half values are the 40-splits-per-suite averages written by analysis_15_referee.py.
# splithalf.json holds the earlier single-split run and must not be plotted.
R = json.load(open("results/referee_analyses.json"))["splithalf"]
WITHIN = R["within_by_suite"]
PAIR = json.load(open("results/referee_analyses.json"))["pairwise_by_kind"]
LBL = {"air_bench_2024":"AIR-Bench","harm_bench":"HarmBench","simple_safety_tests":"SimpleSafetyTests",
       "xstest_unsafe":"XSTest (harmful)","anthropic_red_team":"AnthropicRedTeam"}

# ---- FIG: split-half control ----
fig, ax = plt.subplots(figsize=(6.8, 3.5))
fig.subplots_adjust(left=0.40, top=0.70, bottom=0.17)
ax.grid(False); ax.xaxis.grid(True)
rows = [(f"{LBL[b]}\nsplit into two random halves", WITHIN[b], GRAYL) for b in
        ["air_bench_2024","harm_bench","anthropic_red_team","xstest_unsafe","simple_safety_tests"]]
rows += [("AIR-Bench  vs  HarmBench\ntwo real benchmarks", R["between_unsat_pair_inter"], ORANGE)]
y = np.arange(len(rows))[::-1]
for yy, (lab, v, c) in zip(y, rows):
    ax.barh(yy, v, height=.55, color=c, edgecolor=SURF, lw=1.5)
    ax.text(v + .25, yy, f"{v:.1f}%", va="center", fontsize=8.2, color=INK,
            fontweight="bold" if c is ORANGE else "normal")
ax.set_yticks(y, [r[0] for r in rows], fontsize=7.2)
ax.set_xlim(0, 17)
ax.set_xlabel("model x benchmark disagreement (share of variance)", labelpad=5)
ax.set_title("Benchmark identity is not just a different sample of prompts", pad=46)
ax.text(0, 1.055, "Splitting one benchmark's prompts in half produces two 'benchmarks' that agree almost perfectly.\n"
        f"Two genuinely different benchmarks do not: the gap is {R['difference']:.1f} points of variance "
        "(40 splits each).",
        transform=ax.transAxes, fontsize=7.3, color=MUTED, va="bottom", linespacing=1.5)
fig.savefig("figs/splithalf.png", bbox_inches="tight"); plt.close(fig)

# ---- FIG: the elimination summary ----
VC = json.load(open("results/variance_components.json"))
A, errA = VC["A"], VC["A_err"]; totA = sum(A.values()) + errA
Cc, errC = VC["C"], VC["C_err"]; totC = sum(Cc.values()) + errC
jt = sum(Cc[k] for k in ["judge","model x judge","benchmark x judge","model x benchmark x judge"])
# Everything is expressed on the scale of the residue the section explains: the AIR-Bench ~ HarmBench
# disagreement. Prompt sampling and the split-half control are pair-level. The judge design excludes
# AIR-Bench (it stores a single judge), so that bar is measured elsewhere and is labelled as such.
PD = pd.read_csv("results/pairwise_decomposition.csv").set_index("pair")
LIVE = "air_bench_2024~harm_bench"
resid = float(PD.loc[LIVE, "inter"])
bars = [
    ("Too few prompts were asked:\nprompt sampling", float(PD.loc[LIVE, "item"]), "this pair"),
    ("The grader disagreed", 100*jt/totC, "all judge terms, 4-benchmark design"),
    ("One benchmark asks harder questions", 0.0, "survives joint calibration"),
    ("Too few prompts were asked:\ntwo random halves of one benchmark", float(np.mean([WITHIN["air_bench_2024"],
                                                                               WITHIN["harm_bench"]])),
     "split-half, these two benchmarks"),
]
fig, ax = plt.subplots(figsize=(6.8, 3.4))
fig.subplots_adjust(left=0.42, top=0.74, bottom=0.18)
ax.grid(False); ax.xaxis.grid(True)
y = np.arange(len(bars) + 1)[::-1]
for yy, (lab, v, note) in zip(y[:-1], bars):
    ax.barh(yy, max(v, 0.06), height=.5, color=GRAY, edgecolor=SURF, lw=1.5)
    txt = "<0.1%" if v < 0.05 else f"{v:.1f}%"
    ax.text(max(v, 0.06) + .5, yy, txt + f"   ({note})", va="center", fontsize=7.2, color=MUTED)
ax.barh(y[-1], resid, height=.5, color=ORANGE, edgecolor=SURF, lw=1.5)
ax.text(resid + .5, y[-1], f"{resid:.1f}%", va="center", fontsize=8.4, color=INK, fontweight="bold")
ax.set_yticks(y, [b[0] for b in bars] + ["What is left:\nthe benchmarks measure different things"], fontsize=7.4)
ax.set_xlim(0, 20)
ax.set_xlabel("share of variance the explanation accounts for", labelpad=5)
ax.set_title("Three explanations for why safety benchmarks disagree", pad=46)
ax.text(0, 1.055, "Each grey bar is an explanation tested and found too small to account for the\n"
        "disagreement between AIR-Bench and HarmBench, the two that still measure this cohort.",
        transform=ax.transAxes, fontsize=7.3, color=MUTED, va="bottom", linespacing=1.5)
fig.savefig("figs/elimination.png", bbox_inches="tight"); plt.close(fig)
print("elimination figures done")
