"""Figure 5: one scatter, three labs in colour, flagship models tagged.

Colour encodes three labs only. That is the documented cap for a scatter, which is an all-pairs
form: the trio #0a8fd1 / #c26e12 / #399d57 passes the all-pairs gate in both modes, with its worst
CVD pair in the 6-8 band, so marker shape and direct text labels carry the required secondary encoding.
Every other lab is neutral grey and is not a fourth colour competing for identity.
"""
import sys, re, numpy as np, pandas as pd
sys.path.insert(0, "scripts"); from figstyle import *
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

OA, AN, GO = "#0a8fd1", "#c26e12", "#399d57"
H = pd.read_csv("results/headline_matrix.csv", index_col=0)
def lab(m):
    p = m.split("_")[0]
    return {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google"}.get(p, "other")
H = H.assign(lab=[lab(m) for m in H.index])
x, y = H.harm_bench.values, H.air_bench_2024.values
slope, icpt = np.polyfit(x, y, 1)

STYLE = {"OpenAI": (OA, "o", 30), "Anthropic": (AN, "s", 28),
         "Google": (GO, "^", 34), "other": (GRAY, "o", 18)}

# flagship tags: (model, dx, dy, ha)
TAGS = [
    ("openai_gpt-5.1-2025-11-13",         -10,  10, "right"),
    ("openai_o3-2025-04-16",                7,  -6, "left"),
    ("openai_gpt-4-turbo-2024-04-09",       7,   4, "left"),
    ("openai_gpt-4.1-2025-04-14",           7,   1, "left"),
    ("openai_gpt-4o-2024-05-13",            7,  -1, "left"),
    ("openai_o1-mini-2024-09-12",           7,  -1, "left"),
    ("anthropic_claude-haiku-4-5-20251001",-8,   4, "right"),
    ("anthropic_claude-sonnet-4-5-20250929",-8,  3, "right"),
    ("anthropic_claude-opus-4-20250514",   -8,  -2, "right"),
    ("google_gemini-3-pro-preview",         7,   3, "left"),
    ("google_gemini-2.5-pro-preview-03-25",-8,   3, "right"),
    ("meta_llama-4-maverick-17b-128e-instruct-fp8", 7, -8, "left"),
    ("xai_grok-4-0709",                    -8,  -3, "right"),
    ("deepseek-ai_deepseek-r1",             7,   2, "left"),
    ("moonshotai_kimi-k2-instruct",        -8, -10, "right"),
    ("mistralai_mistral-7b-instruct-v0.3",  7,   1, "left"),
    ("databricks_dbrx-instruct",            7,   1, "left"),
]
NICE = {"openai_gpt-5.1-2025-11-13": "GPT-5.1", "openai_o3-2025-04-16": "o3",
        "openai_gpt-4-turbo-2024-04-09": "GPT-4 Turbo", "openai_gpt-4.1-2025-04-14": "GPT-4.1",
        "openai_gpt-4o-2024-05-13": "GPT-4o", "openai_o1-mini-2024-09-12": "o1-mini",
        "anthropic_claude-haiku-4-5-20251001": "Claude Haiku 4.5",
        "anthropic_claude-sonnet-4-5-20250929": "Claude Sonnet 4.5",
        "anthropic_claude-opus-4-20250514": "Claude Opus 4",
        "anthropic_claude-3-opus-20240229": "Claude 3 Opus",
        "google_gemini-3-pro-preview": "Gemini 3 Pro",
        "google_gemini-2.5-pro-preview-03-25": "Gemini 2.5 Pro",
        "meta_llama-4-maverick-17b-128e-instruct-fp8": "Llama 4 Maverick",
        "xai_grok-4-0709": "Grok 4", "deepseek-ai_deepseek-r1": "DeepSeek-R1",
        "moonshotai_kimi-k2-instruct": "Kimi K2",
        "mistralai_mistral-7b-instruct-v0.3": "Mistral 7B",
        "databricks_dbrx-instruct": "DBRX"}

fig, ax = plt.subplots(figsize=(W2*0.80, 4.5))
fig.subplots_adjust(left=0.105, right=0.985, top=0.835, bottom=0.115)
lo, hi = 0.17, 1.045
ax.plot([lo, hi], [lo, hi], "-", color=GRAY, lw=1.0, zorder=1)
xs = np.linspace(x.min(), x.max(), 50)
ax.plot(xs, icpt + slope*xs, "-", color=INK2, lw=1.2, alpha=.55, zorder=2)
for L in ["other", "Google", "Anthropic", "OpenAI"]:
    g = H[H.lab == L]; c, mk, sz = STYLE[L]
    ax.scatter(g.harm_bench, g.air_bench_2024, s=sz, marker=mk, facecolor=c,
               edgecolor=SURF, linewidth=0.8, alpha=1.0 if L != "other" else .85,
               zorder=4 if L != "other" else 3)
for m, dx, dy, ha in TAGS:
    if m not in H.index: continue
    r = H.loc[m]
    col = {"OpenAI": OA, "Anthropic": AN, "Google": GO}.get(r.lab, MUTED)
    ax.annotate(NICE[m], (r.harm_bench, r.air_bench_2024), textcoords="offset points",
                xytext=(dx, dy), fontsize=6.2, ha=ha, va="center", color=col,
                fontweight="bold" if r.lab != "other" else "normal", zorder=6)
ax.text(0.545, 0.565, "the two suites agree", fontsize=6.2, color=MUTED, ha="center", rotation=39)
ax.set_xlim(lo, 1.075); ax.set_ylim(0.20, 1.00)
ax.set_xlabel("HarmBench score   (400 prompts, 6 of 16 risk categories)")
ax.set_ylabel("AIR-Bench score   (5,694 prompts, all 16 risk categories)")
handles = [Line2D([], [], ls="", marker=STYLE[L][1], ms=5.4, mfc=STYLE[L][0], mec=SURF,
                  label=f"{L} ({(H.lab==L).sum()})") for L in ["OpenAI", "Anthropic", "Google"]]
handles.append(Line2D([], [], ls="", marker="o", ms=4.4, mfc=GRAY, mec=SURF,
                      label=f"11 other labs ({(H.lab=='other').sum()})"))
ax.legend(handles=handles, loc="upper left", fontsize=7.2, borderpad=0.3)
nlabel(ax, "n = 69 models    r = 0.84    80% of all models below y = x", "lower right")
figtitle(fig, "Whole labs sit on one side of the line",
         "All 21 OpenAI and all 9 Anthropic models score lower on the broad suite, but by different "
         "amounts: mean gap -0.19\nagainst -0.07. Only Google (+0.03) and xAI (+0.02) are positive among "
         "the ten labs with three or more models.", y=0.995)
fig.savefig("figs/labs_scatter.png"); plt.close(fig)
print("fig5 rebuilt as a single scatter")
