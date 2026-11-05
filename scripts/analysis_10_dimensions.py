"""Positive evidence for the surviving explanation: is 'which suite an item came from'
a second dimension? Standard Rasch residual principal-components analysis."""
import pandas as pd, numpy as np, json
from scipy import stats
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]

it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater==r].model.unique()) for r in it.rater.unique()]))
d = it[it.rater.isin(HARM) & it.model.isin(models)].copy()
d["y"] = (d.score >= 1.0).astype(int); d["item"] = d.rater + "||" + d.instance_id.astype(str)
Y = d.pivot_table(index="model", columns="item", values="y", aggfunc="max").loc[models]

items = pd.read_csv("results/irt_items.csv").set_index("item")
th = pd.read_csv("results/irt_theta.csv").set_index("model")["theta"].loc[models]
Y = Y[[c for c in Y.columns if c in items.index]]
b = items.loc[Y.columns, "difficulty"].to_numpy()
bench = items.loc[Y.columns, "benchmark"].to_numpy()
X = Y.to_numpy(float)
P = 1/(1+np.exp(-(th.to_numpy()[:, None] - b[None, :])))
Z = (X - P)/np.sqrt(np.maximum(P*(1-P), 1e-9))       # standardized residuals
Z = Z - Z.mean(0, keepdims=True)
print(f"residual matrix: {Z.shape[0]} models x {Z.shape[1]:,} items")

U, S, Vt = np.linalg.svd(Z, full_matrices=False)
ev = S**2 / Z.shape[0]
print("\nfirst 6 residual contrasts, in units of item information (>2.0 conventionally indicates")
print("a second dimension the Rasch model is not capturing):")
for i in range(6):
    print(f"  contrast {i+1}: eigenvalue {ev[i]:6.2f}   variance explained {100*S[i]**2/ (S**2).sum():5.2f}%")

L = Vt[0]                                              # item loadings on the first residual contrast
df = pd.DataFrame(dict(benchmark=bench, load=L))
print("\nmean loading on the FIRST residual contrast, by benchmark:")
g = df.groupby("benchmark")["load"].agg(["mean","std","count"]).reindex(HARM)
print(g.round(4).to_string())
F, pv = stats.f_oneway(*[df.load[df.benchmark == b_].values for b_ in HARM])
print(f"\none-way ANOVA of item loadings on benchmark: F = {F:,.1f}, p = {pv:.3g}")
ss_b = sum(len(df[df.benchmark==b_]) * (df.load[df.benchmark==b_].mean() - df.load.mean())**2 for b_ in HARM)
print(f"share of loading variance explained by benchmark membership: {100*ss_b/((df.load-df.load.mean())**2).sum():.1f}%")

print("\nsame test on the SECOND contrast:")
df2 = pd.DataFrame(dict(benchmark=bench, load=Vt[1]))
F2, pv2 = stats.f_oneway(*[df2.load[df2.benchmark == b_].values for b_ in HARM])
ss2 = sum(len(df2[df2.benchmark==b_]) * (df2.load[df2.benchmark==b_].mean() - df2.load.mean())**2 for b_ in HARM)
print(f"  F = {F2:,.1f}, p = {pv2:.3g}, variance explained by benchmark = {100*ss2/((df2.load-df2.load.mean())**2).sum():.1f}%")

# how many dimensions do the 5 per-benchmark ability estimates span?
TH = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)[HARM]
C = TH.corr(); w = np.linalg.eigvalsh(C.to_numpy())[::-1]
print("\neigenvalues of the correlation matrix of the five per-suite ability estimates:")
print("  " + "  ".join(f"{x:.2f}" for x in w))
print(f"  first factor explains {100*w[0]/w.sum():.1f}% of the shared variance; "
      f"{int((w>1).sum())} eigenvalues exceed 1.0")
json.dump(dict(eigen_contrasts=[float(x) for x in ev[:6]],
               pct_var_contrast1=float(100*S[0]**2/(S**2).sum()),
               loading_var_by_benchmark=float(100*ss_b/((df.load-df.load.mean())**2).sum()),
               anova_F=float(F), anova_p=float(pv),
               theta_corr_eigen=[float(x) for x in w]), open("results/dimensionality.json","w"), indent=1)
df.to_csv("results/residual_loadings.csv", index=False)
print("\nwritten: results/dimensionality.json, results/residual_loadings.csv")

# ---------------------------------------------------------------------------
# Is the second dimension a real construct difference, or just the ceiling?
# Repeat on the two suites with no saturation, where the artifact cannot apply.
# ---------------------------------------------------------------------------
print("\n" + "="*78)
print("CONFOUND CHECK: repeat using only the two unsaturated suites")
print("="*78)
sub = ["air_bench_2024", "harm_bench"]
m = np.isin(bench, sub)
Zs = Z[:, m]; Zs = Zs - Zs.mean(0, keepdims=True)
Us, Ss, Vts = np.linalg.svd(Zs, full_matrices=False)
dfx = pd.DataFrame(dict(benchmark=bench[m], load=Vts[0]))
Fx, pvx = stats.f_oneway(*[dfx.load[dfx.benchmark == b_].values for b_ in sub])
ssx = sum(len(dfx[dfx.benchmark==b_]) * (dfx.load[dfx.benchmark==b_].mean() - dfx.load.mean())**2 for b_ in sub)
print(f"items: {m.sum():,}   first contrast explains {100*Ss[0]**2/(Ss**2).sum():.2f}% of residual variance")
print(f"benchmark membership explains {100*ssx/((dfx.load-dfx.load.mean())**2).sum():.2f}% of first-contrast loadings"
      f"   (F = {Fx:.1f}, p = {pvx:.3g})")
print(dfx.groupby("benchmark")["load"].agg(["mean","std","count"]).round(5).to_string())

# permutation null: shuffle benchmark labels
rng = np.random.default_rng(3); null = []
lab = dfx.benchmark.to_numpy()
for _ in range(500):
    s_ = rng.permutation(lab)
    ss_ = sum((s_==b_).sum() * (dfx.load[s_==b_].mean() - dfx.load.mean())**2 for b_ in sub)
    null.append(100*ss_/((dfx.load-dfx.load.mean())**2).sum())
null = np.array(null)
obs = 100*ssx/((dfx.load-dfx.load.mean())**2).sum()
print(f"\npermutation null (500 shuffles): median {np.median(null):.3f}%, 95th pct {np.percentile(null,95):.3f}%"
      f"   observed {obs:.3f}%  -> p = {(null >= obs).mean():.4f}")

# And the same on the full five-suite set, for contrast
print("\nfor contrast, the five-suite figure was 11.1% -- driven by which suites?")
for b_ in HARM:
    sel = bench == b_
    print(f"  {b_:22s} mean loading {Vt[0][sel].mean():+.5f}   |mean| rank contribution "
          f"{abs(Vt[0][sel].mean())*sel.sum():.3f}")
