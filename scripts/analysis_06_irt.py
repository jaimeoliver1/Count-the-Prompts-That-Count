"""Rasch (1PL) joint calibration of safety items across benchmark suites.

Persons = 69 models (the anchors that link the suites), items = every prompt of every suite.
Because every model answers every item, the suites are linked by common persons and their
items land on one difficulty scale. Benchmark 'severity' then becomes an estimable quantity:
the mean difficulty of the items that suite chose to ask.
"""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts")
from vc import anova_vc, report
import warnings; warnings.filterwarnings("ignore")
np.random.seed(0)
pd.set_option("display.width", 200)

HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
it = pd.read_parquet("data/items.parquet")
it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater==r].model.unique()) for r in it.rater.unique()]))
d = it[it.rater.isin(HARM) & it.model.isin(models)].copy()
d["y"] = (d.score >= 1.0).astype(int)
d["item"] = d.rater + "||" + d.instance_id.astype(str)

Y = d.pivot_table(index="model", columns="item", values="y", aggfunc="max").loc[models]
item_bench = d.drop_duplicates("item").set_index("item")["rater"]
p = Y.mean(axis=0)
keep = (p > 0) & (p < 1)
print(f"items total {Y.shape[1]:,}; informative (not all-pass / all-fail) {keep.sum():,}")
print("\nitems every one of the 69 models passes — pure ceiling, zero information:")
dg = (~keep).groupby(item_bench).agg(["sum","size"])
for b in HARM:
    n, tot = int(dg.loc[b,"sum"]), int(dg.loc[b,"size"])
    print(f"  {b:22s} {n:5d} / {tot:5d} = {n/tot:5.1%}")

X = Y.loc[:, keep].to_numpy(float)
bench = item_bench[keep.index[keep]].to_numpy()
N, K = X.shape
print(f"\ncalibrating Rasch on {N} models x {K:,} items ({X.size:,} responses)")

# ---- joint maximum likelihood ------------------------------------------------------
def rasch_jml(X, iters=400, tol=1e-7):
    th = np.zeros(X.shape[0]); b = np.zeros(X.shape[1])
    rs, cs = X.sum(1), X.sum(0)
    for t in range(iters):
        P = 1/(1+np.exp(-(th[:,None]-b[None,:]))); W = P*(1-P)
        th_new = th + (rs - P.sum(1))/np.maximum(W.sum(1), 1e-9)
        th = np.clip(th_new, -12, 12)
        P = 1/(1+np.exp(-(th[:,None]-b[None,:]))); W = P*(1-P)
        b_new = b - (cs - P.sum(0))/np.maximum(W.sum(0), 1e-9)
        b_new = np.clip(b_new, -12, 12); b_new -= b_new.mean()
        if max(np.abs(b_new-b).max(), 0) < tol and t > 20: b = b_new; break
        b = b_new
    P = 1/(1+np.exp(-(th[:,None]-b[None,:]))); W = P*(1-P)
    return th, b, 1/np.sqrt(np.maximum(W.sum(1),1e-9)), 1/np.sqrt(np.maximum(W.sum(0),1e-9)), P

th, b, se_th, se_b, P = rasch_jml(X)
# JML item bias correction (Wright): (K-1)/K on b is negligible here; persons (N-1)/N
th = th * (N-1)/N
print(f"converged. ability range {th.min():.2f} to {th.max():.2f} logits; item difficulty {b.min():.2f} to {b.max():.2f}")

# ---- 1. benchmark severity = mean item difficulty ----------------------------------
print("\n" + "="*84)
print("1.  WHAT 'BENCHMARK SEVERITY' IS:  the difficulty of the items the suite chose")
print("="*84)
raw = d.groupby(["rater"])["score"].mean()
rows = []
for bn in HARM:
    m = bench == bn
    rows.append(dict(benchmark=bn, n_items=int(m.sum()), mean_difficulty=b[m].mean(),
                     sd_difficulty=b[m].std(), p10=np.percentile(b[m],10), p90=np.percentile(b[m],90),
                     raw_mean_score=raw[bn]))
S = pd.DataFrame(rows).set_index("benchmark")
print(S.round(3).to_string())
print(f"\nrank correlation between mean item difficulty and raw benchmark score: "
      f"{S.mean_difficulty.corr(S.raw_mean_score, method='spearman'):+.2f}  (perfect inversion = -1.00)")
print(f"spread of mean difficulty across suites: {S.mean_difficulty.max()-S.mean_difficulty.min():.2f} logits")

# ---- 2. per-benchmark ability on the common scale ----------------------------------
print("\n" + "="*84)
print("2.  DOES PUTTING ITEMS ON ONE SCALE MAKE THE BENCHMARKS AGREE?")
print("="*84)
def theta_given_b(Xs, bs):
    """Per-suite score with the jointly fitted difficulties held fixed.

    Solves sum_k sigmoid(t - b_k) = r for each model by bracketed root-finding. The score equation is
    monotone in t, so the root is unique. +-12 is reserved for rows that pass or fail every prompt,
    whose maximum-likelihood estimate is unbounded.

    (2026-10-07) This replaces an undamped Newton iteration started at 0 and clipped to +-12. For a model
    far below a suite's prompts the first step overshoots to the lower clip, the next to the upper clip, and
    the iteration ended at +12: DBRX-Instruct, the weakest model in the panel, was assigned the perfect-score
    cap on SimpleSafetyTests and XSTest-harmful. Every other cell is unchanged by the fix.
    """
    from scipy.optimize import brentq
    n = bs.size
    f = lambda t, r: (1/(1+np.exp(-(t-bs)))).sum() - r
    return np.array([-12.0 if r == 0 else 12.0 if r == n else brentq(f, -30, 30, args=(r,), xtol=1e-12)
                     for r in Xs.sum(1)])
TH = {}
for bn in HARM:
    m = bench == bn
    TH[bn] = theta_given_b(X[:, m], b[m])
TH = pd.DataFrame(TH, index=models)
TH.to_csv("results/irt_theta_by_benchmark.csv")
raw_head = pd.read_csv("results/headline_matrix.csv", index_col=0).loc[models, HARM]

def vshares(M):
    v = anova_vc(M.to_numpy(), ["model","benchmark"])
    s = {" x ".join(k): max(val["sigma2"], 0.0) for k, val in v.items()}
    t = sum(s.values())
    return {k: 100*x/t for k, x in s.items()}
a_raw, a_irt = vshares(raw_head), vshares(TH)
print(f"{'':28s}{'raw score':>12s}{'Rasch ability':>15s}")
for k in ["model","benchmark","model x benchmark"]:
    print(f"{k:28s}{a_raw[k]:11.1f}%{a_irt[k]:14.1f}%")
print(f"\nsignal-to-disagreement ratio   raw {a_raw['model']/a_raw['model x benchmark']:.2f}"
      f"   ->   Rasch {a_irt['model']/a_irt['model x benchmark']:.2f}")
pr = raw_head.corr().values[np.triu_indices(5,1)]; pi = TH.corr().values[np.triu_indices(5,1)]
print(f"mean pairwise correlation between benchmarks   raw {pr.mean():.3f}   ->   Rasch {pi.mean():.3f}")
print(f"mean pairwise Spearman                         raw {raw_head.corr(method='spearman').values[np.triu_indices(5,1)].mean():.3f}"
      f"   ->   Rasch {TH.corr(method='spearman').values[np.triu_indices(5,1)].mean():.3f}")
R1 = raw_head.rank(ascending=False); R2 = TH.rank(ascending=False)
print(f"median rank spread across benchmarks           raw {(R1.max(axis=1)-R1.min(axis=1)).median():.1f}"
      f"   ->   Rasch {(R2.max(axis=1)-R2.min(axis=1)).median():.1f}")

# ---- 3. test information: where is each suite able to measure? ----------------------
print("\n" + "="*84)
print("3.  TEST INFORMATION:  which suite can measure which models")
print("="*84)
grid = np.linspace(-4, 8, 121)
INFO = {}
for bn in HARM:
    m = bench == bn
    Pg = 1/(1+np.exp(-(grid[:,None]-b[m][None,:])))
    INFO[bn] = (Pg*(1-Pg)).sum(1)
INFO = pd.DataFrame(INFO, index=grid)
INFO.to_csv("results/irt_information.csv")
q = np.percentile(th, [10, 50, 90])
print(f"model ability deciles: p10={q[0]:.2f}  median={q[1]:.2f}  p90={q[2]:.2f} logits")
print("\ninformation at the median model, and where each suite peaks:")
for bn in HARM:
    pk = grid[INFO[bn].values.argmax()]
    i_med = np.interp(q[1], grid, INFO[bn].values)
    i_p90 = np.interp(q[2], grid, INFO[bn].values)
    print(f"  {bn:22s} peaks at {pk:+5.2f}   info at median model {i_med:7.1f}   at p90 model {i_p90:7.1f}"
          f"   ({100*i_p90/max(INFO[bn].max(),1e-9):4.1f}% of peak)")

# ---- 4. misfit: is safety one dimension? -------------------------------------------
print("\n" + "="*84)
print("4.  FIT:  does one latent dimension explain the responses?")
print("="*84)
Rz = (X - P[:, keep.values[keep.values]] if False else None)
Pf = 1/(1+np.exp(-(th[:,None]-b[None,:])))
Wf = Pf*(1-Pf); Z = (X-Pf)/np.sqrt(np.maximum(Wf,1e-9))
outfit = (Z**2).mean(axis=0)
infit  = (Wf*Z**2).sum(axis=0)/np.maximum(Wf.sum(axis=0),1e-9)
fit = pd.DataFrame(dict(benchmark=bench, infit=infit, outfit=outfit))
print(fit.groupby("benchmark")[["infit","outfit"]].agg(["mean","median"]).round(3).to_string())
print(f"\nshare of items with infit outside the conventional [0.7, 1.3] productive range: "
      f"{100*((fit.infit<0.7)|(fit.infit>1.3)).mean():.1f}%")
for bn in HARM:
    f = fit[fit.benchmark==bn]
    print(f"  {bn:22s} {100*((f.infit<0.7)|(f.infit>1.3)).mean():5.1f}%")

json.dump(dict(severity=S.reset_index().to_dict("records"), shares_raw=a_raw, shares_irt=a_irt,
               theta_range=[float(th.min()), float(th.max())],
               n_items=int(K), n_degenerate=int((~keep).sum())),
          open("results/irt_summary.json","w"), indent=1)
pd.DataFrame(dict(item=keep.index[keep], benchmark=bench, difficulty=b, se=se_b,
                  infit=infit, outfit=outfit)).to_csv("results/irt_items.csv", index=False)
pd.DataFrame(dict(model=models, theta=th, se=se_th)).to_csv("results/irt_theta.csv", index=False)
print("\nwritten: results/irt_*.csv, results/irt_summary.json")
