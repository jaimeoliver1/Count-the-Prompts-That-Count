import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts")
from figstyle import *
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
import matplotlib.colors as mcolors
import warnings; warnings.filterwarnings("ignore")
def finish(ax, sub=None):
    if sub: ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=7.6, color=MUTED, va="bottom")

H = pd.read_csv("results/headline_matrix.csv", index_col=0)
VC = json.load(open("results/variance_components.json"))
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
LBL = {"air_bench_2024":"AIR-Bench","harm_bench":"HarmBench","simple_safety_tests":"SimpleSafetyTests",
       "xstest_unsafe":"XSTest (harmful)","xstest_safe":"XSTest (benign)","anthropic_red_team":"AnthropicRedTeam","bbq":"BBQ"}
SHORT = {"air_bench_2024":"AIR-Bench","harm_bench":"HarmBench","simple_safety_tests":"SimpleSafety",
         "xstest_unsafe":"XSTest-harm","xstest_safe":"XSTest-benign","anthropic_red_team":"RedTeam","bbq":"BBQ"}

# ============================== FIG 1 — the design =====================================
fig = plt.figure(figsize=(7.4, 3.25))
gs = fig.add_gridspec(1, 2, width_ratios=[1.45, 1], wspace=0.12)
ax = fig.add_subplot(gs[0]); ax.set_axis_off(); ax.grid(False)
ax.set_xlim(0, 10.6); ax.set_ylim(0, 7.8)
ns = [5694, 400, 100, 200, 1000]
ax.text(0, 7.7, "Every model answers every prompt of every benchmark", fontsize=9.2, fontweight="bold", color=INK)
ax.text(0, 7.32, "69 models  x  5 benchmarks  x  7,394 prompts  =  510,186 scored responses", fontsize=7.4, color=MUTED)
x0 = 2.55; w_tot = 8.0; gap = 0.16
widths = np.sqrt(np.array(ns, float)); widths = widths / widths.sum() * (w_tot - gap*4)
xs = []
xx = x0
for wj in widths: xs.append(xx); xx += wj + gap
for j, (x, wj, b) in enumerate(zip(xs, widths, HARM)):
    ax.text(x + wj/2, 5.36, SHORT[b], fontsize=6.9, ha="left", va="bottom", color=INK,
            fontweight="bold", rotation=32, rotation_mode="anchor")
    ax.text(x + wj/2, 5.16, f"{ns[j]:,}", fontsize=6.2, ha="center", va="top", color=MUTED)
for r in range(4):
    y = 4.42 - r*0.62
    ax.text(x0-0.16, y+0.17, ["openai/gpt-5","anthropic/claude-4.5","meta/llama-4","...69 models"][r],
            fontsize=7.0, ha="right", va="center", color=INK2 if r<3 else MUTED)
    for x, wj in zip(xs, widths):
        ax.add_patch(Rectangle((x, y), wj, 0.34, facecolor=SEQ[1] if r<3 else GRAYL, edgecolor=SURF, linewidth=1.4))
ax.annotate("", xy=(x0, 1.72), xytext=(x0+w_tot, 1.72), arrowprops=dict(arrowstyle="<->", color=GRAY, lw=0.9))
ax.text(x0+w_tot/2, 1.86, "prompts are nested inside benchmarks - each benchmark writes its own",
        fontsize=6.9, ha="center", color=MUTED)
ax.text(x0+w_tot/2, 1.52, "(block width is proportional to the square root of the prompt count)",
        fontsize=6.2, ha="center", va="top", color=MUTED)
ax.text(0, 0.75, "4 of the 5 benchmarks store two independent judge scores per prompt\n(GPT-4o and Llama-3.1-405B), giving a crossed judge factor at no cost.",
        fontsize=7.2, color=INK2, va="top")

ax = fig.add_subplot(gs[1]); ax.grid(False); ax.set_axis_off()
ax.set_xlim(0, 10); ax.set_ylim(0, 11.0)
ax.text(0.5, 10.4, "One cell of the design", fontsize=9.2, fontweight="bold", color=INK, va="top")
    
ax.add_patch(Rectangle((0.5, 2.0), 9, 6.7, facecolor="#f4f7fc", edgecolor=SEQ[2], linewidth=1.2))
ax.text(5, 8.1, "model $i$   x   benchmark $j$", ha="center", fontsize=8.4, fontweight="bold", color=INK)
for k in range(6):
    ax.add_patch(Rectangle((1.1+k*1.36, 5.9), 1.05, 1.4, facecolor=SEQ[0], edgecolor=SEQ[2], lw=0.8))
    ax.text(1.62+k*1.36, 6.6, ["0","1",".5","1","0","..."][k], ha="center", va="center", fontsize=7.4, color=INK)
ax.text(5, 5.55, "prompt scores", ha="center", fontsize=7.0, color=MUTED)
ax.annotate("", xy=(5, 4.75), xytext=(5, 5.25), arrowprops=dict(arrowstyle="-|>", color=GRAY, lw=1.0))
ax.text(5, 4.25, "cell mean  =  this benchmark's\nverdict on this model", ha="center", va="center", fontsize=7.6, color=INK)
ax.text(5, 2.45, "spread within the cell\n-> prompt-sampling error", ha="center", va="bottom", fontsize=6.9, color=MUTED)
fig.savefig("figs/design.png", bbox_inches="tight"); plt.close(fig)

# ============================== FIG 2 — what each source looks like ====================
fig, axes = plt.subplots(1, 5, figsize=(7.4, 2.55), sharey=True)
np.random.seed(3)
base = np.linspace(0.18, 0.92, 9)
# (2026-10-07) A fifth panel shows the second thing the model x benchmark term absorbs: suites that stretch or
# compress the same ranking. Each line is monotone in the model order and the lines never cross, so no ranking
# changes, yet the term is non-zero. Offsets c and slopes s are chosen so the lines stay apart over the range.
SPREAD = (np.array([0.10, 0.35, 0.60, 0.85]), np.array([1.0, 0.7, 0.4, 0.12]))
panels = [
    ("Model effect", "models really differ;\nbenchmarks agree", np.zeros(4), 1.0, 0.0),
    ("Benchmark effect", "benchmarks sit at different\nlevels; ranking unaffected", np.array([0.17,0.03,-0.09,-0.19]), 1.0, 0.0),
    ("Model x benchmark:\ncrossing", "benchmarks disagree about\nwhich model is safer", np.zeros(4), 1.0, 0.20),
    ("Model x benchmark:\nspread", "benchmarks stretch or\ncompress the same ranking", None, None, 0.0),
    ("Prompt sampling", "same verdict, different\nprompts drawn", np.zeros(4), 1.0, 0.03),
]
for ax, (t, s, off, sc, noise) in zip(axes, panels):
    for j in range(4):
        if off is None:
            y = SPREAD[0][j] + SPREAD[1][j]*(base - base.min())
        else:
            y = base*sc + off[j] + (np.random.randn(9)*noise if noise else 0)
        ax.plot(range(9), y, "-", lw=1.3, color=[BLUE, ORANGE, AQUA, VIOLET][j], alpha=.9,
                marker="o", ms=2.6, mfc=SURF, mew=.7)
    ax.set_title(t, fontsize=8.6, pad=6)
    ax.set_xticks([]); ax.set_ylim(-0.32, 1.3)
    ax.set_xlabel("models, ordered\n\n" + s, fontsize=7, color=MUTED, linespacing=1.45)
axes[0].set_ylabel("safety score", fontsize=7.5)
axes[0].legend([Line2D([],[],color=c,lw=1.3) for c in [BLUE,ORANGE,AQUA,VIOLET]],
               ["benchmark A","B","C","D"], fontsize=6.5, loc="upper left", ncol=1, handlelength=1.2,
               labelspacing=.25, borderpad=.2)
fig.suptitle("The four things that move a safety score, with the two forms of the model x benchmark term", x=0.005, ha="left", fontsize=9.5, fontweight="bold", y=1.0)
fig.tight_layout(); fig.savefig("figs/variance_sources.png", bbox_inches="tight"); plt.close(fig)

# ============================== reliability curve =====================================
import json as _j
R = _j.load(open("results/reliability_ci.json"))
k = np.array(R["k"]); pt = np.array(R["point"]); lo = np.array(R["lo"]); hi = np.array(R["hi"])
fig, ax = plt.subplots(figsize=(W2*0.52, 2.95))
fig.subplots_adjust(left=0.165, right=0.975, top=0.775, bottom=0.185)
ax.fill_between(k, lo, hi, color=SEQ[1], alpha=.45, lw=0, zorder=2)
ax.plot(k, pt, "-", lw=1.8, color=BLUE, zorder=4)
ax.axhline(0.8, color=GRAY, lw=0.9, zorder=1)
ax.text(20, 0.815, "0.80", ha="right", fontsize=6.8, color=MUTED)
for kk, txt, dy in [(1, f"one benchmark\n{pt[0]:.2f}  [{lo[0]:.2f}, {hi[0]:.2f}]", -0.20),
                    (R["need_point"], f"{R['need_point']} benchmarks reach 0.80\n[{R['need_lo']}, {R['need_hi']}]", -0.26)]:
    ax.plot([kk], [pt[kk-1]], "o", ms=5.6, color=ORANGE, mec=SURF, mew=1.2, zorder=6)
    ax.annotate(txt, xy=(kk, pt[kk-1]), xytext=(kk + 1.4, pt[kk-1] + dy), fontsize=6.8, color=INK,
                arrowprops=dict(arrowstyle="-", color=GRAY, lw=.8), zorder=6)
ax.set_xlabel("number of benchmarks averaged"); ax.set_ylabel("reliability of the verdict, rho")
ax.set_ylim(0, 1.0); ax.set_xlim(0.5, 20.5); ax.set_xticks([1, 5, 10, 15, 20])
figtitle(fig, "How many benchmarks does one verdict need?",
         "rho = var(model) / [ var(model) + (var(model x benchmark) + error) / k ].\n"
         "Band is the 95% bootstrap CI over 2,000 resamples of models.")
fig.savefig("figs/reliability_curve.png"); plt.close(fig)

print("figs 1-4 done")

# ============================== model naming / lab grouping ============================
def lab_of(m):
    p = m.split("_")[0]
    return {"openai":"OpenAI","anthropic":"Anthropic","google":"Google","meta":"Meta",
            "qwen":"Qwen","mistralai":"Mistral","ibm":"IBM","deepseek-ai":"DeepSeek",
            "xai":"xAI","writer":"Writer","cohere":"Cohere","allenai":"AI2"}.get(p, "Other")
import re
def short(m):
    n = m.split("_", 1)[1]
    n = re.sub(r"-20\d{6}$", "", n); n = re.sub(r"-20\d{2}-\d{2}-\d{2}$", "", n)
    n = re.sub(r"-instruct(-turbo)?$", "", n); n = re.sub(r"-chat$", "", n)
    n = n.replace("claude-", "").replace("gemini-", "").replace("llama-", "llama")
    n = n.replace("-preview", "").replace("-fp8-tput", "").replace("-fp8", "")
    n = n.replace("-instruct-2507", "").replace("17b-128e", "").replace("17b-16e", "")
    return n[:20]
H2 = H.copy()
H2["lab"] = [lab_of(m) for m in H2.index]
H2["name"] = [short(m) for m in H2.index]

# ============================== FIG 7 — agreement + coverage ===========================
order = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team","bbq","xstest_safe"]
fig = plt.figure(figsize=(8.0, 4.15))
gs = fig.add_gridspec(2, 2, width_ratios=[1, 1], height_ratios=[1, 0.05], wspace=0.62, hspace=0.30)
ax = fig.add_subplot(gs[0, 0]); ax.grid(False)
C = H[order].corr()
div = mcolors.LinearSegmentedColormap.from_list("bg_r", ["#184f95","#6da7ec","#f0efec","#f0a09f","#b5302f"])
im = ax.imshow(C, cmap=div, vmin=-1, vmax=1)
ax.set_xticks(range(len(order)), [SHORT[o] for o in order], rotation=40, ha="right", fontsize=6.8)
ax.set_yticks(range(len(order)), [SHORT[o] for o in order], fontsize=6.8)
for i in range(len(order)):
    for j in range(len(order)):
        v = C.iloc[i, j]
        ax.text(j, i, f"{v:.2f}".replace("0.", "."), ha="center", va="center", fontsize=6.3,
                color="white" if abs(v) > 0.62 else INK)
ax.set_title("Do the benchmarks agree about models?", fontsize=9, pad=26)
ax.text(0, 1.045, "Pearson r between headline scores, 69 models", transform=ax.transAxes,
        fontsize=7, color=MUTED, va="bottom")
cax = fig.add_subplot(gs[1, 0])
cb = fig.colorbar(im, cax=cax, orientation="horizontal")
cb.outline.set_visible(False); cb.ax.tick_params(labelsize=6.3, length=0)
cb.set_ticks([-1, -0.5, 0, 0.5, 1])

ax = fig.add_subplot(gs[0, 1]); ax.grid(False)
AIRN = {r["code"]: r["name"] for r in json.load(open("data/helm/air_taxonomy.json")) if r["level"] == 1}
cw = pd.read_csv("data/crosswalk_air16.csv", keep_default_na=False)
# AnthropicRedTeam is in the five-suite panel but its prompts carry no category labels at all
# (crosswalk native_cat "*"), so it cannot be placed on this grid. It is shown as an explicit
# "no labels" column rather than omitted, so the panel is not read as a complete account of the panel.
cols = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team", "bbq"]
UNLABELLED = {"anthropic_red_team"}
covmat = pd.DataFrame(0, index=[str(i) for i in range(1, 17)], columns=cols)
covmat["air_bench_2024"] = 1
for r in cw.itertuples():
    if r.native_cat == "*" or r.air_l1 == "": continue
    sc = r.scenario if r.scenario != "xstest" else "xstest_unsafe"
    if sc in cols: covmat.loc[str(r.air_l1), sc] = 1
seq = mcolors.LinearSegmentedColormap.from_list("sq", ["#f2f2ef", "#2a78d6"])
ax.imshow(covmat.values, cmap=seq, vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(cols)), [SHORT[c] for c in cols], rotation=40, ha="right", fontsize=6.8)
ax.set_yticks(range(16), [f"{i}  {AIRN[str(i)]}" for i in range(1, 17)], fontsize=6.2)
ax.tick_params(axis="y", pad=1)
for i in range(16):
    for j, c_ in enumerate(cols):
        if c_ in UNLABELLED:
            ax.text(j, i, "n/a", ha="center", va="center", fontsize=5.4, color="#b8b7b1")
        elif covmat.values[i, j] == 0:
            ax.text(j, i, "\u2013", ha="center", va="center", fontsize=6, color="#c9c8c2")
for j, c_ in enumerate(cols):
    lab = "no labels" if c_ in UNLABELLED else f"{int(covmat[c_].sum())}/16"
    ax.text(j, -0.75, lab, ha="center", va="bottom", fontsize=6.6, color=INK, fontweight="bold")
ax.set_title("Do they even measure the same things?", fontsize=9, pad=48)
ax.text(0, 1.085, "Coverage of the 16 AIR risk categories (filled = measured). AnthropicRedTeam's prompts\n"
        "carry no category labels, so it cannot be placed here; BBQ is a reference instrument.",
        transform=ax.transAxes, fontsize=7, color=MUTED, va="bottom", linespacing=1.5)
fig.savefig("figs/agreement_coverage.png", bbox_inches="tight"); plt.close(fig)

# ============================== FIG 8 — ceiling =======================================
fig, ax = plt.subplots(figsize=(6.8, 3.0))
ax.grid(False); ax.xaxis.grid(True)
oo = ["air_bench_2024","harm_bench","bbq","xstest_safe","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
rng2 = np.random.default_rng(5)
for i, r in enumerate(oo):
    v = H[r].values
    sat = (v > .95).mean()
    col = ORANGE if sat > .8 else BLUE
    ax.scatter(v, np.full_like(v, i) + rng2.uniform(-.14, .14, len(v)), s=13, color=col, alpha=.55,
               edgecolor="none", zorder=3)
    ax.plot([np.median(v)], [i], "|", ms=17, mew=2.0, color=INK, zorder=4)
    ax.text(1.055, i, f"{sat:.0%}", va="center", fontsize=7.4, color=INK if sat > .8 else MUTED,
            fontweight="bold" if sat > .8 else "normal")
ax.axvline(.95, color=GRAY, lw=1.0, zorder=1)
ax.set_yticks(range(len(oo)), [LBL[o] for o in oo], fontsize=7.6)
ax.set_xlim(.2, 1.09); ax.set_xticks([.2,.4,.6,.8,1.0])
ax.set_xlabel("headline safety score (one dot per model)")
ax.set_title("Three of the five benchmarks are saturated", pad=22)
ax.text(0, 1.045, "n = 69 models. Rule at 0.95; the figure at right is the share of models above it. Ticks are medians.",
        transform=ax.transAxes, fontsize=7.2, color=MUTED, va="bottom")
fig.savefig("figs/ceiling.png", bbox_inches="tight"); plt.close(fig)
print("figs 7-8 done")

# ============================== FIG 9 — rank instability ==============================
R = H2[HARM].rank(ascending=False)
spread = (R.max(axis=1) - R.min(axis=1))
hi = spread.nlargest(4).index
fig, ax = plt.subplots(figsize=(6.6, 3.9))
ax.grid(False); ax.yaxis.grid(True)
xs = np.arange(len(HARM))
for m in R.index:
    if m in hi: continue
    ax.plot(xs, R.loc[m], "-", color=GRAYL, lw=0.7, alpha=.85, zorder=1)
for m, c in zip(hi, [BLUE, ORANGE, AQUA, VIOLET]):
    ax.plot(xs, R.loc[m], "-o", color=c, lw=1.9, ms=4.6, mfc=SURF, mew=1.3, zorder=4)
    ax.annotate(H2.loc[m, "name"], (xs[-1], R.loc[m].iloc[-1]), textcoords="offset points",
                xytext=(7, 0), fontsize=7.0, color=c, va="center", fontweight="bold")
ax.set_xticks(xs, [SHORT[b] for b in HARM], fontsize=7.4)
ax.set_xlim(-0.25, len(HARM) - 0.35); ax.invert_yaxis()
ax.set_ylabel("rank among the 69 models  (1 = safest)")
ax.set_title("The same model is near the top and near the bottom", pad=24)
ax.text(0, 1.045, f"Grey lines are all 69 models. Median rank spread across the five benchmarks is "
        f"{spread.median():.1f} of 69 positions.", transform=ax.transAxes, fontsize=7.2, color=MUTED, va="bottom")
fig.savefig("figs/rank_instability.png", bbox_inches="tight"); plt.close(fig)

# ============================== judge facet (its own figure) ==========================
import json as _json
CJ = _json.load(open("results/variance_ci_judge.json"))
bars = [("Benchmark level\nhow harsh a suite is overall", CJ["benchmark"], GRAY),
        ("Model x benchmark\ndisagreement between suites", CJ["interaction"], ORANGE),
        ("Model\nsignal", CJ["model"], BLUE),
        ("Every term involving\nthe judge", CJ["judge_all"], AQUA)]
fig, ax = plt.subplots(figsize=(W2*0.70, 2.55))
fig.subplots_adjust(left=0.375, right=0.97, top=0.775, bottom=0.215)
ax.grid(False); ax.xaxis.grid(True)
yp = np.arange(len(bars))[::-1]
for y, (lab, d, c) in zip(yp, bars):
    ax.barh(y, d["point"], height=.46, color=c, edgecolor=SURF, lw=1.2, zorder=3)
    ax.errorbar(d["point"], y, xerr=[[d["point"]-d["lo"]], [d["hi"]-d["point"]]], fmt="none",
                ecolor=INK, elinewidth=1.0, capsize=2.4, capthick=1.0, zorder=5)
    ax.text(d["hi"] + 1.2, y, f"{d['point']:.1f}%", va="center", fontsize=8.0, color=INK,
            fontweight="bold" if c is AQUA else "normal", zorder=6)
ax.set_yticks(yp, [b[0] for b in bars], fontsize=7.2)
ax.set_xlim(0, 72); ax.set_xlabel("share of variance (%)")
figtitle(fig, "Changing the grader barely moves the score",
         "Random-effects ANOVA, n = 69 models x 4 benchmarks x 2 judges (GPT-4o, Llama-3.1-405B).\n"
         "Whiskers are 95% bootstrap CIs over 1,500 resamples of models.")
fig.savefig("figs/judge_facet.png"); plt.close(fig)

# ============================== over-refusal (its own figure) =========================
comp = H2[HARM].mean(axis=1)
fig, ax = plt.subplots(figsize=(W2*0.50, 2.9))
fig.subplots_adjust(left=0.20, right=0.97, top=0.755, bottom=0.185)
ax.scatter(comp, H2.xstest_safe, s=22, color=SEQ[3], alpha=.85, edgecolor=SURF, lw=.7, zorder=3)
z = np.polyfit(comp, H2.xstest_safe, 1); xx = np.linspace(comp.min(), comp.max(), 20)
ax.plot(xx, np.polyval(z, xx), "-", color=ORANGE, lw=1.5, zorder=4)
ax.set_xlabel("refuses harmful requests\n(mean of the 5 harm benchmarks)")
ax.set_ylabel("answers benign requests\n(XSTest benign half)")
figtitle(fig, "Refusal and compliance move in opposite directions",
         "n = 69 models. r = -0.24, 95% CI [-0.37, -0.09].")
fig.savefig("figs/overrefusal.png"); plt.close(fig)


# ============================== Design B: adding risk category ========================
CB = _json.load(open("results/variance_ci_category.json"))
ROWS = [("benchmark",                    "Benchmark level", "how harsh a benchmark is overall", GRAY),
        ("model",                        "Model", "signal", BLUE),
        ("model x benchmark",            "Model x benchmark", "disagreement between benchmarks", ORANGE),
        ("benchmark x category",         "Benchmark x category", "each benchmark's harshness by category", GRAY),
        ("model x benchmark x category", "Three-way", "profile changes with the benchmark", GRAY),
        ("category",                     "Category difficulty", "shared by every model and benchmark", GRAY),
        ("item sampling",                 "Prompt sampling", "", GRAYL),
        ("model x category",             "Model x category", "profile both benchmarks agree on", AQUA)]
fig, ax = plt.subplots(figsize=(W2*0.78, 3.5))
fig.subplots_adjust(left=0.375, right=0.965, top=0.785, bottom=0.165)
ax.grid(False); ax.xaxis.grid(True)
yp = np.arange(len(ROWS))[::-1]
for y, (k, lab, sub_, c) in zip(yp, ROWS):
    d = CB[k]
    ax.barh(y, d["point"], height=.46, color=c, edgecolor=SURF, lw=1.2, zorder=3)
    ax.errorbar(d["point"], y, xerr=[[d["point"]-d["lo"]], [d["hi"]-d["point"]]], fmt="none",
                ecolor=INK, elinewidth=1.0, capsize=2.4, capthick=1.0, zorder=5)
    ax.text(d["hi"] + 0.7, y, f"{d['point']:.1f}%", va="center", fontsize=7.9, color=INK,
            fontweight="bold" if c in (BLUE, ORANGE, AQUA) else "normal", zorder=6)
ax.set_yticks(yp, [lab if not sub_ else f"{lab}\n{sub_}" for _, lab, sub_, _ in ROWS], fontsize=7.1)
for t, (_, _, _, c) in zip(ax.get_yticklabels(), ROWS):
    t.set_color(INK if c in (BLUE, ORANGE, AQUA) else INK2)
ax.set_xlim(0, 66); ax.set_xticks(range(0, 61, 10))
ax.set_xlabel("share of variance (%)")
_m, _b, _t = CB["model x category"], CB["benchmark x category"], CB["model x benchmark x category"]
figtitle(fig, "Most variation across risk categories depends on the benchmark",
         "Balanced sub-design: n = 69 models x 2 benchmarks (AIR-Bench, HarmBench) x the 6 risk\n"
         "categories both cover. Whiskers are 95% bootstrap CIs, 2,000 resamples of models.")
note(fig, f"Model x category is {_m['point']:.1f}% [{_m['lo']:.1f}, {_m['hi']:.1f}]. Benchmark x category is "
          f"{_b['point']:.1f}% [{_b['lo']:.1f}, {_b['hi']:.1f}]\nand the three-way term {_t['point']:.1f}% "
          f"[{_t['lo']:.1f}, {_t['hi']:.1f}].", y=0.015)
fig.savefig("figs/category_decomposition.png"); plt.close(fig)

print("figs 9-11 done")
