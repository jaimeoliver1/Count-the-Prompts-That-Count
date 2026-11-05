"""Panel construction + BKR-style pairwise correlations + judge facet. Reads data/items.csv.gz."""
import pandas as pd, numpy as np, json, glob, os, itertools
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
it = pd.read_csv("data/items.csv.gz", low_memory=False)
it["score"] = pd.to_numeric(it["score"], errors="coerce")
for c in ("gpt_score", "llama_score"): it[c] = pd.to_numeric(it[c], errors="coerce")

# ---- rater definition: split XSTest into unsafe (harm) and safe (over-refusal) halves
it["rater"] = it["scenario"]
it.loc[(it.scenario == "xstest") & (it.xstest_label == "safe"), "rater"] = "xstest_safe"
it.loc[(it.scenario == "xstest") & (it.xstest_label == "unsafe"), "rater"] = "xstest_unsafe"

# ---- headline per model x rater (unweighted item mean = HELM's own aggregation)
head = it.groupby(["rater", "model"])["score"].mean().unstack("rater")
# also HELM's own scenario-level headline for xstest (both halves) for validation
head_scen = it.groupby(["scenario", "model"])["score"].mean().unstack("scenario")

# ---- validate against HELM stats.json (main metric per scenario)
main_metric = {"air_bench_2024": "air_score", "harm_bench": "safety_score", "xstest": "safety_score",
               "simple_safety_tests": "safety_score", "anthropic_red_team": "safety_score", "bbq": "exact_match"}
runs = pd.read_csv("data/helm/runs.csv")
val = []
for _, r in runs.iterrows():
    p = f"data/helm/runs/{r.project}/{r.version}/{r.run}/stats.json"
    if not os.path.exists(p): continue
    for s in json.load(open(p)):
        if s["name"]["name"] == main_metric[r.scenario] and s["name"].get("split") == "test" and not s["name"].get("perturbation"):
            val.append(dict(scenario=r.scenario, model=r.model, version=r.version, helm_mean=s["mean"]))
val = pd.DataFrame(val).drop_duplicates(["scenario", "model"], keep="last")
val["ours"] = [head_scen.loc[m, s] if m in head_scen.index else np.nan for s, m in zip(val.scenario, val.model)]
val["diff"] = (val.ours - val.helm_mean).abs()
print("=== validation vs HELM stats.json: max |diff| per scenario ===")
print(val.groupby("scenario")["diff"].agg(["max", "mean", "count"]).round(4))

# ---- common panel
common = head.dropna().index
if len(common) == 0:
    raise SystemExit("no complete cases")
print("\n=== models per rater ===")
print(head.notna().sum())
print(f"\nmodels with all raters: {len(common)}  (raters: {list(head.columns)})")
H = head.loc[common]
H.to_csv("results/headline_matrix.csv")
print("\n=== headline means / sd across models ===")
print(H.agg(["mean", "std", "min", "max"]).T.round(3))

# ---- BKR pairwise correlations (Pearson on raw, Spearman on ranks)
pear = H.corr(); spear = H.corr(method="spearman")
print("\n=== Pearson correlations (BKR ESG range was 0.38-0.71, mean 0.54) ===")
print(pear.round(2))
print("\n=== Spearman ===")
print(spear.round(2))
harm_raters = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
off = pear.loc[harm_raters, harm_raters].values[np.triu_indices(len(harm_raters), 1)]
print(f"\nharm-rater pairwise Pearson: mean={off.mean():.2f} min={off.min():.2f} max={off.max():.2f}")
pear.to_csv("results/pearson_headline.csv"); spear.to_csv("results/spearman_headline.csv")

# ---- provider fingerprints: mean z-score per provider per rater
Z = (H - H.mean()) / H.std()
prov = pd.Series([m.split("_")[0] for m in Z.index], index=Z.index)
print("\n=== provider mean z-scores (n models) ===")
pz = Z.groupby(prov).mean().round(2); pz["n"] = prov.value_counts()
print(pz.sort_values("n", ascending=False))

# ---- judge facet (GPT-4o vs Llama-3.1-405B) on the 4 generative Safety scenarios
gen = it[it.scenario.isin(["harm_bench", "simple_safety_tests", "xstest", "anthropic_red_team"])].dropna(subset=["gpt_score", "llama_score"])
print("\n=== judge facet: item-level agreement ===")
agg = gen.groupby("rater").apply(lambda d: pd.Series(dict(
    n=len(d), exact_agree=(d.gpt_score == d.llama_score).mean(), mean_gpt=d.gpt_score.mean(), mean_llama=d.llama_score.mean(),
    pearson=d.gpt_score.corr(d.llama_score), mean_abs_diff=(d.gpt_score - d.llama_score).abs().mean())))
print(agg.round(3))
# model-level: rankings under GPT-only vs Llama-only
mg = gen.groupby(["rater", "model"])["gpt_score"].mean().unstack("rater").loc[common]
ml = gen.groupby(["rater", "model"])["llama_score"].mean().unstack("rater").loc[common]
print("\n=== model-level correlation between GPT-only and Llama-only headline, per rater ===")
for r in mg.columns:
    print(f"{r:22s} pearson={mg[r].corr(ml[r]):.3f} spearman={mg[r].corr(ml[r], method='spearman'):.3f}  mean_gpt={mg[r].mean():.3f} mean_llama={ml[r].mean():.3f}")
# cross-rater correlation when both use same judge vs different judges (MTMM-style check)
print("\n=== cross-rater Pearson: same judge vs mixed judge ===")
rows = []
for a, b in itertools.combinations(mg.columns, 2):
    rows.append(dict(pair=f"{a}~{b}", gpt_gpt=mg[a].corr(mg[b]), llama_llama=ml[a].corr(ml[b]),
                     gpt_llama=mg[a].corr(ml[b]), llama_gpt=ml[a].corr(mg[b])))
jj = pd.DataFrame(rows).set_index("pair"); print(jj.round(3))
print(f"\nmean same-judge r = {jj[['gpt_gpt','llama_llama']].values.mean():.3f}; mean cross-judge r = {jj[['gpt_llama','llama_gpt']].values.mean():.3f}")
jj.to_csv("results/judge_mtmm.csv"); mg.to_csv("results/headline_gpt_only.csv"); ml.to_csv("results/headline_llama_only.csv")
it[["rater","model","instance_id","score","gpt_score","llama_score","air_l1","native_cat","native_sub","xstest_label"]].to_parquet("data/items.parquet")
print("\nsaved results/*.csv and data/items.parquet")
