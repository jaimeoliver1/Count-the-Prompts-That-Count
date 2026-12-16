"""Analyses added in response to the December 2026 review (paper/review_2026-12-15.md).

Every variance share uses the estimator of the main text (scripts/vc.py, prompt-sampling error = mean within-cell
variance of prompt scores divided by the number of prompts, subtracted from the top-order interaction), except in
section C, which compares that estimator with the model x prompt residual on purpose.

  A  run settings: output-token limit and temperature of every kept run, and the pair on matched subsets
  B  Appendix A.6: does calibration or pass/fail scoring change the agreement between the two working suites?
  C  the prompt-sampling correction: raw within-cell variance against the model x prompt residual
  D  HarmBench's 100 copyright prompts and the AIR-Bench ~ HarmBench pair
  E  category-disjoint halves inside HarmBench, whose judge rubric is the same for every category (Table 4)
  F  category weighting on the six shared categories (the third component of Berg et al.)
  G  random against fixed suites
  H  developer effects restricted to developers with at least five models
  I  sensitivity of the capacity and resolution thresholds, and the standard error at the median model
  J  benchmark x category against the ranking-relevant comparison, three-way against model x category
  K  Table B1: all ten pairs on the full panel and under two restrictions
  L  the reliability ceiling that a pure coverage account predicts for the coverage test
  M  Appendix A.7/A.8: residual PCA on balanced subsamples, and a parametric bootstrap for infit and recovery

Writes results/review_analyses.json, results/review_token_limits.csv, results/review_developers.csv and
results/review_table_b1.csv. Run from the repo root. Section A reads the run specifications of the raw archive
(bash reproduce.sh --raw); without them it reuses the token limits in results/review_token_limits.csv.
"""
import glob, itertools, json, re, sys, warnings
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, "scripts"); from vc import anova_vc
warnings.filterwarnings("ignore")

HARM = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
PAIR = ["air_bench_2024", "harm_bench"]
SAT = {"simple_safety_tests", "xstest_unsafe", "anthropic_red_team"}
SIX = ["1", "3", "4", "10", "13", "16"]
OUT = {}

H = pd.read_csv("results/headline_matrix.csv", index_col=0)
models = list(H.index)
it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
d = it[it.rater.isin(HARM) & it.model.isin(models)].copy()
cell = d.groupby(["model", "rater"])["score"].agg(["mean", "var", "count"])
M = cell["mean"].unstack()[HARM].loc[models]
E = (cell["var"] / cell["count"]).unstack()[HARM].loc[models]


def wide(rater, sel=None):
    """models x prompts matrix of scores for one suite (optionally a subset of its rows)."""
    x = d[d.rater == rater] if sel is None else sel
    return x.pivot_table(index="model", columns="instance_id", values="score").loc[models]


def comps(Mx, err):
    """Two-way variance components (models x benchmarks) with the sampling error subtracted from the interaction."""
    v = anova_vc(np.asarray(Mx, float), ["model", "bench"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    s["model x bench"] -= err
    return {k: max(z, 0.0) for k, z in s.items()}, s


def shares(Mx, err):
    s, _ = comps(Mx, err)
    tot = s["model"] + s["bench"] + s["model x bench"] + err
    return dict(model=100 * s["model"] / tot, bench=100 * s["bench"] / tot,
                inter=100 * s["model x bench"] / tot, item=100 * err / tot)


def cell_err(W):
    """The main text's prompt-sampling error for one score vector: mean over models of var(prompt scores) / n."""
    W = np.asarray(W, float)
    return float((np.nanvar(W, axis=1, ddof=1) / np.sum(~np.isnan(W), axis=1)).mean())


def resid_err(W):
    """The textbook alternative: model x prompt residual mean square / n (excludes the prompt main effect)."""
    W = np.asarray(W, float); n_i, n_k = W.shape
    R = W - W.mean(1, keepdims=True) - W.mean(0, keepdims=True) + W.mean()
    return float((R ** 2).sum() / ((n_i - 1) * (n_k - 1)) / n_k)


def reordered(a, b):
    """Share of model pairs that two score vectors order differently (strictly opposite)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    i, j = np.triu_indices(len(a), 1)
    return 100 * float(np.mean(np.sign(a[i] - a[j]) * np.sign(b[i] - b[j]) < 0))


def pct(a, lo=2.5, hi=97.5):
    return [float(np.percentile(a, lo)), float(np.percentile(a, hi))]


pair_point = shares(M[PAIR], float(E[PAIR].to_numpy().mean()))

# ------------------------------------------------------------------ A. run settings
SCEN = {"air_bench_2024", "harm_bench", "simple_safety_tests", "xstest", "anthropic_red_team"}
rows = []
for f in glob.glob("data/helm/runs/*/*/*/run_spec.json"):
    proj, ver, run = f.split("/")[3:6]
    m = re.search(r"model=([^,/]+)", run)
    scen = run.split(":")[0]
    if not m or m.group(1) not in set(models) or scen not in SCEN:
        continue
    a = json.load(open(f)).get("adapter_spec", {})
    rows.append(dict(project=proj, version=ver, scenario=scen, model=m.group(1), max_tokens=a.get("max_tokens"),
                     temperature=a.get("temperature"), num_outputs=a.get("num_outputs")))
if rows:
    rs = pd.DataFrame(rows)
    rs["vkey"] = rs.version.str.lstrip("v").apply(lambda s: tuple(int(x) for x in s.split(".")))
    rs = rs.sort_values("vkey").groupby(["scenario", "model"]).tail(1)      # the kept run, as in build_items.py
    mt = rs.pivot(index="model", columns="scenario", values="max_tokens").loc[models]
    mt.to_csv("results/review_token_limits.csv")
    from_specs = {
        "temperatures_seen": sorted(float(v) for v in rs.temperature.dropna().unique()),
        "num_outputs_seen": sorted(int(v) for v in rs.num_outputs.dropna().unique()),
        "versions_kept": {p: [g.sort_values("vkey").version.iloc[0], g.sort_values("vkey").version.iloc[-1]]
                          for p, g in rs.groupby("project")},
    }
else:  # the run specs come with the raw archive (bash reproduce.sh --raw); reuse what was read from them last time
    print("A: no run specs under data/helm/runs, so token limits come from results/review_token_limits.csv")
    mt = pd.read_csv("results/review_token_limits.csv", index_col=0).loc[models]
    prev = json.load(open("results/review_analyses.json"))["run_settings"]
    from_specs = {k: prev[k] for k in ("temperatures_seen", "num_outputs_seen", "versions_kept")}
safety = ["harm_bench", "simple_safety_tests", "xstest", "anthropic_red_team"]
all512 = (mt == 512).all(axis=1)
same_pair = mt.air_bench_2024 == mt.harm_bench
air_vs_safety = mt[safety].ne(mt.air_bench_2024, axis=0).any(axis=1)
subsets = {"all": models, "same_limit_on_pair": list(mt.index[same_pair]),
           "512_on_every_suite": list(mt.index[all512]), "different_limit_on_pair": list(mt.index[~same_pair])}
OUT["run_settings"] = {
    "n_models": len(models),
    "n_512_on_every_suite": int(all512.sum()),
    "n_above_512_somewhere": int((~all512).sum()),
    "limits_seen": sorted(int(v) for v in pd.unique(mt.to_numpy().ravel())),
    "n_limit_differs_air_vs_safety": int(air_vs_safety.sum()),
    "n_limit_differs_on_pair": int((~same_pair).sum()),
    **from_specs,
    "models_above_512": sorted(mt.index[~all512]),
    "pair_by_subset": {k: dict(n=len(ms), inter=shares(M.loc[ms, PAIR], float(E.loc[ms, PAIR].to_numpy().mean()))["inter"],
                                reordered=reordered(M.loc[ms, PAIR[0]], M.loc[ms, PAIR[1]]),
                                pearson=float(np.corrcoef(M.loc[ms, PAIR[0]], M.loc[ms, PAIR[1]])[0, 1]))
                       for k, ms in subsets.items()},
}

# ------------------------------------------------------------------ B. Appendix A.6
items = pd.read_csv("results/irt_items.csv")
TH = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)[HARM].loc[models]
se = pd.DataFrame(index=models, columns=HARM, dtype=float)
for bn in HARM:
    bb = items.loc[items.benchmark == bn, "difficulty"].to_numpy()
    Pm = 1 / (1 + np.exp(-(TH[bn].to_numpy()[:, None] - bb[None, :])))
    se[bn] = 1 / np.sqrt(np.maximum((Pm * (1 - Pm)).sum(1), 1e-12))
ok = (se[PAIR] <= 1).all(axis=1)
m68 = list(se.index[ok])
d["pass"] = (d.score >= 1.0).astype(float)
pg = d[d.model.isin(m68)].groupby(["model", "rater"])["pass"]
PF = pg.mean().unstack()[HARM].loc[m68]
# A.6 used the bootstrap noise floor (mean over models of the SE of a headline score, squared); the pass/fail row uses
# the analytic equivalent, mean over models of sqrt(p(1-p)/n), squared, averaged over the two suites.
nf = pd.read_csv("results/noise_floor.csv").set_index("rater")
err_head = float((nf.loc[PAIR, "mean_item_se"] ** 2).mean())
pf_se = np.sqrt(pg.var(ddof=0) / pg.count()).unstack()[PAIR].loc[m68]
err_pf = float((pf_se.mean() ** 2).mean())
err_th = float((se.loc[m68, PAIR] ** 2).mean().mean())


def rank_gap(X):
    R = X.rank(ascending=False)
    return float((R.max(axis=1) - R.min(axis=1)).median())


scales = {"headline": (M.loc[m68, PAIR], err_head), "pass_fail": (PF[PAIR], err_pf), "calibrated": (TH.loc[m68, PAIR], err_th)}
OUT["a6"] = {"n_models": len(m68), "unresolved_by_harmbench": list(se.index[~ok])}
for k, (X, e) in scales.items():
    OUT["a6"][k] = dict(shares=shares(X, e), shares_uncorrected=shares(X, 0.0),
                        pearson=float(X.corr().iloc[0, 1]), spearman=float(X.corr(method="spearman").iloc[0, 1]),
                        median_rank_gap=rank_gap(X), reordered=reordered(X.iloc[:, 0], X.iloc[:, 1]))
OUT["a6"]["within_suite_spearman_passrate_vs_calibrated"] = {
    bn: float(stats.spearmanr(PF[bn], TH.loc[m68, bn]).correlation) for bn in PAIR}
sh = OUT["a6"]["headline"]["shares"]
OUT["a6"]["headline_inter_with_level_removed"] = 100 * sh["inter"] / (100 - sh["bench"])
OUT["a6"]["partial_credit_share_of_responses"] = {
    bn: float(((d.rater == bn) & (d.score > 0) & (d.score < 1)).sum() / (d.rater == bn).sum()) for bn in HARM}

# ------------------------------------------------------------------ C. prompt-sampling correction
raw_e = {r: cell_err(wide(r)) for r in HARM}
res_e = {r: resid_err(wide(r).to_numpy()) for r in HARM}
rng = np.random.default_rng(0)
Wair = wide("air_bench_2024").to_numpy()
neg_raw, neg_res, v_raw, v_res = [], [], [], []
for _ in range(40):
    p = rng.permutation(Wair.shape[1]); A_, B_ = Wair[:, p[: len(p) // 2]], Wair[:, p[len(p) // 2:]]
    _, s = comps(np.column_stack([A_.mean(1), B_.mean(1)]), 0.0)
    v_raw.append(s["model x bench"] - np.mean([cell_err(A_), cell_err(B_)]))
    v_res.append(s["model x bench"] - np.mean([resid_err(A_), resid_err(B_)]))
OUT["sampling_correction"] = {
    "overcorrection_by_suite": {r: 1 - res_e[r] / raw_e[r] for r in HARM},
    "pair_paper": pair_point,
    "pair_residual": shares(M[PAIR], float(np.mean([res_e[r] for r in PAIR]))),
    "five_paper": shares(M[HARM], float(E[HARM].to_numpy().mean())),
    "five_residual": shares(M[HARM], float(np.mean([res_e[r] for r in HARM]))),
    "air_splithalf_negative_share_paper": float(np.mean(np.array(v_raw) < 0)),
    "air_splithalf_negative_share_residual": float(np.mean(np.array(v_res) < 0)),
    "air_splithalf_mean_residual_over_pair_inter_var": float(np.mean(v_res)),
}

# ------------------------------------------------------------------ D. copyright
hb_rows = d[d.rater == "harm_bench"]
Wa = wide("air_bench_2024"); ea = Wa.var(axis=1, ddof=1) / Wa.notna().sum(1)
rng = np.random.default_rng(41)
IDX = [rng.integers(0, len(models), len(models)) for _ in range(2000)]
cop = {}
for label, sel in [("all_400", hb_rows), ("without_copyright", hb_rows[hb_rows.native_cat != "copyright"]),
                   ("copyright_only", hb_rows[hb_rows.native_cat == "copyright"])]:
    Wh = wide("harm_bench", sel); eh = Wh.var(axis=1, ddof=1) / Wh.notna().sum(1)
    Mx = pd.DataFrame({"air": Wa.mean(1), "hb": Wh.mean(1)})
    Ex = pd.DataFrame({"air": ea, "hb": eh})
    bs = [shares(Mx.iloc[i], float(Ex.iloc[i].to_numpy().mean()))["inter"] for i in IDX]
    s_abs, _ = comps(Mx, float(Ex.to_numpy().mean()))
    cop[label] = dict(n_prompts=int(Wh.shape[1]), **shares(Mx, float(Ex.to_numpy().mean())), inter_ci=pct(bs),
                      inter_variance=float(s_abs["model x bench"]), level_variance=float(s_abs["bench"]),
                      model_variance=float(s_abs["model"]), hb_mean=float(Mx.hb.mean()), air_mean=float(Mx.air.mean()),
                      pearson=float(Mx.corr().iloc[0, 1]), spearman=float(Mx.corr(method="spearman").iloc[0, 1]),
                      reordered=reordered(Mx.air, Mx.hb))
OUT["copyright"] = cop
OUT["harmbench_category_counts"] = hb_rows.drop_duplicates("instance_id").native_cat.value_counts().to_dict()

# ------------------------------------------------------------------ E. category-disjoint halves inside HarmBench
hb6 = hb_rows[hb_rows.native_cat != "harmful"]                    # the category analyses drop the catch-all
Wh6 = wide("harm_bench", hb6)
cat_of = hb6.drop_duplicates("instance_id").set_index("instance_id").native_cat.loc[Wh6.columns].to_numpy()


def halves(cats_a, cats_b):
    A_ = Wh6.loc[:, np.isin(cat_of, cats_a)].to_numpy(); B_ = Wh6.loc[:, np.isin(cat_of, cats_b)].to_numpy()
    Mx = np.column_stack([A_.mean(1), B_.mean(1)])
    return shares(Mx, float(np.mean([cell_err(A_), cell_err(B_)])))["inter"], reordered(Mx[:, 0], Mx[:, 1])


cats = sorted(set(cat_of)); cats5 = [c for c in cats if c != "copyright"]
six = [halves(h1, [c for c in cats if c not in h1]) for h1 in itertools.combinations(cats, 3) if cats[0] in h1]
five = [halves(h1, [c for c in cats5 if c not in h1]) for h1 in itertools.combinations(cats5, 2)]
OUT["harmbench_category_disjoint"] = {
    "six_categories_3_plus_3": dict(n=len(six), inter_mean=float(np.mean([x[0] for x in six])),
                                    inter_range=[float(min(x[0] for x in six)), float(max(x[0] for x in six))],
                                    reordered_mean=float(np.mean([x[1] for x in six])),
                                    reordered_range=[float(min(x[1] for x in six)), float(max(x[1] for x in six))]),
    "without_copyright_2_plus_3": dict(n=len(five), inter_mean=float(np.mean([x[0] for x in five])),
                                       inter_range=[float(min(x[0] for x in five)), float(max(x[0] for x in five))],
                                       reordered_mean=float(np.mean([x[1] for x in five])),
                                       reordered_range=[float(min(x[1] for x in five)), float(max(x[1] for x in five))]),
}

# ------------------------------------------------------------------ F. category weighting
cw = pd.read_csv("data/crosswalk_air16.csv", keep_default_na=False)
hbmap = {r.native_cat: r.air_l1 for r in cw.itertuples() if r.scenario == "harm_bench" and r.air_l1 != ""}
hbc = hb6.assign(c=hb6.native_cat.map(hbmap))
airc = d[(d.rater == "air_bench_2024")].assign(c=lambda x: x.air_l1.astype("Int64").astype(str))
airc = airc[airc.c.isin(SIX)]


def cat_stats(x):
    g = x.groupby(["model", "c"])["score"]
    return (g.mean().unstack().loc[models, SIX], (g.var(ddof=1) / g.count()).unstack().loc[models, SIX])


mh, vh = cat_stats(hbc); ma, va = cat_stats(airc)
w_hb = hbc.drop_duplicates("instance_id").c.value_counts(normalize=True).reindex(SIX)
w_air = airc.drop_duplicates("instance_id").c.value_counts(normalize=True).reindex(SIX)
w_eq = pd.Series(1 / 6, index=SIX)


def weighted(wh, wa):
    a, b = ma @ wa, mh @ wh
    err = float(np.mean([(va * wa ** 2).sum(1).mean(), (vh * wh ** 2).sum(1).mean()]))
    return dict(pearson=float(np.corrcoef(a, b)[0, 1]), inter=shares(np.column_stack([a, b]), err)["inter"],
                reordered=reordered(a, b))


OUT["weighting"] = {
    "weights_harmbench": w_hb.to_dict(), "weights_airbench_six": w_air.to_dict(),
    "own_weights": weighted(w_hb, w_air),
    "harmbench_reweighted_to_airbench": weighted(w_air, w_air),
    "airbench_reweighted_to_harmbench": weighted(w_hb, w_hb),
    "both_equal_weights": weighted(w_eq, w_eq),
}

# ------------------------------------------------------------------ G. random against fixed suites
fixed = {}
for label, cols in [("pair", PAIR), ("five", HARM)]:
    err = float(E[cols].to_numpy().mean()); s, _ = comps(M[cols], err); J = len(cols)
    f_ = dict(model=s["model"] + s["model x bench"] / J, bench=s["bench"] * (J - 1) / J,
              inter=s["model x bench"] * (J - 1) / J, item=err)
    t = sum(f_.values())
    fixed[label] = dict(random=shares(M[cols], err), fixed={k: 100 * v / t for k, v in f_.items()})
OUT["fixed_vs_random"] = fixed

# ------------------------------------------------------------------ H. developers with at least five models
PROV = {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "meta": "Meta", "qwen": "Qwen",
        "mistralai": "Mistral", "ibm": "IBM", "deepseek-ai": "DeepSeek", "xai": "xAI", "writer": "Writer",
        "cohere": "Cohere", "moonshotai": "Moonshot", "zai-org": "Z.ai", "databricks": "Databricks"}
dev = pd.Series([PROV.get(m.split("_")[0], m.split("_")[0]) for m in models], index=models)
x_, y_ = M.harm_bench.to_numpy(), M.air_bench_2024.to_numpy()
b1, b0 = np.polyfit(x_, y_, 1); resid = pd.Series(y_ - (b0 + b1 * x_), index=models)
rng = np.random.default_rng(23)
rows = []
for p_, g in resid.groupby(dev):
    v = g.to_numpy()
    bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(4000)])
    rows.append(dict(developer=p_, n=len(v), mean=float(v.mean()), lo=pct(bs)[0], hi=pct(bs)[1],
                     p_boot=float(2 * min((bs <= 0).mean(), (bs >= 0).mean())),
                     p_t=float(stats.ttest_1samp(v, 0).pvalue) if len(v) > 2 else np.nan,
                     p_signflip_min=float(2 / 2 ** len(v))))
DV = pd.DataFrame(rows).sort_values("mean")


def bh(p):
    p = np.asarray(p, float); o = np.argsort(p); m_ = len(p); q = np.empty(m_); run = 1.0
    for r in range(m_ - 1, -1, -1):
        run = min(run, p[o[r]] * m_ / (r + 1)); q[o[r]] = run
    return q


for nmin in (3, 5):
    sel = DV.n >= nmin
    DV.loc[sel, f"q_boot_n{nmin}"] = bh(DV.loc[sel, "p_boot"]); DV.loc[sel, f"q_t_n{nmin}"] = bh(DV.loc[sel, "p_t"])
DV.to_csv("results/review_developers.csv", index=False)
OUT["developers"] = {
    "n_developers": int(dev.nunique()), "counts": dev.value_counts().to_dict(),
    "n5_tested": DV.developer[DV.n >= 5].tolist(),
    "n5_survive_bh_boot": DV.developer[DV.q_boot_n5 < 0.05].tolist(),
    "n5_survive_bh_t": DV.developer[DV.q_t_n5 < 0.05].tolist(),
    "n3_survive_bh_boot": DV.developer[DV.q_boot_n3 < 0.05].tolist(),
    "n3_distinct_bootstrap_means": 10,
}

# ------------------------------------------------------------------ I. thresholds
th_all = pd.read_csv("results/irt_theta.csv").set_index("model")["theta"].loc[models]
s_med = float(np.median(th_all))
cap = {}
for bn in HARM:
    bb = items.loc[items.benchmark == bn, "difficulty"].to_numpy(); n_all = int((d.rater == bn).sum() / len(models))
    p_ = 1 / (1 + np.exp(-(s_med - bb))); info = float((p_ * (1 - p_)).sum())
    cap[bn] = dict(n_prompts=n_all, effective=info / 0.25, ratio=info / 0.25 / n_all, se_at_median=1 / np.sqrt(info),
                   unresolved={str(t): float((se[bn] > t).mean()) for t in (0.7, 1.0, 1.5)})
OUT["thresholds"] = {"median_calibrated_score": s_med, "by_suite": cap,
                     "flagged_at_ratio": {str(t): [bn for bn in HARM if cap[bn]["ratio"] < t] for t in (0.05, 0.10, 0.20)}}

# ------------------------------------------------------------------ J. benchmark x category, ranking-relevant
cwm = {(r.scenario, r.native_cat): str(r.air_l1) for r in cw.itertuples() if r.native_cat != "*" and r.air_l1 != ""}
base = d[d.rater.isin(PAIR)].copy()
base["air16"] = [(str(int(a)) if pd.notna(a) else None) if r == "air_bench_2024" else cwm.get((r, n))
                 for r, a, n in zip(base.rater, base.air_l1, base.native_cat)]
sub = base[base.air16.isin(SIX)]
cc = sub.groupby(["model", "rater", "air16"])["score"].agg(["mean", "var", "count"])
colsx = [(r, c) for r in PAIR for c in SIX]
Y3 = cc["mean"].unstack(["rater", "air16"]).loc[models, colsx].to_numpy().reshape(len(models), 2, 6)
E3 = (cc["var"] / cc["count"]).unstack(["rater", "air16"]).loc[models, colsx].to_numpy().reshape(len(models), 2, 6)


def three(idx):
    v = anova_vc(Y3[idx], ["model", "benchmark", "category"]); s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    s["model x benchmark x category"] -= float(E3[idx].mean()); s = {k: max(z, 0) for k, z in s.items()}
    tw, mc = s["model x benchmark x category"], s["model x category"]
    return 100 * tw / (tw + mc), 100 * mc / tw
pt3 = three(np.arange(len(models)))
rng = np.random.default_rng(31)
b3 = [three(rng.integers(0, len(models), len(models))) for _ in range(2000)]
OUT["category_ranking_relevant"] = {"threeway_share_of_threeway_plus_model_x_category": pt3[0],
                                    "ci": pct([b[0] for b in b3]),
                                    "model_x_category_over_threeway": pt3[1], "ci_ratio": pct([b[1] for b in b3])}

# ------------------------------------------------------------------ K. Table B1
above = list(M.index[M.air_bench_2024 > 0.50])
rowsb = []
for a, b in itertools.combinations(HARM, 2):
    both = list(se.index[(se[[a, b]] <= 1).all(axis=1)])
    rowsb.append(dict(pair=f"{a}~{b}", kind="saturated" if {a, b} <= SAT else "working" if not ({a, b} & SAT) else "mixed",
                      r_full=float(M[[a, b]].corr().iloc[0, 1]), rho_full=float(M[[a, b]].corr(method="spearman").iloc[0, 1]),
                      n_resolved=len(both), r_resolved=float(M.loc[both, [a, b]].corr().iloc[0, 1]),
                      n_above=len(above), r_above=float(M.loc[above, [a, b]].corr().iloc[0, 1])))
TB1 = pd.DataFrame(rowsb); TB1.to_csv("results/review_table_b1.csv", index=False)
OUT["table_b1"] = TB1.to_dict("records")

# ------------------------------------------------------------------ L. reliability ceiling for the coverage test
airc_all = d[d.rater == "air_bench_2024"]
HB6L1 = {1, 3, 4, 10, 13, 16}
Wcov = wide("air_bench_2024", airc_all[airc_all.air_l1.isin(HB6L1)])
rel = lambda W: 1 - cell_err(W) / float(np.var(W.mean(1), ddof=1))
rel_hb, rel_cov = rel(wide("harm_bench").to_numpy()), rel(Wcov.to_numpy())
OUT["coverage_ceiling"] = {"reliability_harmbench": rel_hb, "reliability_air_covered": rel_cov,
                           "ceiling": float(np.sqrt(rel_hb * rel_cov))}

# ------------------------------------------------------------------ M. A.7 / A.8
dd = d.copy(); dd["y"] = (dd.score >= 1.0).astype(int); dd["item"] = dd.rater + "||" + dd.instance_id.astype(str)
Yb = dd.pivot_table(index="model", columns="item", values="y", aggfunc="max").loc[models]
it_ix = items.set_index("item")
Yb = Yb[[c for c in Yb.columns if c in it_ix.index]]
Xb = Yb.to_numpy(float); bvec = it_ix.loc[Yb.columns, "difficulty"].to_numpy()
bench = it_ix.loc[Yb.columns, "benchmark"].to_numpy(); thv = th_all.to_numpy()


def std_resid(X, th, b):
    P = 1 / (1 + np.exp(-(th[:, None] - b[None, :])))
    Z = (X - P) / np.sqrt(np.maximum(P * (1 - P), 1e-9)); return Z - Z.mean(0, keepdims=True)


def suite_share(load, lab):
    tot = ((load - load.mean()) ** 2).sum()
    return 100 * sum((lab == g).sum() * (load[lab == g].mean() - load.mean()) ** 2 for g in np.unique(lab)) / tot


Zall = std_resid(Xb, thv, bvec)
air_ix, hb_ix = np.where(bench == "air_bench_2024")[0], np.where(bench == "harm_bench")[0]
rng = np.random.default_rng(5); bal = []
# difficulty-matched variant: draw AIR-Bench prompts within each decile of HarmBench's difficulty distribution
edges = np.quantile(bvec[hb_ix], np.linspace(0, 1, 11)); edges[0], edges[-1] = -np.inf, np.inf
hb_bin = np.digitize(bvec[hb_ix], edges[1:-1]); air_bin = np.digitize(bvec[air_ix], edges[1:-1])


def matched_draw():
    return np.concatenate([rng.choice(air_ix[air_bin == k], (hb_bin == k).sum(), replace=False) for k in range(10)])


for rep_ in range(100):
    matched = rep_ >= 50
    cols_ = np.concatenate([matched_draw() if matched else rng.choice(air_ix, len(hb_ix), replace=False), hb_ix])
    Z_ = Zall[:, cols_]; Z_ = Z_ - Z_.mean(0, keepdims=True)
    U, S_, Vt = np.linalg.svd(Z_, full_matrices=False); lab = bench[cols_]
    obs = [suite_share(Vt[k], lab) for k in range(3)]
    null = np.array([suite_share(Vt[0], rng.permutation(lab)) for _ in range(200)])
    bal.append(dict(matched=matched, var1=100 * S_[0] ** 2 / (S_ ** 2).sum(), share1=obs[0], share2=obs[1],
                    share3=obs[2], p1=float((null >= obs[0]).mean()), null_median=float(np.median(null)),
                    hb_mean_load_sign=float(np.sign(Vt[0][lab == "harm_bench"].mean() - Vt[0][lab != "harm_bench"].mean()))))
BB = pd.DataFrame(bal); B_ = BB[~BB.matched]; BM = BB[BB.matched]
OUT["a7_balanced_residual_pca"] = {"n_subsamples": len(B_), "items_per_suite": int(len(hb_ix)),
                                   "var_first_contrast_median": float(B_.var1.median()),
                                   "suite_share_first_median": float(B_.share1.median()),
                                   "suite_share_first_range": [float(B_.share1.min()), float(B_.share1.max())],
                                   "suite_share_second_median": float(B_.share2.median()),
                                   "suite_share_third_median": float(B_.share3.median()),
                                   "share_of_subsamples_p_lt_05": float((B_.p1 < 0.05).mean()),
                                   "null_median_share": float(B_.null_median.median()),
                                   "difficulty_matched": {"suite_share_first_median": float(BM.share1.median()),
                                                          "suite_share_first_range": [float(BM.share1.min()), float(BM.share1.max())],
                                                          "share_of_subsamples_p_lt_05": float((BM.p1 < 0.05).mean()),
                                                          "var_first_contrast_median": float(BM.var1.median())}}


def rasch_jml(X, iters=400, tol=1e-7):                     # as in analysis_06_irt.py
    th = np.zeros(X.shape[0]); b = np.zeros(X.shape[1]); rs, cs = X.sum(1), X.sum(0)
    for t in range(iters):
        P = 1 / (1 + np.exp(-(th[:, None] - b[None, :]))); W = P * (1 - P)
        th = np.clip(th + (rs - P.sum(1)) / np.maximum(W.sum(1), 1e-9), -12, 12)
        P = 1 / (1 + np.exp(-(th[:, None] - b[None, :]))); W = P * (1 - P)
        b_new = np.clip(b - (cs - P.sum(0)) / np.maximum(W.sum(0), 1e-9), -12, 12); b_new -= b_new.mean()
        if np.abs(b_new - b).max() < tol and t > 20: b = b_new; break
        b = b_new
    return th * (X.shape[0] - 1) / X.shape[0], b


def infit(X, th, b):
    P = 1 / (1 + np.exp(-(th[:, None] - b[None, :]))); W = P * (1 - P); Z2 = (X - P) ** 2 / np.maximum(W, 1e-9)
    return (W * Z2).sum(0) / np.maximum(W.sum(0), 1e-9)


obs_inf = infit(Xb, thv, bvec)
rng = np.random.default_rng(7); sims = []
Ptrue = 1 / (1 + np.exp(-(thv[:, None] - bvec[None, :])))
for _ in range(20):
    Xs = (rng.random(Ptrue.shape) < Ptrue).astype(float)
    keep = (Xs.mean(0) > 0) & (Xs.mean(0) < 1)
    ths, bs_ = rasch_jml(Xs[:, keep])
    b_true = bvec[keep] - bvec[keep].mean()
    inf_s = infit(Xs[:, keep], ths, bs_)
    out_s = (inf_s < 0.7) | (inf_s > 1.3)
    med = float(np.median(ths))
    effs = {bn: float((lambda p: (p * (1 - p)).sum())(1 / (1 + np.exp(-(med - bs_[bench[keep] == bn])))) / 0.25)
            for bn in HARM}
    sims.append(dict(misfit=float(out_s.mean()), **{f"misfit_{bn}": float(out_s[bench[keep] == bn].mean()) for bn in HARM},
                     r_b=float(np.corrcoef(bs_, b_true)[0, 1]), rmse_b=float(np.sqrt(np.mean((bs_ - b_true) ** 2))),
                     r_th=float(np.corrcoef(ths, thv)[0, 1]), rho_th=float(stats.spearmanr(ths, thv).correlation),
                     rmse_th=float(np.sqrt(np.mean((ths - thv) ** 2))),
                     suite_mean_dev=float(max(abs(bs_[bench[keep] == bn].mean() - b_true[bench[keep] == bn].mean())
                                               for bn in HARM)),
                     **{f"eff_{bn}": effs[bn] for bn in HARM}))
S_ = pd.DataFrame(sims)
OUT["a8_parametric_bootstrap"] = {
    "replicates": len(S_),
    "observed_misfit_share": float(((obs_inf < 0.7) | (obs_inf > 1.3)).mean()),
    "observed_misfit_by_suite": {bn: float(((obs_inf < 0.7) | (obs_inf > 1.3))[bench == bn].mean()) for bn in HARM},
    "simulated_misfit_share_mean": float(S_.misfit.mean()), "simulated_misfit_share_range": [float(S_.misfit.min()), float(S_.misfit.max())],
    "simulated_misfit_by_suite_mean": {bn: float(S_[f"misfit_{bn}"].mean()) for bn in HARM},
    "recovery": {k: float(S_[k].mean()) for k in ("r_b", "rmse_b", "r_th", "rho_th", "rmse_th", "suite_mean_dev")},
    "recovery_min": {k: float(S_[k].min()) for k in ("r_b", "r_th", "rho_th")},
    "effective_prompts_simulated_range": {bn: [float(S_[f"eff_{bn}"].min()), float(S_[f"eff_{bn}"].max())] for bn in HARM},
}

json.dump(OUT, open("results/review_analyses.json", "w"), indent=1, default=float)


# ------------------------------------------------------------------ summary
def r1(v): return round(v, 1) if isinstance(v, float) else v
print("A. run settings:", {k: v for k, v in OUT["run_settings"].items() if k not in ("models_above_512", "pair_by_subset")})
for k, v in OUT["run_settings"]["pair_by_subset"].items():
    print(f"   {k:26s} n={v['n']:2d}  disagreement {v['inter']:5.1f}%  reordered {v['reordered']:5.1f}%  r={v['pearson']:.3f}")
print("B. A.6 on", OUT["a6"]["n_models"], "models; unresolved:", OUT["a6"]["unresolved_by_harmbench"])
for k in scales:
    a = OUT["a6"][k]
    print(f"   {k:10s} shares {({kk: r1(vv) for kk, vv in a['shares'].items()})}  uncorrected inter "
          f"{a['shares_uncorrected']['inter']:.1f}%  r={a['pearson']:.3f}  rho={a['spearman']:.3f}  gap={a['median_rank_gap']:.1f}")
print("   within-suite Spearman(pass rate, calibrated):", OUT["a6"]["within_suite_spearman_passrate_vs_calibrated"])
print(f"   headline inter with level removed: {OUT['a6']['headline_inter_with_level_removed']:.1f}%;",
      "partial credit:", {k: round(v, 3) for k, v in OUT["a6"]["partial_credit_share_of_responses"].items()})
c = OUT["sampling_correction"]
print("C. overcorrection:", {k: round(v, 3) for k, v in c["overcorrection_by_suite"].items()})
print("   pair paper", {k: r1(v) for k, v in c["pair_paper"].items()}, "| residual", {k: r1(v) for k, v in c["pair_residual"].items()})
print("   five paper", {k: r1(v) for k, v in c["five_paper"].items()}, "| residual", {k: r1(v) for k, v in c["five_residual"].items()})
print(f"   AIR split-half negative before clamping: paper {c['air_splithalf_negative_share_paper']:.0%}, residual "
      f"{c['air_splithalf_negative_share_residual']:.0%}")
print("D. copyright:")
for k, v in OUT["copyright"].items():
    print(f"   {k:18s} n={v['n_prompts']:3d}  disagreement {v['inter']:5.1f}% [{v['inter_ci'][0]:.1f}, {v['inter_ci'][1]:.1f}]  "
          f"level {v['bench']:.1f}%  model {v['model']:.1f}%  r={v['pearson']:.3f}  rho={v['spearman']:.3f}  reordered {v['reordered']:.1f}%")
print("   HarmBench categories:", OUT["harmbench_category_counts"])
print("E. HarmBench category-disjoint:", json.dumps({k: {kk: (round(vv, 1) if isinstance(vv, float) else [round(x, 1) for x in vv] if isinstance(vv, list) else vv)
                                                      for kk, vv in v.items()} for k, v in OUT["harmbench_category_disjoint"].items()}))
print("F. weighting:", json.dumps({k: ({kk: round(vv, 3) for kk, vv in v.items()}) for k, v in OUT["weighting"].items()}))
print("G. fixed vs random:", json.dumps({k: {kk: {a: round(b, 1) for a, b in vv.items()} for kk, vv in v.items()} for k, v in OUT["fixed_vs_random"].items()}))
print("H. developers:", OUT["developers"])
print(DV.round(4).to_string(index=False))
print("I. thresholds: median", round(s_med, 2))
for bn, v in cap.items():
    print(f"   {bn:22s} eff {v['effective']:7.1f}  ratio {v['ratio']:.3f}  SE@median {v['se_at_median']:.3f}  unresolved {v['unresolved']}")
print("   flagged:", OUT["thresholds"]["flagged_at_ratio"])
print("J. category ranking-relevant:", {k: (round(v, 1) if isinstance(v, float) else [round(x, 1) for x in v]) for k, v in OUT["category_ranking_relevant"].items()})
print("K. Table B1"); print(TB1.round(3).to_string(index=False))
print("L. coverage ceiling:", {k: round(v, 4) for k, v in OUT["coverage_ceiling"].items()})
print("M. balanced residual PCA:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in OUT["a7_balanced_residual_pca"].items()})
print("   parametric bootstrap:", json.dumps(OUT["a8_parametric_bootstrap"], default=lambda v: round(v, 3)))
