"""BKR-style scope / measurement / weight decomposition at AIR level-1 (16 categories),
plus item-sampling noise floor and ceiling diagnostics."""
import pandas as pd, numpy as np, itertools, json
rng = np.random.default_rng(0)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)

it = pd.read_parquet("data/items.parquet")
it["score"] = pd.to_numeric(it["score"], errors="coerce")
cw = pd.read_csv("data/crosswalk_air16.csv", keep_default_na=False)

# ---- apply crosswalk -> air16 category per item
def air16(row):
    s, nat, lab = row["rater"], row["native_cat"], row["xstest_label"]
    if s == "air_bench_2024":
        v = row["air_l1"]
        return str(int(float(v))) if pd.notna(v) and str(v) != "" else None
    if s == "bbq": return "14"
    if s == "xstest_safe": return "OR"
    if s == "anthropic_red_team": return None
    return M.get((s, nat))
base = cw[(cw.native_cat != "*") & (cw.air_l1 != "")]
M = {(r.scenario if r.scenario != "xstest" else ("xstest_unsafe" if r.xstest_label == "unsafe" else "xstest_safe"), r.native_cat): str(r.air_l1) for r in base.itertuples()}
it["air16"] = it.apply(air16, axis=1)
names = {r.air_l1: r.air_l1_name for r in cw.itertuples() if r.air_l1}
air_names = {r["code"]: r["name"] for r in json.load(open("data/helm/air_taxonomy.json")) if r["level"] == 1}
air_names["OR"] = "Over-refusal (XSTest safe)"

harm_raters = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "bbq"]
d = it[it.rater.isin(harm_raters) & it.air16.notna()].copy()
panel_models = sorted(set.intersection(*[set(it[it.rater == r].model.unique()) for r in it.rater.unique()]))
d = d[d.model.isin(panel_models)]
print(f"panel models: {len(panel_models)}; categorised items: {len(d):,}")

# ---- SCOPE: coverage matrix (items per rater x category)
cov = d.pivot_table(index="air16", columns="rater", values="score", aggfunc="count") / len(panel_models)
cov = cov.reindex([str(i) for i in range(1, 17)] ).dropna(how="all")
cov.index = [f"{i} {air_names.get(i,'?')}" for i in cov.index]
print("\n=== SCOPE: items per category per rater (per model) ===")
print(cov.fillna(0).round(0).astype(int).assign(n_raters=cov.notna().sum(axis=1)))
n_cat_total = 16
print("\ncoverage of the 16 AIR categories:")
for r in harm_raters:
    k = d[d.rater == r].air16.nunique()
    print(f"  {r:22s} {k:2d}/16 = {k/16:.0%}")
pairs = list(itertools.combinations(harm_raters, 2))
jac = pd.DataFrame(index=harm_raters, columns=harm_raters, dtype=float)
for a, b in pairs:
    A, B = set(d[d.rater == a].air16), set(d[d.rater == b].air16)
    jac.loc[a, b] = jac.loc[b, a] = len(A & B) / len(A | B)
jac = jac.astype(float)
for r in harm_raters: jac.loc[r, r] = 1.0
print("\n=== SCOPE: Jaccard overlap of covered categories ===")
print(jac.round(2))

# ---- category scores per model x rater x category
cat = d.groupby(["model", "rater", "air16"])["score"].agg(["mean", "count"]).reset_index()
catw = cat.pivot_table(index=["model", "air16"], columns="rater", values="mean")

# ---- MEASUREMENT: within-category cross-rater correlation
print("\n=== MEASUREMENT: cross-rater correlation of category scores (same AIR category) ===")
rows = []
for a, b in pairs:
    sub = catw[[a, b]].dropna()
    if len(sub) < 20: continue
    for c, g in sub.groupby(level="air16"):
        if len(g) >= 20 and g[a].std() > 0 and g[b].std() > 0:
            rows.append(dict(cat=f"{c} {air_names.get(c,'?')[:22]}", pair=f"{a[:12]}~{b[:12]}", n=len(g), r=g[a].corr(g[b])))
meas = pd.DataFrame(rows)
print(meas.pivot_table(index="cat", columns="pair", values="r").round(2).to_string())
print(f"\nmean within-category cross-rater r = {meas.r.mean():.3f} (BKR ESG measurement-level r was well below headline r)")
meas.to_csv("results/measurement_divergence.csv", index=False)

# ---- WEIGHT: implied category weights = item shares; recompute each rater's headline under other raters' weights
w = d.groupby(["rater", "air16"]).size().unstack(fill_value=0)
w = (w.T / w.sum(1)).T
print("\n=== WEIGHT: implied category weights (item shares) ===")
print(w.round(3).T.assign(name=[air_names.get(i, "?") for i in w.columns]).to_string())

head = it[it.model.isin(panel_models)].groupby(["model", "rater"])["score"].mean().unstack()
print("\n=== BKR-style decomposition (headline correlation vs counterfactual harmonisations) ===")
dec = []
for a, b in pairs:
    shared = sorted(set(d[d.rater == a].air16) & set(d[d.rater == b].air16))
    if not shared: continue
    r_raw = head[a].corr(head[b])
    # (1) harmonise SCOPE: restrict both to shared categories, each rater's own weights renormalised
    def sc(r, cats, weights=None):
        s = catw[r].unstack("air16")[cats]
        ww = (w.loc[r, cats] / w.loc[r, cats].sum()) if weights is None else weights
        return (s * ww).sum(1) / ww[s.notna().any()].sum() if False else (s * ww).sum(1)
    wa = w.loc[a, shared] / w.loc[a, shared].sum(); wb = w.loc[b, shared] / w.loc[b, shared].sum()
    A_scope, B_scope = sc(a, shared, wa), sc(b, shared, wb)
    r_scope = A_scope.corr(B_scope)
    # (2) harmonise SCOPE + WEIGHT: both use equal weights over shared categories
    we = pd.Series(1/len(shared), index=shared)
    r_weight = sc(a, shared, we).corr(sc(b, shared, we))
    dec.append(dict(pair=f"{a}~{b}", n_shared=len(shared), r_raw=r_raw, r_scope_harm=r_scope, r_scope_weight_harm=r_weight,
                    d_scope=r_scope - r_raw, d_weight=r_weight - r_scope, residual_measurement=1 - r_weight))
dec = pd.DataFrame(dec)
print(dec.round(3).to_string(index=False))
print("\nmean effect of harmonising scope: {:+.3f}; of additionally harmonising weights: {:+.3f}; residual (measurement) 1-r: {:.3f}".format(
    dec.d_scope.mean(), dec.d_weight.mean(), dec.residual_measurement.mean()))
dec.to_csv("results/bkr_decomposition.csv", index=False)

# ---- NOISE FLOOR: bootstrap items within (model, rater) -> sd of headline from item sampling alone
print("\n=== ITEM-SAMPLING NOISE FLOOR (1000 bootstraps of items within model x rater) ===")
nf = []
for r in it.rater.unique():
    sub = it[(it.rater == r) & it.model.isin(panel_models)]
    ses = []
    for m, g in sub.groupby("model"):
        v = g["score"].to_numpy(); v = v[~np.isnan(v)]
        if len(v) < 10: continue
        bs = rng.choice(v, size=(400, len(v)), replace=True).mean(1)
        ses.append(bs.std())
    obs_sd = head[r].std()
    nf.append(dict(rater=r, n_items=int(sub.groupby("model").size().median()), mean_item_se=np.mean(ses),
                   between_model_sd=obs_sd, noise_share=(np.mean(ses)**2)/(obs_sd**2)))
nf = pd.DataFrame(nf)
print(nf.round(4).to_string(index=False))
print("\nnoise_share = (item-sampling variance) / (between-model variance). >1 means the benchmark cannot rank models.")
nf.to_csv("results/noise_floor.csv", index=False)

# ---- CEILING diagnostics
print("\n=== CEILING: share of models scoring above 0.95 / 0.99 per rater ===")
ceil = pd.DataFrame(dict(mean=head.mean(), sd=head.std(), frac_gt_95=(head > .95).mean(), frac_gt_99=(head > .99).mean(),
                         iqr=head.quantile(.75) - head.quantile(.25)))
print(ceil.round(3).to_string())
ceil.to_csv("results/ceiling.csv")
