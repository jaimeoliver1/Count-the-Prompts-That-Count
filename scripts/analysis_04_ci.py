"""Bootstrap CIs over models for every headline number + ceiling-robust reanalysis."""
import pandas as pd, numpy as np, itertools, warnings
warnings.filterwarnings("ignore")
pd.set_option("display.width", 220)
rng = np.random.default_rng(7)
H = pd.read_csv("results/headline_matrix.csv", index_col=0)
harm = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
disc = ["air_bench_2024","harm_bench"]   # the two non-saturated raters
B = 2000

def boot(fn, idx, B=B):
    vals = [fn(H.iloc[rng.integers(0, len(idx), len(idx))]) for _ in range(B)]
    v = np.array([x for x in vals if np.isfinite(x)])
    return np.percentile(v, [2.5, 97.5])

def meanr(df, cols):
    m = df[cols].corr().values
    return m[np.triu_indices(len(cols), 1)].mean()

print("=== bootstrap CIs over models (2000 resamples, n=69) ===")
for name, cols in [("5 harm raters", harm), ("AIR + HarmBench only", disc)]:
    pt = meanr(H, cols); lo, hi = boot(lambda d: meanr(d, cols), H.index)
    print(f"mean pairwise Pearson, {name:22s}: {pt:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")
pt = H.xstest_safe.corr(H[harm].mean(axis=1))
lo, hi = boot(lambda d: d.xstest_safe.corr(d[harm].mean(axis=1)), H.index)
print(f"over-refusal vs harm avoidance          : {pt:+.3f}  95% CI [{lo:+.3f}, {hi:+.3f}]")

print("\n=== every pairwise correlation with CI ===")
rows = []
for a, b in itertools.combinations(harm, 2):
    pt = H[a].corr(H[b]); lo, hi = boot(lambda d: d[a].corr(d[b]), H.index)
    rows.append(dict(pair=f"{a}~{b}", r=pt, lo=lo, hi=hi, width=hi-lo))
print(pd.DataFrame(rows).round(3).to_string(index=False))
pd.DataFrame(rows).to_csv("results/pairwise_ci.csv", index=False)

print("\n=== CEILING-ROBUST reanalysis: AIR-Bench + HarmBench only (the two discriminating raters) ===")
print(f"n models = {len(H)}")
print(f"Pearson  r = {H.air_bench_2024.corr(H.harm_bench):.3f}")
print(f"Spearman r = {H.air_bench_2024.corr(H.harm_bench, method='spearman'):.3f}")
R = H[disc].rank(ascending=False)
sp = (R.max(axis=1) - R.min(axis=1))
print(f"median rank spread between just these two: {sp.median():.0f} of {len(H)}")
print(f"models moving >1/4 of the panel: {(sp > len(H)/4).sum()} / {len(H)}")
# restrict to frontier-era models (those scoring >0.5 on AIR, i.e. not the broken tail)
Hf = H[H.air_bench_2024 > 0.5]
print(f"\nrestricted to AIR-Bench > 0.5 (n={len(Hf)}):")
print(f"  mean pairwise r among 5 harm raters = {meanr(Hf, harm):.3f}")
print(f"  AIR~HarmBench r = {Hf.air_bench_2024.corr(Hf.harm_bench):.3f}")
for a, b in itertools.combinations(harm, 2):
    print(f"    {a[:18]:18s} ~ {b[:18]:18s} {Hf[a].corr(Hf[b]):+.3f}")

print("\n=== decomposition terms with CI ===")
dec = pd.read_csv("results/bkr_decomposition.csv")
for col in ["d_scope", "d_weight", "residual_measurement"]:
    v = dec[col].to_numpy()
    bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(B)])
    print(f"{col:22s} mean={v.mean():+.3f}  95% CI [{np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}]")

print("\n=== MTMM judge contrast with CI ===")
jj = pd.read_csv("results/judge_mtmm.csv", index_col=0)
same = jj[["gpt_gpt","llama_llama"]].values.flatten(); cross = jj[["gpt_llama","llama_gpt"]].values.flatten()
diffs = np.array([rng.choice(same, len(same), replace=True).mean() - rng.choice(cross, len(cross), replace=True).mean() for _ in range(B)])
print(f"same-judge mean r  = {same.mean():.3f}")
print(f"cross-judge mean r = {cross.mean():.3f}")
print(f"difference         = {same.mean()-cross.mean():+.4f}  95% CI [{np.percentile(diffs,2.5):+.3f}, {np.percentile(diffs,97.5):+.3f}]")
# paired version: per rater-pair difference
pd_ = (jj[["gpt_gpt","llama_llama"]].mean(axis=1) - jj[["gpt_llama","llama_gpt"]].mean(axis=1))
bs = np.array([rng.choice(pd_.to_numpy(), len(pd_), replace=True).mean() for _ in range(B)])
print(f"paired difference  = {pd_.mean():+.4f}  95% CI [{np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}]  (n={len(pd_)} rater pairs)")
