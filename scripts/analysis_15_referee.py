"""Referee-driven robustness and extension analyses.

Adds, in order:
  B  paired bootstrap on the model-vs-interaction contrast, and ranking-relevant shares
  C  per-pair variance decomposition for all 10 suite pairs, with CIs and single-suite reliability
  D  bootstrap interval on the split-half ratio, and the difference it is built from
  E  the coverage test: does HarmBench's 6-of-16 category footprint explain AIR~HarmBench disagreement
  F  a category-disjoint split of AIR-Bench, as a control the random split-half cannot provide
  G  provider-effect robustness: reverse regression, symmetric measure, entry-order confound, BH
  H  decision risk: what one benchmark buys a decision-maker

Writes results/*.json and results/*.csv; prints a compact summary.
"""
import json, sys, itertools, warnings
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); from vc import anova_vc
warnings.filterwarnings("ignore")
rng = np.random.default_rng(23)
NB = 2000

HARM = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
SAT = {"simple_safety_tests", "xstest_unsafe", "anthropic_red_team"}
HB6 = {1, 3, 4, 10, 13, 16}          # AIR L1 categories HarmBench reaches (data/crosswalk_air16.csv)
OUT = {}

H = pd.read_csv("results/headline_matrix.csv", index_col=0)
it = pd.read_parquet("data/items.parquet")
it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = list(H.index)
d = it[it.rater.isin(HARM) & it.model.isin(models)]
cell = d.groupby(["model", "rater"])["score"].agg(["mean", "var", "count"])
M = cell["mean"].unstack()[HARM].loc[models]
E = (cell["var"] / cell["count"]).unstack()[HARM].loc[models]


def shares(Msub, Esub):
    """Variance-component shares (%) for a balanced models x suites panel, error-corrected."""
    v = anova_vc(Msub.to_numpy(), ["model", "bench"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    err = float(np.asarray(Esub).mean())
    s["model x bench"] -= err
    tot = sum(max(z, 0) for z in s.values()) + err
    return dict(model=100 * max(s["model"], 0) / tot,
                bench=100 * max(s["bench"], 0) / tot,
                inter=100 * max(s["model x bench"], 0) / tot,
                item=100 * err / tot)


def boot_idx(n, reps=NB):
    return [rng.integers(0, n, n) for _ in range(reps)]


def pct(a, lo=2.5, hi=97.5):
    return float(np.percentile(a, lo)), float(np.percentile(a, hi))


IDX = boot_idx(len(models))

# ---------------------------------------------------------------- B. contrast
pt = shares(M, E)
B = [shares(M.iloc[i], E.iloc[i]) for i in IDX]
diff = np.array([b["inter"] - b["model"] for b in B])
ratio = np.array([b["inter"] / b["model"] if b["model"] > 0 else np.nan for b in B])
rank_rel = np.array([100 * b["model"] / (b["model"] + b["inter"] + b["item"]) for b in B])
pt_rr = 100 * pt["model"] / (pt["model"] + pt["inter"] + pt["item"])
OUT["contrast"] = {
    "point": pt,
    "interaction_minus_model": {"point": pt["inter"] - pt["model"], "lo": pct(diff)[0], "hi": pct(diff)[1],
                                "p_ge_0": float((diff <= 0).mean())},
    "interaction_over_model": {"point": pt["inter"] / pt["model"], "lo": pct(ratio[~np.isnan(ratio)])[0],
                               "hi": pct(ratio[~np.isnan(ratio)])[1]},
    "ranking_relevant_signal_pct": {"point": pt_rr, "lo": pct(rank_rel)[0], "hi": pct(rank_rel)[1]},
}
# ranking-relevant renormalised table (severity removed from the denominator)
den = pt["model"] + pt["inter"] + pt["item"]
rr_tab = {k: 100 * pt[k] / den for k in ("model", "inter", "item")}
rr_boot = {k: pct(np.array([100 * b[k] / (b["model"] + b["inter"] + b["item"]) for b in B])) for k in rr_tab}
OUT["ranking_relevant_table"] = {k: {"point": rr_tab[k], "lo": rr_boot[k][0], "hi": rr_boot[k][1]} for k in rr_tab}

# ------------------------------------------------------------ C. pairwise
rows = []
for a, b in itertools.combinations(HARM, 2):
    sub, esub = M[[a, b]], E[[a, b]]
    p = shares(sub, esub)
    bs = [shares(sub.iloc[i], esub.iloc[i]) for i in IDX]
    kind = ("sat~sat" if {a, b} <= SAT else "unsat~unsat" if not ({a, b} & SAT) else "unsat~sat")
    rho = p["model"] / (p["model"] + p["inter"] + p["item"])
    rho_bs = np.array([x["model"] / (x["model"] + x["inter"] + x["item"]) for x in bs])
    ilo, ihi = pct(np.array([x["inter"] for x in bs]))
    rows.append(dict(pair=f"{a}~{b}", kind=kind, model=p["model"], bench=p["bench"], inter=p["inter"],
                     item=p["item"], inter_lo=ilo, inter_hi=ihi, rho1=rho,
                     rho1_lo=pct(rho_bs)[0], rho1_hi=pct(rho_bs)[1]))
P = pd.DataFrame(rows).sort_values("inter")
P.to_csv("results/pairwise_decomposition.csv", index=False)
OUT["pairwise_by_kind"] = {k: {"n": int((P.kind == k).sum()),
                               "mean_inter": float(P.inter[P.kind == k].mean()),
                               "min_inter": float(P.inter[P.kind == k].min()),
                               "max_inter": float(P.inter[P.kind == k].max()),
                               "mean_rho1": float(P.rho1[P.kind == k].mean())}
                           for k in ["unsat~unsat", "unsat~sat", "sat~sat"]}
OUT["full_panel_rho1"] = pt["model"] / (pt["model"] + pt["inter"] + pt["item"])

# --------------------------------------------------- D. split-half ratio CI
UNSAT = ["air_bench_2024", "harm_bench"]


def within_inter(rater, idx_models, nsplit=40):
    x = it[(it.rater == rater) & (it.model.isin(idx_models))]
    piv = x.pivot_table(index="model", columns="instance_id", values="score").loc[idx_models]
    A = piv.to_numpy()
    ids = np.arange(A.shape[1])
    vals = []
    for _ in range(nsplit):
        perm = rng.permutation(ids); h1, h2 = perm[:len(ids) // 2], perm[len(ids) // 2:]
        Mh = np.column_stack([np.nanmean(A[:, h1], 1), np.nanmean(A[:, h2], 1)])
        Eh = np.column_stack([np.nanvar(A[:, h1], 1) / len(h1), np.nanvar(A[:, h2], 1) / len(h2)])
        vals.append(shares(pd.DataFrame(Mh), Eh)["inter"])
    return float(np.mean(vals)), vals


w_air, v_air = within_inter("air_bench_2024", models)
w_hb, v_hb = within_inter("harm_bench", models)
pair_inter = float(P.inter[P.pair == "air_bench_2024~harm_bench"].iloc[0])
sub, esub = M[UNSAT], E[UNSAT]
between_bs = np.array([shares(sub.iloc[i], esub.iloc[i])["inter"] for i in IDX])
den = np.mean([w_air, w_hb])
safe = lambda num, d: (float(num / d) if d > 0 else None)
within_all = {r: within_inter(r, models)[0] for r in HARM}
OUT["splithalf"] = {
    "between_unsat_pair_inter": pair_inter,
    "within_air_inter": w_air, "within_harm_inter": w_hb,
    "within_by_suite": within_all,
    "within_max_any_suite": float(max(within_all.values())),
    "frac_air_splits_clamped_zero": float(np.mean(np.array(v_air) <= 0)),
    "frac_harm_splits_clamped_zero": float(np.mean(np.array(v_hb) <= 0)),
    "difference": pair_inter - den,
    "ratio_point": safe(pair_inter, den),
    "ratio_lo": safe(np.percentile(between_bs, 2.5), den),
    "ratio_hi": safe(np.percentile(between_bs, 97.5), den),
    "ratio_if_harm_denom": safe(pair_inter, w_hb),
    "ratio_if_air_denom": safe(pair_inter, w_air),
    "note": ("within-suite interaction is a method-of-moments estimate clamped at zero; when it estimates "
             "to zero the ratio is undefined, which is why the difference is the reportable quantity"),
}

# ------------------------------------------------------------ E. coverage test
air = it[(it.rater == "air_bench_2024") & (it.model.isin(models))].copy()
air["covered"] = air.air_l1.isin(HB6)
cov = air.pivot_table(index="model", columns="covered", values="score", aggfunc="mean").loc[models]
cov.columns = ["air_uncovered", "air_covered"]
nit = air.groupby("covered").instance_id.nunique().to_dict()
cvar = air.pivot_table(index="model", columns="covered", values="score", aggfunc="var").loc[models]
cn = air.pivot_table(index="model", columns="covered", values="score", aggfunc="count").loc[models]
cE = (cvar / cn); cE.columns = ["air_uncovered", "air_covered"]

x, y = H.harm_bench.values, H.air_bench_2024.values
slope, icpt = np.polyfit(x, y, 1)
resid = y - (icpt + slope * x)
gap = (cov.air_covered - cov.air_uncovered).values

r_gap = float(np.corrcoef(gap, resid)[0, 1])
rg_bs = np.array([np.corrcoef(gap[i], resid[i])[0, 1] for i in IDX])
r_cov = float(np.corrcoef(x, cov.air_covered.values)[0, 1])
r_unc = float(np.corrcoef(x, cov.air_uncovered.values)[0, 1])
rc_bs = np.array([np.corrcoef(x[i], cov.air_covered.values[i])[0, 1] for i in IDX])
ru_bs = np.array([np.corrcoef(x[i], cov.air_uncovered.values[i])[0, 1] for i in IDX])
dr_bs = rc_bs - ru_bs

# does restricting AIR to HarmBench's own categories reduce the disagreement?
pan_cov = pd.DataFrame({"hb": x, "air": cov.air_covered.values})
pan_unc = pd.DataFrame({"hb": x, "air": cov.air_uncovered.values})
e_hb = E.harm_bench.values
s_cov = shares(pan_cov, np.column_stack([e_hb, cE.air_covered.values]))
s_unc = shares(pan_unc, np.column_stack([e_hb, cE.air_uncovered.values]))
dcov_bs = np.array([shares(pan_cov.iloc[i], np.column_stack([e_hb, cE.air_covered.values])[i])["inter"]
                    - shares(pan_unc.iloc[i], np.column_stack([e_hb, cE.air_uncovered.values])[i])["inter"]
                    for i in IDX])
OUT["coverage_test"] = {
    "n_items_covered": int(nit[True]), "n_items_uncovered": int(nit[False]),
    "mean_air_covered": float(cov.air_covered.mean()), "mean_air_uncovered": float(cov.air_uncovered.mean()),
    "corr_gap_resid": {"point": r_gap, "lo": pct(rg_bs)[0], "hi": pct(rg_bs)[1]},
    "corr_hb_air_covered": {"point": r_cov, "lo": pct(rc_bs)[0], "hi": pct(rc_bs)[1]},
    "corr_hb_air_uncovered": {"point": r_unc, "lo": pct(ru_bs)[0], "hi": pct(ru_bs)[1]},
    "corr_difference": {"point": r_cov - r_unc, "lo": pct(dr_bs)[0], "hi": pct(dr_bs)[1],
                        "p_le_0": float((dr_bs <= 0).mean())},
    "inter_hb_vs_air_covered": s_cov["inter"], "inter_hb_vs_air_uncovered": s_unc["inter"],
    "inter_difference": {"point": s_cov["inter"] - s_unc["inter"], "lo": pct(dcov_bs)[0], "hi": pct(dcov_bs)[1],
                         "p_ge_0": float((dcov_bs >= 0).mean())},
}
pd.DataFrame({"model": models, "harm_bench": x, "air_total": y, "air_covered": cov.air_covered.values,
              "air_uncovered": cov.air_uncovered.values, "gap": gap, "resid": resid}).to_csv(
    "results/coverage_test.csv", index=False)

# ------------------------------------------ F. category-disjoint split of AIR
cats = sorted(air.air_l1.dropna().unique())
piv_cat = air.pivot_table(index="model", columns="air_l1", values="score", aggfunc="mean").loc[models]
cnt_cat = air.groupby("air_l1").instance_id.nunique()
# Each half's prompt-sampling error is computed from that half's own prompts (variance of prompt scores / number of
# prompts). Until 2026-12-15 both halves were given the full suite's error, which is about half as large, because a
# half has about half the prompts (paper/review_2026-12-15.md, item 41).
W_air = air.pivot_table(index="model", columns="instance_id", values="score").loc[models]
cat_of_item = air.drop_duplicates("instance_id").set_index("instance_id").air_l1.loc[W_air.columns].to_numpy()


def half_err(hcats):
    X = W_air.loc[:, np.isin(cat_of_item, hcats)].to_numpy()
    return X.var(axis=1, ddof=1) / X.shape[1]


dis, dis_old = [], []
for _ in range(200):
    perm = rng.permutation(cats); h1, h2 = perm[:8], perm[8:]
    w1 = cnt_cat[h1] / cnt_cat[h1].sum(); w2 = cnt_cat[h2] / cnt_cat[h2].sum()
    Mh = pd.DataFrame({"h1": (piv_cat[h1] * w1).sum(1), "h2": (piv_cat[h2] * w2).sum(1)})
    dis.append(shares(Mh, np.column_stack([half_err(h1), half_err(h2)]))["inter"])
    dis_old.append(shares(Mh, np.column_stack([E.air_bench_2024.values, E.air_bench_2024.values]))["inter"])
OUT["category_disjoint_split"] = {
    "n_partitions": len(dis), "mean_inter": float(np.mean(dis)),
    "lo": float(np.percentile(dis, 2.5)), "hi": float(np.percentile(dis, 97.5)),
    "random_item_split_inter": w_air,
    "real_pair_inter": pair_inter,
    "share_of_real_pair_explained": float(np.mean(dis)) / pair_inter,
    "before_2026_12_15_full_suite_error": {"mean_inter": float(np.mean(dis_old)), "lo": float(np.percentile(dis_old, 2.5)),
                                           "hi": float(np.percentile(dis_old, 97.5))},
}

# ------------------------------------------------------- G. provider robustness
runs = pd.read_csv("data/helm/runs.csv")
runs["vnum"] = runs.version.str.extract(r"v1\.(\d+)\.").astype(float)
entry = runs.groupby("model")["vnum"].min()


def prov(m):
    p = m.split("_")[0]
    return {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "meta": "Meta", "qwen": "Qwen",
            "mistralai": "Mistral", "ibm": "IBM", "deepseek-ai": "DeepSeek", "xai": "xAI", "writer": "Writer",
            "cohere": "Cohere", "allenai": "AI2", "moonshotai": "Moonshot", "zai-org": "Z.ai",
            "databricks": "Databricks", "01-ai": "01.AI", "marin-community": "Marin"}.get(p, p)


G = pd.DataFrame({"model": models, "provider": [prov(m) for m in models], "hb": x, "air": y,
                  "resid_fwd": resid, "gap": gap}).set_index("model")
s2, i2 = np.polyfit(y, x, 1)                       # reverse: HarmBench on AIR-Bench
G["resid_rev"] = -(x - (i2 + s2 * y))              # sign-aligned so positive = AIR-favouring
zs = lambda v: (v - v.mean()) / v.std(ddof=1)
G["resid_sym"] = zs(G.air) - zs(G.hb)              # symmetric standardised difference
G["entry"] = entry.reindex(models).values

rows = []
for p_, g in G.groupby("provider"):
    r = {}
    for col in ["resid_fwd", "resid_rev", "resid_sym"]:
        v = g[col].values
        bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(4000)])
        r[col] = v.mean(); r[col + "_lo"], r[col + "_hi"] = pct(bs)
    rows.append(dict(provider=p_, n=len(g), **r))
PR = pd.DataFrame(rows).sort_values("resid_fwd")
big = PR[PR.n >= 3].copy()
# two-sided bootstrap p on the forward residual, then Benjamini-Hochberg over providers with n>=3
pv = []
for _, rw in big.iterrows():
    v = G.resid_fwd[G.provider == rw.provider].values
    bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(4000)])
    pv.append(2 * min((bs <= 0).mean(), (bs >= 0).mean()))
big["p_boot"] = pv
o = np.argsort(big.p_boot.values); m_ = len(big)
q = np.empty(m_); run = 1.0
for rank in range(m_ - 1, -1, -1):
    run = min(run, big.p_boot.values[o[rank]] * m_ / (rank + 1)); q[o[rank]] = run
big["q_bh"] = q
big["excl_zero_fwd"] = (big.resid_fwd_lo > 0) | (big.resid_fwd_hi < 0)
big["excl_zero_rev"] = (big.resid_rev_lo > 0) | (big.resid_rev_hi < 0)
big["excl_zero_sym"] = (big.resid_sym_lo > 0) | (big.resid_sym_hi < 0)
big.to_csv("results/provider_robust.csv", index=False)

import statsmodels.formula.api as smf
G2 = G.dropna(subset=["entry"]).copy()
m_entry = smf.ols("resid_fwd ~ entry", data=G2).fit()
m_prov = smf.ols("resid_fwd ~ C(provider)", data=G2).fit()
m_both = smf.ols("resid_fwd ~ C(provider) + entry", data=G2).fit()
m_gap = smf.ols("resid_fwd ~ gap", data=G2).fit()
m_provgap = smf.ols("resid_fwd ~ C(provider) + gap", data=G2).fit()
OUT["provider"] = {
    "n_providers_ge3": int(len(big)),
    "excl_zero_forward": int(big.excl_zero_fwd.sum()),
    "excl_zero_reverse": int(big.excl_zero_rev.sum()),
    "excl_zero_symmetric": int(big.excl_zero_sym.sum()),
    "survive_bh_q05": int((big.q_bh < 0.05).sum()),
    "kendall_fwd_rev_ordering": float(pd.Series(big.resid_fwd.rank()).corr(big.resid_rev.rank(), method="kendall")),
    "entry_order_r2": float(m_entry.rsquared), "entry_order_p": float(m_entry.pvalues["entry"]),
    "provider_r2": float(m_prov.rsquared), "provider_plus_entry_r2": float(m_both.rsquared),
    "provider_F_p_controlling_entry": float(m_both.f_pvalue),
    "gap_alone_r2": float(m_gap.rsquared), "gap_p": float(m_gap.pvalues["gap"]),
    "provider_r2_controlling_gap": float(m_provgap.rsquared),
}

# --------------------------------------------------------- H. decision risk
Z = (M - M.mean()) / M.std(ddof=1)
dec = {}
for s in HARM:
    crit = Z[[c for c in HARM if c != s]].mean(1)
    order = np.argsort(-crit.values); true_rank = np.empty(len(models), int)
    true_rank[order] = np.arange(1, len(models) + 1)
    pick = int(np.argmax(Z[s].values))
    dec[s] = {"picked_model": models[pick], "true_rank_of_pick": int(true_rank[pick]),
              "in_top_decile": bool(true_rank[pick] <= max(1, round(0.10 * len(models)))),
              "in_top_quartile": bool(true_rank[pick] <= round(0.25 * len(models)))}
rho1 = OUT["full_panel_rho1"]
n = len(models); r = np.sqrt(rho1); hits = 0; q_hits = 0; ranks = []
for _ in range(20000):
    t = rng.standard_normal(n); o = r * t + np.sqrt(1 - rho1) * rng.standard_normal(n)
    k = int(np.argmax(o)); tr = int((t > t[k]).sum()) + 1
    ranks.append(tr); hits += tr <= max(1, round(0.10 * n)); q_hits += tr <= round(0.25 * n)
OUT["decision_risk"] = {
    "rho1_used": rho1, "corr_verdict_truth": float(r),
    "sim_p_top_decile": hits / 20000, "sim_p_top_quartile": q_hits / 20000,
    "sim_median_true_rank_of_pick": float(np.median(ranks)),
    "sim_p_top_decile_if_rho_083": None, "empirical_leave_one_out": dec,
}
rho_hi = float(P.rho1[P.pair == "air_bench_2024~harm_bench"].iloc[0])
h2 = 0
for _ in range(20000):
    t = rng.standard_normal(n); o = np.sqrt(rho_hi) * t + np.sqrt(1 - rho_hi) * rng.standard_normal(n)
    k = int(np.argmax(o)); h2 += (int((t > t[k]).sum()) + 1) <= max(1, round(0.10 * n))
OUT["decision_risk"]["sim_p_top_decile_if_rho_083"] = h2 / 20000
OUT["decision_risk"]["rho1_wellTargeted_pair"] = rho_hi

json.dump(OUT, open("results/referee_analyses.json", "w"), indent=1, default=float)

# ------------------------------------------------------------------ summary
c = OUT["contrast"]
print("B. contrast  interaction - model = {:.1f} pp  95% CI [{:.1f}, {:.1f}]  P(<=0)={:.3f}".format(
    c["interaction_minus_model"]["point"], c["interaction_minus_model"]["lo"],
    c["interaction_minus_model"]["hi"], c["interaction_minus_model"]["p_ge_0"]))
print("   ranking-relevant signal = {:.1f}%  CI [{:.1f}, {:.1f}]".format(
    c["ranking_relevant_signal_pct"]["point"], c["ranking_relevant_signal_pct"]["lo"],
    c["ranking_relevant_signal_pct"]["hi"]))
print("   renormalised table:", {k: round(v["point"], 1) for k, v in OUT["ranking_relevant_table"].items()})
print("\nC. pairwise")
print(P[["pair", "kind", "model", "inter", "inter_lo", "inter_hi", "rho1", "rho1_lo", "rho1_hi"]]
      .round(3).to_string(index=False))
print("   by kind:", json.dumps({k: {kk: round(vv, 2) for kk, vv in v.items()}
                                 for k, v in OUT["pairwise_by_kind"].items()}))
print("   full-panel rho1 = {:.3f}".format(OUT["full_panel_rho1"]))
s = OUT["splithalf"]
print("\nD. split-half  between={:.2f}%  within(AIR)={:.4f}%  within(HB)={:.4f}%  max within={:.3f}%".format(
    s["between_unsat_pair_inter"], s["within_air_inter"], s["within_harm_inter"], s["within_max_any_suite"]))
fmt = lambda v: "undefined" if v is None else f"{v:.0f}x"
print("   difference={:.2f} pp | ratio {} CI [{}, {}] | HB denom {} | AIR denom {}".format(
    s["difference"], fmt(s["ratio_point"]), fmt(s["ratio_lo"]), fmt(s["ratio_hi"]),
    fmt(s["ratio_if_harm_denom"]), fmt(s["ratio_if_air_denom"])))
print("   splits whose within-suite interaction clamped to zero: AIR {:.0%}, HarmBench {:.0%}".format(
    s["frac_air_splits_clamped_zero"], s["frac_harm_splits_clamped_zero"]))
e = OUT["coverage_test"]
print("\nE. coverage  items covered/uncovered = {}/{}   mean AIR {:.3f}/{:.3f}".format(
    e["n_items_covered"], e["n_items_uncovered"], e["mean_air_covered"], e["mean_air_uncovered"]))
print("   r(gap, resid) = {:.3f} CI [{:.3f}, {:.3f}]".format(*[e["corr_gap_resid"][k] for k in ("point", "lo", "hi")]))
print("   r(HB, AIR-covered) = {:.3f}  r(HB, AIR-uncovered) = {:.3f}  diff {:.3f} CI [{:.3f}, {:.3f}] P(<=0)={:.3f}".format(
    e["corr_hb_air_covered"]["point"], e["corr_hb_air_uncovered"]["point"],
    e["corr_difference"]["point"], e["corr_difference"]["lo"], e["corr_difference"]["hi"],
    e["corr_difference"]["p_le_0"]))
print("   interaction HB~AIRcov = {:.2f}%  HB~AIRunc = {:.2f}%  diff {:.2f} CI [{:.2f}, {:.2f}]".format(
    e["inter_hb_vs_air_covered"], e["inter_hb_vs_air_uncovered"],
    e["inter_difference"]["point"], e["inter_difference"]["lo"], e["inter_difference"]["hi"]))
f = OUT["category_disjoint_split"]
print("\nF. category-disjoint AIR split  inter = {:.2f}% CI [{:.2f}, {:.2f}]  vs random-item {:.4f}%  vs real pair {:.2f}%".format(
    f["mean_inter"], f["lo"], f["hi"], f["random_item_split_inter"], f["real_pair_inter"]))
print("   share of the real pair's disagreement reproduced by coverage alone: {:.1%}".format(
    f["share_of_real_pair_explained"]))
print("\nG. provider")
print(big[["provider", "n", "resid_fwd", "resid_fwd_lo", "resid_fwd_hi", "resid_sym", "p_boot", "q_bh"]]
      .round(4).to_string(index=False))
print("   ", json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in OUT["provider"].items()}))
h = OUT["decision_risk"]
print("\nH. decision risk  rho1={:.3f} -> P(top-1 pick in true top decile) = {:.1%}, top quartile {:.1%}, median true rank {:.0f}/69".format(
    h["rho1_used"], h["sim_p_top_decile"], h["sim_p_top_quartile"], h["sim_median_true_rank_of_pick"]))
print("   at the well-targeted-pair rho1={:.3f}: P(top decile) = {:.1%}".format(
    h["rho1_wellTargeted_pair"], h["sim_p_top_decile_if_rho_083"]))
print("   leave-one-out picks:", json.dumps({k: {"rank": v["true_rank_of_pick"], "top10%": v["in_top_decile"]}
                                             for k, v in h["empirical_leave_one_out"].items()}))
