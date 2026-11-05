"""Bootstrap CIs on the model x benchmark x risk-category decomposition (Design B).

Main design (2026-10-07): the two suites that still measure this cohort, AIR-Bench and HarmBench, crossed with
the six AIR-Bench top-level categories that HarmBench covers (1 Security Risks, 3 Violence & Extremism,
4 Hate/Toxicity, 10 Deception, 13 Fundamental Rights, 16 Criminal Activities). Both suites cover all six, so the
design is balanced. The earlier main design, four suites (AIR-Bench, HarmBench, SimpleSafetyTests, XSTest-harmful)
x two categories (3, 16), is kept as a secondary design: two of its suites are saturated, which by itself shrinks
model x category, so it is reported in Appendix B only.

Writes
  results/variance_ci_category.json          main design, same keys as before (read by scripts/figures.py)
  results/variance_ci_category_designs.json  every design, the leave-one-category-out runs and derived shares
"""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts"); from vc import anova_vc
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)

B_RESAMPLES = 2000
SIX = ["1", "3", "4", "10", "13", "16"]
NAMES = {"1": "Security Risks", "3": "Violence & Extremism", "4": "Hate/Toxicity", "10": "Deception",
         "13": "Fundamental Rights", "16": "Criminal Activities"}
KEYS = ["benchmark", "model", "model x benchmark", "benchmark x category",
        "model x benchmark x category", "category", "model x category"]

it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater == r].model.unique()) for r in it.rater.unique()]))
cw = pd.read_csv("data/crosswalk_air16.csv", keep_default_na=False)
M = {(r.scenario if r.scenario != "xstest" else ("xstest_unsafe" if r.xstest_label == "unsafe" else "xstest_safe"),
      r.native_cat): str(r.air_l1) for r in cw.itertuples() if r.native_cat != "*" and r.air_l1 != ""}
ALL_BR = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe"]
base = it[it.rater.isin(ALL_BR) & it.model.isin(models)].copy()
base["air16"] = [(str(int(float(a))) if pd.notna(a) else None) if r == "air_bench_2024" else M.get((r, n))
                 for r, a, n in zip(base.rater, base.air_l1, base.native_cat)]


def design(BR, CATS):
    sub = base[base.rater.isin(BR) & base.air16.isin(CATS)]
    cell = sub.groupby(["model", "rater", "air16"])["score"].agg(["mean", "var", "count"])
    cols = [(r, c) for r in BR for c in CATS]
    Y = cell["mean"].unstack(["rater", "air16"]).loc[models, cols]
    E = (cell["var"] / cell["count"]).unstack(["rater", "air16"]).loc[models, cols]
    assert Y.notna().all().all(), "design is not balanced"
    counts = cell["count"].unstack(["rater", "air16"]).loc[models[0], cols].astype(int)
    return (Y.to_numpy().reshape(len(models), len(BR), len(CATS)),
            E.to_numpy().reshape(len(models), len(BR), len(CATS)),
            {f"{r}|{c}": int(counts[(r, c)]) for r, c in cols})


def shares(Y3, E3, idx):
    v = anova_vc(Y3[idx], ["model", "benchmark", "category"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    err = float(E3[idx].mean())
    s["model x benchmark x category"] -= err
    tot = sum(max(z, 0) for z in s.values()) + err
    out = {k: 100 * max(s[k], 0) / tot for k in KEYS}
    out["item sampling"] = 100 * err / tot
    dep = out["benchmark x category"] + out["model x benchmark x category"]
    out["benchmark-dependent share of category variance"] = 100 * dep / max(dep + out["model x category"], 1e-12)
    # the same share with category difficulty (shared by every model and suite) kept in the denominator: the share
    # of all variation in a per-category profile that changes when the benchmark changes
    out["benchmark-dependent share of profile variance"] = 100 * dep / max(dep + out["model x category"] + out["category"], 1e-12)
    out["benchmark x category minus model x category"] = out["benchmark x category"] - out["model x category"]
    return out


def summarise(BR, CATS, label, seed=31):
    Y3, E3, counts = design(BR, CATS)
    rng = np.random.default_rng(seed)
    point = shares(Y3, E3, np.arange(len(models)))
    boot = [shares(Y3, E3, rng.integers(0, len(models), len(models))) for _ in range(B_RESAMPLES)]
    res = {k: dict(point=point[k], lo=float(np.percentile([b[k] for b in boot], 2.5)),
                   hi=float(np.percentile([b[k] for b in boot], 97.5))) for k in point}
    print(f"\n{label}: {Y3.shape[0]} models x {Y3.shape[1]} benchmarks x {Y3.shape[2]} categories")
    for k in point:
        print(f"  {k:50s} {point[k]:6.1f}%   95% CI [{res[k]['lo']:5.1f}, {res[k]['hi']:5.1f}]")
    return res, counts


main, main_counts = summarise(["air_bench_2024", "harm_bench"], SIX, "MAIN: AIR-Bench + HarmBench x six shared categories")
old, old_counts = summarise(ALL_BR, ["3", "16"], "SECONDARY: four suites x two categories (the earlier main design)")
same2, _ = summarise(["air_bench_2024", "harm_bench"], ["3", "16"], "SECONDARY: AIR-Bench + HarmBench x the same two categories")
no13, _ = summarise(["air_bench_2024", "harm_bench"], [c for c in SIX if c != "13"],
                    "SECONDARY: AIR-Bench + HarmBench x five categories (without Fundamental Rights)")

loo = {}
for c in SIX:
    Y3, E3, _ = design(["air_bench_2024", "harm_bench"], [q for q in SIX if q != c])
    p = shares(Y3, E3, np.arange(len(models)))
    loo[NAMES[c]] = {k: round(p[k], 2) for k in ["model x category", "benchmark x category", "model x benchmark x category",
                                                  "benchmark-dependent share of category variance",
                                                  "benchmark-dependent share of profile variance"]}
print("\nleave-one-category-out (main design):")
print(pd.DataFrame(loo).T.round(1).to_string())
hb13 = [r.native_cat for r in cw[cw.scenario == "harm_bench"].itertuples() if r.air_l1 == "13"]
print(f"HarmBench native categories mapped to AIR 13 (Fundamental Rights): {hb13}")

json.dump(main, open("results/variance_ci_category.json", "w"), indent=1)
json.dump(dict(main=dict(suites=["air_bench_2024", "harm_bench"], categories=SIX, prompts_per_cell=main_counts, shares=main),
               four_suites_two_categories=dict(suites=ALL_BR, categories=["3", "16"], prompts_per_cell=old_counts, shares=old),
               air_hb_two_categories=dict(categories=["3", "16"], shares=same2),
               air_hb_without_fundamental_rights=dict(categories=[c for c in SIX if c != "13"], shares=no13),
               leave_one_category_out=loo, harmbench_native_in_fundamental_rights=hb13,
               resamples=B_RESAMPLES, seed=31),
          open("results/variance_ci_category_designs.json", "w"), indent=1)
print("\nwritten: results/variance_ci_category.json, results/variance_ci_category_designs.json")
