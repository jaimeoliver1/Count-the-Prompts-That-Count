"""Figure 3: variance decomposition with bootstrap confidence intervals."""
import sys, json, numpy as np
sys.path.insert(0, "scripts"); from figstyle import *
import matplotlib.pyplot as plt

CI = json.load(open("results/variance_ci.json"))
order = [("benchmark", "Benchmark", "level: some suites score everyone lower", GRAY),
         ("interaction", "Model x benchmark", "benchmarks disagree about which model is safer", ORANGE),
         ("model", "Model", "the signal a safety score claims to carry", BLUE),
         ("item", "Prompt sampling", "which prompts happened to be asked", GRAYL)]
fig, ax = plt.subplots(figsize=(W2, 2.70))
fig.subplots_adjust(left=0.335, right=0.975, top=0.79, bottom=0.235)
ax.grid(False); ax.xaxis.grid(True)
y = np.arange(len(order))[::-1]
for yy, (k, lab, sub, c) in zip(y, order):
    d = CI[k]
    ax.barh(yy, d["point"], height=0.46, color=c, edgecolor=SURF, linewidth=1.2, zorder=3)
    ax.errorbar(d["point"], yy, xerr=[[d["point"]-d["lo"]], [d["hi"]-d["point"]]], fmt="none",
                ecolor=INK, elinewidth=1.0, capsize=2.4, capthick=1.0, zorder=5)
    ax.text(d["hi"] + 1.2, yy, f"{d['point']:.1f}%", va="center", fontsize=8.2, color=INK,
            fontweight="bold" if c in (BLUE, ORANGE) else "normal", zorder=6)
ax.set_yticks(y, [f"{lab}\n{sub}" for _, lab, sub, _ in order], fontsize=7.2)
for t, (_, _, _, c) in zip(ax.get_yticklabels(), order):
    t.set_color(INK if c in (BLUE, ORANGE) else INK2)
ax.set_xlim(0, 76); ax.set_xticks(range(0, 80, 10))
ax.set_xlabel("share of total variance in prompt-level safety scores (%)")
figtitle(fig, "Where the variance in a safety score lives",
         "Random-effects ANOVA. n = 69 models x 5 benchmarks x 7,394 prompts.\n"
         "Bars are point estimates; whiskers are 95% bootstrap CIs over 2,000 resamples of models.")
fig.savefig("figs/variance_decomposition.png"); plt.close(fig)
print("fig3 done")
