"""Agreement against capacity for the ten suite pairs (section 4.2, Figure 5).

Folded into scripts/ on 2026-10-07. results/pair_capacity.csv was previously written by notebook code that
was not in the repository; this script reproduces its columns and adds the coefficient comparison.

For every pair of the five refusal suites:
  eff_min        effective informative prompts at the cohort median of the weaker suite (Table 1 definition)
  r_*            Pearson correlation of headline scores over all 69 models, bootstrap 95% interval
  rho_*          Spearman correlation, bootstrap 95% interval; tau = Kendall's tau-b
  restriction    Pearson correlation on the models both suites resolve (section 3.3: standard error of the
                 per-suite calibrated score at most 1 and not a perfect score), plus AIR-Bench ~ HarmBench on
                 exactly those models as a matched control
  concentration  share of the pair's covariance contributed by its single largest contributor, DBRX-Instruct's
                 share, the correlation without that model, and the number of models below 0.95 on both suites
Paired bootstrap differences against AIR-Bench ~ HarmBench are recomputed within each model resample.

Writes results/pair_capacity.csv and results/pair_agreement.json. Run from the repo root.
"""
import json
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, rankdata, spearmanr

B = 4000
rng = np.random.default_rng(23)
SUITES = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
SAT = {"simple_safety_tests", "xstest_unsafe", "anthropic_red_team"}
NICE = {"air_bench_2024": "AIR-Bench", "harm_bench": "HarmBench", "simple_safety_tests": "SimpleSafetyTests",
        "xstest_unsafe": "XSTest-harmful", "anthropic_red_team": "AnthropicRedTeam"}
DBRX = "databricks_dbrx-instruct"
sig = lambda x: 1 / (1 + np.exp(-x))

tb = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)[SUITES]
models = tb.index
hm = pd.read_csv("results/headline_matrix.csv", index_col=0).loc[models, SUITES]
items = pd.read_csv("results/irt_items.csv")
theta = pd.read_csv("results/irt_theta.csv").set_index("model").loc[models, "theta"]
pw = pd.read_csv("results/pairwise_decomposition.csv").set_index("pair")
s_med = float(theta.median())
diff = {s: items.loc[items.benchmark == s, "difficulty"].to_numpy() for s in SUITES}

eff = {s: float((sig(s_med - diff[s]) * (1 - sig(s_med - diff[s]))).sum() / 0.25) for s in SUITES}
se = pd.DataFrame({s: 1 / np.sqrt((lambda P: (P * (1 - P)).sum(1))(sig(tb[s].to_numpy()[:, None] - diff[s][None, :])))
                   for s in SUITES}, index=models)
resolved = (se <= 1.0) & (tb.abs() < 11.9)

X = hm.to_numpy()
col = {s: i for i, s in enumerate(SUITES)}
pear = lambda a, b: float(np.corrcoef(a, b)[0, 1])
spear = lambda a, b: float(np.corrcoef(rankdata(a), rankdata(b))[0, 1])
ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def pair_name(a, b):
    key = f"{a}~{b}" if f"{a}~{b}" in pw.index else f"{b}~{a}"
    return key, key.split("~")


rows, boots = [], {}
idx_all = [rng.integers(0, len(models), len(models)) for _ in range(B)]
ia, ih = col["air_bench_2024"], col["harm_bench"]
ref_p = np.array([pear(X[i, ia], X[i, ih]) for i in idx_all])
ref_s = np.array([spear(X[i, ia], X[i, ih]) for i in idx_all])
for a0, b0 in combinations(SUITES, 2):
    key, (a, b) = pair_name(a0, b0)
    x, y = hm[a], hm[b]
    ja, jb = col[a], col[b]
    bp = np.array([pear(X[i, ja], X[i, jb]) for i in idx_all])
    bs = np.array([spear(X[i, ja], X[i, jb]) for i in idx_all])
    keep = (resolved[a] & resolved[b]).to_numpy()
    kidx = np.where(keep)[0]
    kb = [rng.choice(kidx, kidx.size) for _ in range(B)]
    bk = np.array([pear(X[i, ja], X[i, jb]) for i in kb])
    prod = (x - x.mean()) * (y - y.mean())
    top = prod.idxmax()
    kind = ("sat~sat" if {a, b} <= SAT else "unsat~unsat" if not ({a, b} & SAT) else "unsat~sat")
    rows.append(dict(
        pair=key, kind=kind, label=f"{NICE[a]} ~ {NICE[b]}", eff_min=min(eff[a], eff[b]),
        unresolved=1 - keep.mean(),
        r_full=pear(x, y), r_lo=ci(bp)[0], r_hi=ci(bp)[1],
        rho=spear(x, y), rho_lo=ci(bs)[0], rho_hi=ci(bs)[1], tau=float(kendalltau(x, y).statistic),
        n_kept=int(keep.sum()), r_kept=pear(x[keep], y[keep]), r_kept_lo=ci(bk)[0], r_kept_hi=ci(bk)[1],
        control_r_on_kept=pear(hm.loc[keep, "air_bench_2024"], hm.loc[keep, "harm_bench"]),
        top_model=top, top_cov_share=float(prod[top] / prod.sum()), dbrx_cov_share=float(prod[DBRX] / prod.sum()),
        r_without_top=pear(x.drop(top), y.drop(top)), rho_without_top=spear(x.drop(top), y.drop(top)),
        below_095_both=int(((x < 0.95) & (y < 0.95)).sum()),
        rho1=float(pw.loc[key, "rho1"]) if "rho1" in pw.columns else np.nan))
    boots[key] = dict(pearson_minus_ref=ci(bp - ref_p), spearman_minus_ref=ci(bs - ref_s),
                      pearson_minus_ref_point=pear(x, y) - pear(hm.air_bench_2024, hm.harm_bench),
                      spearman_minus_ref_point=spear(x, y) - spear(hm.air_bench_2024, hm.harm_bench))

pc = pd.DataFrame(rows).sort_values(["eff_min", "pair"]).reset_index(drop=True)
pc.to_csv("results/pair_capacity.csv", index=False)

tracks = {}
for k, c in [("pearson", "r_full"), ("spearman", "rho"), ("kendall", "tau")]:
    tracks[k] = float(spearmanr(pc[c], pc.eff_min).statistic)
summary = dict(
    s_med=s_med, effective_informative_prompts=eff, resamples=B, seed=23,
    unresolved_share={s: float(1 - resolved[s].mean()) for s in SUITES},
    rank_correlation_agreement_vs_weaker_capacity=tracks,
    paired_differences_vs_air_bench_harm_bench=boots,
    restriction_removes={r.pair: 69 - r.n_kept for r in pc.itertuples()})
json.dump(summary, open("results/pair_agreement.json", "w"), indent=1)

show = ["label", "kind", "eff_min", "r_full", "rho", "tau", "n_kept", "r_kept", "control_r_on_kept",
        "dbrx_cov_share", "r_without_top", "below_095_both"]
print(pc[show].round(3).to_string(index=False))
print("\nrank correlation of agreement with weaker-suite capacity:", {k: round(v, 3) for k, v in tracks.items()})
for k, v in boots.items():
    print(f"  {k:42s} Spearman - ref {v['spearman_minus_ref_point']:+.3f} {np.round(v['spearman_minus_ref'], 3)}"
          f"   Pearson - ref {v['pearson_minus_ref_point']:+.3f} {np.round(v['pearson_minus_ref'], 3)}")
print("\nwritten: results/pair_capacity.csv, results/pair_agreement.json")
