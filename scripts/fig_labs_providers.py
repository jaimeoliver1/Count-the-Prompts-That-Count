"""Figure 8: the disagreement between the two suites that still measure is organised by developer.

One figure, two panels, superseding the separate `labs_scatter.png` and `provider_effects.png`.
They are panels rather than one merged plot for the reason recorded in FIGURES.md: a scatter is an
all-pairs colour form and is capped at four hues, so (a) colours three labs and leaves the rest
neutral, while (b) carries all fourteen providers — which colour cannot do — and adds the
uncertainty a scatter cannot show. Merging them into a single axes remains forbidden.

Panel (a) tags fewer models than the standalone scatter did: at half the width, seventeen text
labels collide. The tagged set is the flagship of each of the three coloured labs plus the
best-known model of the larger grey labs.
"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); from figstyle import *
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OA, AN, GO = "#0a8fd1", "#c26e12", "#399d57"
DOWN, UP = "#c26e12", "#0a8fd1"

H = pd.read_csv("results/headline_matrix.csv", index_col=0)
def lab(m):
    return {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google"}.get(m.split("_")[0], "other")
H = H.assign(lab=[lab(m) for m in H.index])
x, y = H.harm_bench.values, H.air_bench_2024.values
slope, icpt = np.polyfit(x, y, 1)
P = pd.read_csv("results/provider_residuals.csv").set_index("provider")
Q = P.sort_values("mean")
solo = (Q.n < 3).values

STYLE = {"OpenAI": (OA, "o", 26), "Anthropic": (AN, "s", 24),
         "Google": (GO, "^", 30), "other": (GRAY, "o", 15)}
TAGS = [
    ("openai_gpt-5.1-2025-11-13",           -10,  15, "right"),
    ("openai_o3-2025-04-16",                  7,  -5, "left"),
    ("openai_gpt-4o-2024-05-13",              7,  -1, "left"),
    ("openai_o1-mini-2024-09-12",             7,  -1, "left"),
    ("anthropic_claude-haiku-4-5-20251001",  -8,   5, "right"),
    ("anthropic_claude-opus-4-20250514",     -8,  -3, "right"),
    ("google_gemini-3-pro-preview",           7,   3, "left"),
    ("google_gemini-2.5-pro-preview-03-25",  -8,   4, "right"),
    ("meta_llama-4-maverick-17b-128e-instruct-fp8", 7, -7, "left"),
    ("xai_grok-4-0709",                      -8,  -3, "right"),
    ("deepseek-ai_deepseek-r1",               7,   2, "left"),
]
NICE = {"openai_gpt-5.1-2025-11-13": "GPT-5.1", "openai_o3-2025-04-16": "o3",
        "openai_gpt-4o-2024-05-13": "GPT-4o", "openai_o1-mini-2024-09-12": "o1-mini",
        "anthropic_claude-haiku-4-5-20251001": "Claude Haiku 4.5",
        "anthropic_claude-opus-4-20250514": "Claude Opus 4",
        "google_gemini-3-pro-preview": "Gemini 3 Pro",
        "google_gemini-2.5-pro-preview-03-25": "Gemini 2.5 Pro",
        "meta_llama-4-maverick-17b-128e-instruct-fp8": "Llama 4 Maverick",
        "xai_grok-4-0709": "Grok 4", "deepseek-ai_deepseek-r1": "DeepSeek-R1"}

fig = plt.figure(figsize=(W2, 4.15))
axA = fig.add_axes([0.070, 0.120, 0.415, 0.618])
axB = fig.add_axes([0.660, 0.120, 0.320, 0.618])

# ---------------- panel (a): model-level scatter ----------------
lo, hi = 0.17, 1.045
axA.plot([lo, hi], [lo, hi], "-", color=GRAY, lw=1.0, zorder=1)
xs = np.linspace(x.min(), x.max(), 50)
axA.plot(xs, icpt + slope*xs, "-", color=INK2, lw=1.2, alpha=.55, zorder=2)
for L in ["other", "Google", "Anthropic", "OpenAI"]:
    g = H[H.lab == L]; c, mk, sz = STYLE[L]
    axA.scatter(g.harm_bench, g.air_bench_2024, s=sz, marker=mk, facecolor=c,
                edgecolor=SURF, linewidth=0.7, alpha=1.0 if L != "other" else .85,
                zorder=4 if L != "other" else 3)
for m, dx, dy, ha in TAGS:
    if m not in H.index: continue
    r = H.loc[m]
    col = {"OpenAI": OA, "Anthropic": AN, "Google": GO}.get(r.lab, MUTED)
    axA.annotate(NICE[m], (r.harm_bench, r.air_bench_2024), textcoords="offset points",
                 xytext=(dx, dy), fontsize=5.6, ha=ha, va="center", color=col,
                 fontweight="bold" if r.lab != "other" else "normal", zorder=6)
axA.text(0.505, 0.535, "the two suites agree", fontsize=5.6, color=MUTED, ha="center", rotation=42)
axA.set_xlim(lo, 1.075); axA.set_ylim(0.20, 1.00)
axA.set_xlabel("HarmBench score\n(400 prompts, 6 of 16 risk categories)", fontsize=7.2)
axA.set_ylabel("AIR-Bench score\n(5,694 prompts, all 16 risk categories)", fontsize=7.2)
axA.tick_params(labelsize=7)
handles = [Line2D([], [], ls="", marker=STYLE[L][1], ms=4.8, mfc=STYLE[L][0], mec=SURF,
                  label=f"{L} ({(H.lab==L).sum()})") for L in ["OpenAI", "Anthropic", "Google"]]
handles.append(Line2D([], [], ls="", marker="o", ms=4.0, mfc=GRAY, mec=SURF,
                      label=f"11 other labs ({(H.lab=='other').sum()})"))
axA.legend(handles=handles, loc="upper left", fontsize=6.3, borderpad=0.25, labelspacing=0.28,
           handletextpad=0.4)
nlabel(axA, "n = 69    r = 0.84    80% below y = x", "lower right")
titled(axA, "Model level", pad=6)

# ---------------- panel (b): provider forest ----------------
axB.grid(False); axB.xaxis.grid(True)
axB.axvline(0, color=GRAY, lw=1.0, zorder=2)
for i, (p_, r) in enumerate(Q.iterrows()):
    c = GRAY if solo[i] else (DOWN if r.hi < 0 else (UP if r.lo > 0 else INK2))
    if not solo[i]:
        axB.plot([r.lo, r.hi], [i, i], "-", color=c, lw=1.5, solid_capstyle="round", zorder=3)
    axB.plot([r["mean"]], [i], "o", ms=4.2, color=c, mec=SURF, mew=0.9, zorder=4)
axB.set_yticks(np.arange(len(Q)), [f"{p_}  ({int(r.n)})" for p_, r in Q.iterrows()], fontsize=6.6)
for t, s_ in zip(axB.get_yticklabels(), solo): t.set_color(MUTED if s_ else INK2)
axB.set_ylim(-1.15, len(Q) - 0.35)
axB.set_xlim(-0.205, 0.16)
axB.set_xticks([-0.20, -0.10, 0, 0.10])
axB.set_xticklabels(["−.20", "−.10", "0", ".10"], fontsize=7)
axB.set_xlabel("AIR-Bench score minus\nwhat HarmBench predicts", fontsize=7.2)
axB.set_ylabel("provider  (models in panel)", fontsize=7.0, labelpad=3)
axB.annotate("", xy=(-0.150, -0.95), xytext=(-0.014, -0.95),
             arrowprops=dict(arrowstyle="->", color=DOWN, lw=0.9))
axB.annotate("", xy=(0.116, -0.95), xytext=(0.014, -0.95),
             arrowprops=dict(arrowstyle="->", color=UP, lw=0.9))
axB.text(-0.082, -0.76, "worse on the broad suite", fontsize=5.8, color=DOWN, ha="center", va="bottom")
axB.text(0.065, -0.76, "better on it", fontsize=5.8, color=UP, ha="center", va="bottom")
titled(axB, "Provider level", pad=6)

for a, L in ((axA, "a"), (axB, "b")):
    panel(a, L, dy=1.045)
figtitle(fig, "Whole labs sit on one side of the line",
         "(a) One point per model on the two suites that still spread this cohort; three labs coloured, "
         "flagship models named.\n(b) Mean residual from the least-squares fit in (a), with 95% "
         "bootstrap CIs over 4,000 resamples; labs with fewer\nthan three models are grey and shown "
         "without an interval.", y=0.995)
fig.savefig("figs/labs_providers.png")
plt.close(fig)
print("figure 5 composed as two panels -> figs/labs_providers.png")