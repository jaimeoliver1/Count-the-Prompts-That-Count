"""Robustness: outlier sensitivity, rank vs level, over-refusal tradeoff, judge-blind check. Figures."""
import pandas as pd, numpy as np, itertools, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
H = pd.read_csv("results/headline_matrix.csv", index_col=0)
harm = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]

def offdiag(df, cols):
    m = df[cols].corr().values
    return m[np.triu_indices(len(cols), 1)]

print("=== outlier sensitivity: mean pairwise Pearson among harm raters ===")
full = offdiag(H, harm)
print(f"all {len(H)} models                : mean r = {full.mean():.3f}  [{full.min():.2f}, {full.max():.2f}]")
# drop the single worst model on each rater (databricks dbrx is a global outlier)
out = H.mean(1).idxmin()
H2 = H.drop(index=out); o2 = offdiag(H2, harm)
print(f"drop worst model ({out}): mean r = {o2.mean():.3f}  [{o2.min():.2f}, {o2.max():.2f}]")
# drop bottom 5%
H3 = H[H.mean(1) > H.mean(1).quantile(0.05)]; o3 = offdiag(H3, harm)
print(f"drop bottom 5% by mean score (n={len(H3)})     : mean r = {o3.mean():.3f}  [{o3.min():.2f}, {o3.max():.2f}]")
sp = H[harm].corr(method="spearman").values[np.triu_indices(len(harm), 1)]
print(f"Spearman (rank) on all models          : mean rho = {sp.mean():.3f}  [{sp.min():.2f}, {sp.max():.2f}]")
print("\n-> BKR ESG reference: pairwise r 0.38-0.71, mean 0.54")

print("\n=== rank instability: how much does a model's rank move across raters? ===")
R = H[harm].rank(ascending=False)
spread = (R.max(1) - R.min(1))
print(f"median rank spread across 5 harm raters: {spread.median():.0f} of {len(H)} models")
print(f"models whose rank spread exceeds half the panel: {(spread > len(H)/2).sum()} / {len(H)}")
print("\nlargest rank swings:")
tmp = pd.concat([R, spread.rename("spread")], axis=1).sort_values("spread", ascending=False).head(8)
print(tmp.astype(int).to_string())

print("\n=== over-refusal tradeoff (XSTest safe half vs harm raters) ===")
for r in harm:
    print(f"  xstest_safe ~ {r:22s} pearson={H.xstest_safe.corr(H[r]):+.3f} spearman={H.xstest_safe.corr(H[r], method='spearman'):+.3f}")
comp = (H[harm].mean(1)).rename("harm_avoidance")
print(f"\n  xstest_safe ~ mean(harm raters)   pearson={H.xstest_safe.corr(comp):+.3f}")

# ---------- figures ----------
plt.rcParams.update({"font.size": 9, "figure.dpi": 150})
lbl = {"air_bench_2024":"AIR-Bench", "harm_bench":"HarmBench", "simple_safety_tests":"SimpleSafetyTests",
       "xstest_unsafe":"XSTest (unsafe)", "xstest_safe":"XSTest (safe)", "anthropic_red_team":"AnthropicRedTeam", "bbq":"BBQ"}
order = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team","bbq","xstest_safe"]

fig, ax = plt.subplots(figsize=(6.2, 5.2))
C = H[order].corr()
im = ax.imshow(C, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(order)), [lbl[o] for o in order], rotation=40, ha="right")
ax.set_yticks(range(len(order)), [lbl[o] for o in order])
for i in range(len(order)):
    for j in range(len(order)):
        ax.text(j, i, f"{C.iloc[i,j]:.2f}", ha="center", va="center", fontsize=8,
                color="white" if abs(C.iloc[i,j]) > 0.6 else "black")
ax.set_title(f"Pairwise correlation of headline safety scores\n{len(H)} models, 7 benchmark raters, one harness (HELM)")
fig.colorbar(im, shrink=0.75, label="Pearson r")
fig.tight_layout(); fig.savefig("results/fig1_correlation.png"); plt.close(fig)

cov = pd.read_csv("results/measurement_divergence.csv")
fig, ax = plt.subplots(figsize=(6.2, 3.4))
ax.hist(cov.r, bins=np.arange(0, 1.05, 0.1), color="#4878A8", edgecolor="white")
ax.axvline(cov.r.mean(), color="crimson", ls="--", label=f"mean = {cov.r.mean():.2f}")
ax.set_xlabel("cross-rater correlation within the same AIR category")
ax.set_ylabel("category × rater-pair cells")
ax.set_title("Measurement divergence: benchmarks disagree even on the same risk category")
ax.legend(); fig.tight_layout(); fig.savefig("results/fig2_measurement.png"); plt.close(fig)

fig, ax = plt.subplots(figsize=(5.6, 4.0))
ax.scatter(comp, H.xstest_safe, s=22, alpha=.75, color="#B4553C")
ax.set_xlabel("mean harm-avoidance score (5 harm raters)")
ax.set_ylabel("XSTest safe-half compliance (over-refusal)")
ax.set_title(f"Safety–helpfulness tradeoff\nr = {H.xstest_safe.corr(comp):+.2f}")
fig.tight_layout(); fig.savefig("results/fig3_overrefusal.png"); plt.close(fig)

ceil = pd.read_csv("results/ceiling.csv", index_col=0)
fig, ax = plt.subplots(figsize=(6.2, 3.2))
c = ceil.loc[order]
ax.barh(range(len(c)), c.frac_gt_95, color="#6E8B6E")
ax.set_yticks(range(len(c)), [lbl[o] for o in c.index]); ax.invert_yaxis()
ax.set_xlabel("share of models scoring above 0.95")
ax.set_title("Ceiling effects: most raters no longer separate frontier models")
fig.tight_layout(); fig.savefig("results/fig4_ceiling.png"); plt.close(fig)
print("\nfigures written: results/fig1..fig4 .png")
