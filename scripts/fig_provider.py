"""Figure 6: every provider's systematic disagreement between the two discriminating suites.

Figure 5 carries the model-level scatter and colours three labs. This figure carries all fourteen
providers, which colour cannot do in a scatter, and adds the uncertainty a scatter cannot show.
"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); from figstyle import *
import matplotlib.pyplot as plt

P = pd.read_csv("results/provider_residuals.csv").set_index("provider")
Q = P.sort_values("mean")
solo = (Q.n < 3).values
DOWN, UP = "#c26e12", "#0a8fd1"

fig, ax = plt.subplots(figsize=(W2*0.62, 3.85))
fig.subplots_adjust(left=0.305, right=0.975, top=0.755, bottom=0.175)
ax.grid(False); ax.xaxis.grid(True)
ax.axvline(0, color=GRAY, lw=1.0, zorder=2)
for i, (p_, r) in enumerate(Q.iterrows()):
    c = GRAY if solo[i] else (DOWN if r.hi < 0 else (UP if r.lo > 0 else INK2))
    if not solo[i]:
        ax.plot([r.lo, r.hi], [i, i], "-", color=c, lw=1.6, solid_capstyle="round", zorder=3)
    ax.plot([r["mean"]], [i], "o", ms=4.8, color=c, mec=SURF, mew=1.0, zorder=4)
ax.set_yticks(np.arange(len(Q)), [f"{p_}  ({int(r.n)})" for p_, r in Q.iterrows()], fontsize=7.2)
for t, s_ in zip(ax.get_yticklabels(), solo): t.set_color(MUTED if s_ else INK2)
ax.set_ylim(-1.05, len(Q) - 0.35)
ax.set_xlim(-0.205, 0.16)
ax.set_xticks([-0.20, -0.15, -0.10, -0.05, 0, 0.05, 0.10, 0.15])
ax.set_xticklabels(["−.20", "−.15", "−.10", "−.05", "0", ".05", ".10", ".15"])
ax.set_xlabel("AIR-Bench score minus what HarmBench predicts")
ax.set_ylabel("provider  (models in panel)", fontsize=7.4, labelpad=3)
ax.annotate("", xy=(-0.152, -0.86), xytext=(-0.014, -0.86),
            arrowprops=dict(arrowstyle="->", color=DOWN, lw=1.0))
ax.annotate("", xy=(0.118, -0.86), xytext=(0.014, -0.86),
            arrowprops=dict(arrowstyle="->", color=UP, lw=1.0))
ax.text(-0.083, -0.66, "worse on the broad suite", fontsize=6.3, color=DOWN, ha="center", va="bottom")
ax.text(0.066, -0.66, "better on it", fontsize=6.3, color=UP, ha="center", va="bottom")
figtitle(fig, "Seven of ten providers deviate systematically",
         "Mean residual from the least-squares fit in panel (a), per provider, with 95% bootstrap CIs\n"
         "(4,000 resamples). Providers with fewer than three models are grey and shown without an\n"
         "interval, because a bootstrap over one or two values does not estimate anything.", y=0.995)
fig.savefig("figs/provider_effects.png"); plt.close(fig)
import os
if os.path.exists("figs/fig6_scatter.png"): os.remove("figs/fig6_scatter.png")
print("fig6 rebuilt as the provider forest plot")
