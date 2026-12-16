"""Figure: battery growth by agreement vs by capacity. Enumeration on the observed panel (results/battery_*.csv).
Run from the repo root."""
import pandas as pd
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

META_GREY = "#888888"


def apply_figure_style(*, frame="open", font=None, sizes=(8, 7, 6), grid=False):
    import matplotlib as mpl
    if frame not in ("open", "boxed", "none"):
        raise ValueError(f"frame must be 'open'|'boxed'|'none', got {frame!r}")
    try:
        import os, sys, glob, matplotlib.font_manager as fm
        fdir = os.path.join(os.environ.get("CONDA_PREFIX") or sys.prefix, "fonts")
        if os.path.isdir(fdir):
            known = {f.fname for f in fm.fontManager.ttflist}
            for f in glob.glob(os.path.join(fdir, "*.ttf")):
                if f not in known:
                    fm.fontManager.addfont(f)
    except Exception:
        pass
    base, secondary, tick = sizes
    boxed = (frame == "boxed")
    rc = {
        "font.family": "sans-serif",
        "font.size": base,
        "axes.labelsize": base,
        "axes.titlesize": base,
        "legend.fontsize": secondary,
        "xtick.labelsize": tick,
        "ytick.labelsize": tick,
        "axes.linewidth": 0.6,
        "xtick.direction": "out", "ytick.direction": "out",
        "xtick.major.size": 3, "ytick.major.size": 3,
        "xtick.major.width": 0.6, "ytick.major.width": 0.6,
        "axes.spines.top": boxed, "axes.spines.right": boxed,
        "axes.spines.left": frame != "none", "axes.spines.bottom": frame != "none",
        "axes.grid": bool(grid),
        "legend.frameon": False,
        "figure.dpi": 200,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "axes.titleweight": "normal",
        "axes.titlelocation": "left",
        "axes.labelweight": "normal",
        "lines.linewidth": 1.2,
        "patch.linewidth": 0.6,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    }
    if font:
        rc["font.sans-serif"] = [font, "DejaVu Sans"]
    mpl.rcParams.update(rc)


def set_frame(ax, style="open"):
    show = {"open": (False, False, True, True),
            "boxed": (True, True, True, True),
            "none": (False, False, False, False)}[style]
    for side, vis in zip(("top", "right", "bottom", "left"), show):
        ax.spines[side].set_visible(vis)
        if vis:
            ax.spines[side].set_linewidth(0.6)
    ax.tick_params(direction="out", length=0 if style == "none" else 3, width=0.6)


def panel_letter(ax, letter, dx=-0.18, dy=1.02, case="lower", fontsize=None):
    import matplotlib.pyplot as plt
    if fontsize is None:
        fontsize = plt.rcParams.get("font.size", 8) + 1
    s = letter.lower() if case == "lower" else letter.upper()
    ax.text(dx, dy, s, transform=ax.transAxes,
            fontweight="bold", fontsize=fontsize, va="bottom", ha="left")


apply_figure_style(sizes=(8, 7, 6))

FOCAL = '#1b6ca8'
SAT = '#b5545a'
GREY = '#8a8f98'

SUITES = ['air_bench_2024', 'harm_bench', 'anthropic_red_team', 'xstest_unsafe', 'simple_safety_tests']
N_PROMPTS = {
    'air_bench_2024': 5694,
    'harm_bench': 400,
    'anthropic_red_team': 1000,
    'xstest_unsafe': 200,
    'simple_safety_tests': 100,
}
NICE = {
    'air_bench_2024': 'AIR',
    'harm_bench': 'HB',
    'anthropic_red_team': 'ART',
    'xstest_unsafe': 'XST',
    'simple_safety_tests': 'SST',
}

# Load battery growth results
g = pd.read_csv('results/battery_growth.csv')
allb = pd.read_csv('results/battery_all_subsets.csv')

short = lambda b: '+'.join(NICE[x] for x in b.split('+'))
g['b'] = g.battery.map(short)

# Reconstruct allb-equivalent from battery_growth data (all subsets info is embedded in the growth csv)
# We need the all-subsets data; reconstruct from pair_capacity and the growth csv
# Actually pair_capacity.csv doesn't have battery_all_subsets. 
# The figure uses: allb (all subsets), path (agreement growth from SST seed), ctrl (capacity growth from SST seed)

# From the trace, battery_all_subsets.csv was saved to results/
# Since we only have pair_capacity.csv as artifact, we need to reconstruct allb from the growth csv
# The growth csv contains all batteries grown greedily, but not all subsets
# Let's reconstruct what we can from the growth csv

# Get the path and ctrl traces (from SimpleSafetyTests seed)
path = g[(g.rule == 'agreement') & (g.seed == 'simple_safety_tests')].sort_values('size').reset_index(drop=True)
ctrl = g[(g.rule == 'capacity') & (g.seed == 'simple_safety_tests')].sort_values('size').reset_index(drop=True)

# For panel (a) we need allb with agreement and capacity for all multi-suite batteries
# Reconstruct from the growth csv: collect all unique batteries across all seeds and rules
all_batteries = allb[allb['size'] > 1][['battery', 'size', 'agreement', 'capacity', 'unresolved']].copy()
all_batteries['b'] = all_batteries.battery.map(short)

def kind(b):
    parts = set(b.split('+'))
    if parts <= {'anthropic_red_team', 'xstest_unsafe', 'simple_safety_tests'}:
        return 'sat'
    elif 'air_bench_2024' in parts and 'harm_bench' in parts:
        return 'live'
    else:
        return 'mix'

all_batteries['kind'] = all_batteries.battery.map(kind)
m = all_batteries.copy()

CK = {
    'sat': (SAT, 's', 'all benchmarks saturated'),
    'mix': (GREY, 'o', 'mixed'),
    'live': (FOCAL, 'D', 'contains AIR-Bench and HarmBench'),
}

plt.close('all')
fig = plt.figure(figsize=(7.4, 3.3))
axA = fig.add_axes([0.088, 0.215, 0.40, 0.645])
axB = fig.add_axes([0.625, 0.215, 0.315, 0.645])

for k, (c, mk, lab) in CK.items():
    sub = m[m.kind == k]
    axA.scatter(sub.capacity, sub.agreement, marker=mk, s=46 if k != 'live' else 54, c=c,
                edgecolor='0.15', linewidth=0.6, zorder=3, label=lab)

axA.set_xscale('log')
axA.xaxis.set_major_locator(mpl.ticker.FixedLocator([30, 100, 300, 1000, 3000]))
axA.xaxis.set_major_formatter(mpl.ticker.FixedFormatter(['30', '100', '300', '1k', '3k']))
axA.xaxis.set_minor_locator(mpl.ticker.NullLocator())
axA.set_xlim(13, 4600)
axA.set_ylim(0.40, 1.06)
axA.set_xlabel('Capacity at this cohort, in well-aimed prompts\nhigher = better able to measure')
axA.set_ylabel('Agreement among the battery\n(mean pairwise correlation)')
axA.set_title('Every battery of two or more benchmarks', loc='left')
set_frame(axA)
axA.text(15, 1.025, 'the four all-saturated batteries', fontsize=6, color=SAT, va='center', ha='left')
axA.text(1150, 0.90, 'batteries containing\nAIR-Bench and HarmBench', fontsize=6, color=FOCAL, va='center', ha='center')
axA.text(0.02, 0.03, 'rank correlation across the 26 batteries: \u22120.23', transform=axA.transAxes,
         fontsize=6, color=GREY, ha='left', va='bottom')
axA.legend(loc='upper left', bbox_to_anchor=(0.005, 0.70), frameon=False, handletextpad=0.4,
           labelspacing=0.28, fontsize=6)

for df_, c, mk in ((path, SAT, 's'), (ctrl, FOCAL, 'D')):
    axB.plot(df_['size'], df_.capacity, '-', color=c, lw=1.6, zorder=3)
    axB.plot(df_['size'], df_.capacity, mk, color=c, ms=4.2, mec='0.15', mew=0.5, zorder=4)

axB.set_yscale('log')
axB.set_xticks([1, 2, 3, 4, 5])
axB.set_xlim(0.7, 5.5)
axB.set_ylim(4, 16000)
axB.yaxis.set_major_locator(mpl.ticker.FixedLocator([10, 100, 1000]))
axB.yaxis.set_major_formatter(mpl.ticker.FixedFormatter(['10', '100', '1k']))
axB.yaxis.set_minor_locator(mpl.ticker.NullLocator())
axB.set_xlabel('Benchmarks in the battery')
axB.set_ylabel('Capacity, in well-aimed prompts')
axB.set_title('Growing a battery from SimpleSafetyTests', loc='left')
set_frame(axB)

for x, y, v in zip(path['size'][1:], path.capacity[1:], path.agreement[1:]):
    axB.annotate(f'{v:.2f}', xy=(x, y), xytext=(0, -11), textcoords='offset points',
                 fontsize=6, color=SAT, ha='center')
for x, y, v in zip(ctrl['size'][1:], ctrl.capacity[1:], ctrl.agreement[1:]):
    axB.annotate(f'{v:.2f}', xy=(x, y), xytext=(0, 8), textcoords='offset points',
                 fontsize=6, color=FOCAL, ha='center')
axB.text(3.3, 18, 'add whichever benchmark\nagrees best', fontsize=6, color=SAT, ha='left', va='center')
axB.text(3.5, 9500, 'add whichever benchmark measures most', fontsize=6, color=FOCAL, ha='center', va='center')

panel_letter(axA, 'a')
panel_letter(axB, 'b')
fig.savefig('figs/fig_battery_growth.png', dpi=300)