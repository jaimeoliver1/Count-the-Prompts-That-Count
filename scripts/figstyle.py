"""Shared figure style. One import, one look, publication conventions.

Palette provenance: categorical slots are the dataviz skill's validated default order.
Scatter-form figures use a custom 4-slot set generated in OKLCH and verified against the
all-pairs gate (scripts/make_palette.py, data/provider_palette.json).
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# --- tokens -----------------------------------------------------------------
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
MAGENTA, GREEN, VIOLET, RED = "#e87ba4", "#008300", "#4a3aa7", "#e34948"
CAT = [BLUE, ORANGE, AQUA, VIOLET, RED]                  # lines, adjacent-pairs validated
SCAT = ["#c26e12", "#399d57", "#0a8fd1", "#b464ae"]      # scatter, all-pairs validated
SEQ = ["#cde2fb","#9ec5f4","#6da7ec","#3987e5","#256abf","#184f95","#0d366b"]
SURF, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8983"
GRID, GRAY, GRAYL = "#e7e6e2", "#b9b8b2", "#dcdbd6"
W1, W2 = 3.45, 7.10                                      # single- and double-column widths (inches)

plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
    "figure.dpi": 400, "savefig.dpi": 400,
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    "axes.edgecolor": GRID, "axes.linewidth": 0.7, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "grid.linestyle": "-",
    "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 2, "ytick.major.pad": 2,
    "legend.frameon": False, "legend.handletextpad": 0.5, "legend.labelspacing": 0.3,
    "axes.titleweight": "bold", "axes.titlelocation": "left",
    "lines.linewidth": 1.6, "lines.markersize": 4,
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans",
})

def titled(ax, title, subtitle=None, pad=None):
    """Title on top, subtitle beneath it, never overlapping."""
    n = 0 if not subtitle else subtitle.count("\n") + 1
    ax.set_title(title, pad=(pad if pad is not None else 6 + 10.5*n))
    if subtitle:
        ax.text(0, 1.0 + 0.012 + 0.0, subtitle, transform=ax.transAxes, fontsize=7,
                color=MUTED, va="bottom", linespacing=1.45)

def panel(ax, letter, dx=-0.10, dy=1.06):
    ax.text(dx, dy, letter, transform=ax.transAxes, fontsize=10, fontweight="bold",
            color=INK, va="bottom", ha="left")

def note(fig, text, y=-0.01):
    fig.text(0.0, y, text, ha="left", va="top", fontsize=6.8, color=MUTED, linespacing=1.4)

def nlabel(ax, s, loc="lower right"):
    xy = {"lower right": (0.985, 0.02, "right", "bottom"),
          "lower left": (0.015, 0.02, "left", "bottom"),
          "upper right": (0.985, 0.98, "right", "top"),
          "upper left": (0.015, 0.98, "left", "top")}[loc]
    ax.text(xy[0], xy[1], s, transform=ax.transAxes, fontsize=6.8, color=MUTED,
            ha=xy[2], va=xy[3])

def figtitle(fig, title, subtitle=None, x=0.0, y=1.0):
    """Figure-level header, left-anchored to the figure edge. Use when the axes are inset
    (e.g. long y tick labels) so the header does not appear centred."""
    fig.text(x, y, title, ha="left", va="top", fontsize=9.5, fontweight="bold", color=INK)
    if subtitle:
        fig.text(x, y - 0.075, subtitle, ha="left", va="top", fontsize=7, color=MUTED, linespacing=1.45)
