"""Section 4.3 figure: how much of a safety score is the model, under the three designs the text compares.

Reads results/signal_shares.json (scripts/analysis_21_signal_shares.py) and writes
figs/signal_decomposition.png. Each bar is one design and sums to 100% of the variation in headline scores.
The model segment is drawn first so that its length can be compared across bars.
Run from the repo root.
"""
import sys, json
sys.path.insert(0, "scripts"); from figstyle import *
import matplotlib.pyplot as plt

S = json.load(open("results/signal_shares.json"))
ROWS = [("five_suites", "All five benchmarks", "69 models × 5 benchmarks"),
        ("four_suites_two_judges", "Four benchmarks, two judges", "69 × 4 × 2 (AIR-Bench has one)"),
        ("air_bench_harm_bench", "The working pair", "AIR-Bench and HarmBench")]
SEG = [("model", "Model", BLUE, "white"),
       ("inter", "Model × benchmark (disagreement)", ORANGE, "white"),
       ("bench", "Benchmark level", GRAY, INK),
       ("judge", "Judge", AQUA, INK),
       ("item", "Prompt sampling", GRAYL, INK)]

fig, ax = plt.subplots(figsize=(5.5, 2.6))   # NeurIPS text width, so it prints at native size
fig.subplots_adjust(left=0.30, right=0.835, top=0.655, bottom=0.165)
ax.grid(False); ax.xaxis.grid(True); ax.set_axisbelow(True)
ys = [2, 1, 0]
for y, (key, lab, sub) in zip(ys, ROWS):
    left = 0.0
    small = []
    for k, name, col, txt in SEG:
        if k not in S[key]:
            continue
        v = S[key][k]["point"]
        ax.barh(y, v, left=left, height=0.56, color=col, edgecolor=SURF, linewidth=0.8, zorder=3)
        if v >= 7:
            ax.text(left + v / 2, y, f"{v:.1f}%", ha="center", va="center", fontsize=7.5, color=txt,
                    fontweight="bold" if k in ("model", "inter") else "normal", zorder=4)
        else:
            small.append(f"{name.lower()} {v:.1f}%")
        left += v
    if small:
        ax.text(101.5, y, "\n".join(small), ha="left", va="center", fontsize=6.8, color=INK2, linespacing=1.25)
ax.set_yticks(ys, [f"{lab}\n{sub}" for _, lab, sub in ROWS], fontsize=7.2)
for t in ax.get_yticklabels():
    t.set_color(INK)
ax.set_xlim(0, 100); ax.set_xticks(range(0, 101, 20)); ax.set_ylim(-0.55, 2.55)
ax.set_xlabel("share of the variation in headline safety scores (%)")
ax.spines["left"].set_visible(False)
handles = [plt.Rectangle((0, 0), 1, 1, color=c) for _, _, c, _ in SEG]
fig.legend(handles, [n for _, n, _, _ in SEG], loc="upper left", bbox_to_anchor=(0.0, 0.80), ncol=5,
           fontsize=6.8, handlelength=0.9, handletextpad=0.4, columnspacing=0.9, frameon=False)
figtitle(fig, "How much of a safety score is the model?",
         "Shares of the variation in headline scores, by source (random-effects ANOVA). The first two\n"
         "designs include the three saturated benchmarks; the third holds only the working pair, the two that still measure.")
fig.savefig("figs/signal_decomposition.png"); plt.close(fig)
print("signal_decomposition.png written")
