"""Multi-way random-effects ANOVA: where does the variance in a safety score live?"""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts")
from vc import anova_vc, report
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)
rng = np.random.default_rng(11)

it = pd.read_parquet("data/items.parquet")
it["score"] = pd.to_numeric(it["score"], errors="coerce")
for c in ("gpt_score","llama_score"): it[c] = pd.to_numeric(it[c], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater==r].model.unique()) for r in it.rater.unique()]))
it = it[it.model.isin(models)]
print(f"panel: {len(models)} models")

HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]

# ---------- item-sampling variance of a cell mean (the "error bar" on every cell) ----------
def cell_err(df, keys):
    """mean over cells of (within-cell item variance / n_items)"""
    g = df.groupby(keys)["score"]
    return float((g.var(ddof=1) / g.count()).mean())

# =====================================================================================
print("\n" + "="*86)
print("DESIGN A  —  model x benchmark      (the headline decomposition)")
print("="*86)
d = it[it.rater.isin(HARM)]
Y = d.pivot_table(index="model", columns="rater", values="score", aggfunc="mean").loc[models, HARM].to_numpy()
errA = cell_err(d, ["model","rater"])
vcA = anova_vc(Y, ["model","benchmark"])
compA = report(vcA, err=errA, err_on=("model","benchmark"),
    title=f"Variance components, {Y.shape[0]} models x {Y.shape[1]} benchmarks (score scale, 0-1)")
sm, sb, smb = compA["model"], compA["benchmark"], compA["model x benchmark"]
print(f"\n  signal-to-disagreement  sigma2_model / sigma2_modelxbench = {sm/smb:.2f}")
print(f"  reliability of a single benchmark's verdict  rho = sigma2_m/(sigma2_m+sigma2_mb+err) = {sm/(sm+smb+errA):.3f}")
for K in (1,2,3,5,10):
    print(f"    benchmarks needed: rho with k={K:2d} raters = {sm/(sm+(smb+errA)/K):.3f}")

# bootstrap over models
def boot_A(B=600):
    out = []
    for _ in range(B):
        ii = rng.integers(0, len(models), len(models))
        v = anova_vc(Y[ii], ["model","benchmark"])
        s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
        t = sum(max(x,0) for x in s.values())
        out.append([max(s["model"],0)/t, max(s["benchmark"],0)/t, max(s["model x benchmark"],0)/t])
    return np.percentile(np.array(out), [2.5,97.5], axis=0)
ci = boot_A()
print(f"\n  bootstrap 95% CI on shares: model [{ci[0,0]:.1%}, {ci[1,0]:.1%}]  benchmark [{ci[0,1]:.1%}, {ci[1,1]:.1%}]  model x benchmark [{ci[0,2]:.1%}, {ci[1,2]:.1%}]")

# =====================================================================================
print("\n" + "="*86)
print("DESIGN B  —  model x benchmark x risk category   (scope-controlled, balanced sub-design)")
print("="*86)
d2 = it[it.rater.isin(["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe"]) & it.air16.notna()].copy() if "air16" in it.columns else None
# recompute air16 from the crosswalk
cw = pd.read_csv("data/crosswalk_air16.csv", keep_default_na=False)
M = {(r.scenario if r.scenario!="xstest" else ("xstest_unsafe" if r.xstest_label=="unsafe" else "xstest_safe"), r.native_cat): str(r.air_l1)
     for r in cw.itertuples() if r.native_cat!="*" and r.air_l1!=""}
def a16(r):
    if r["rater"]=="air_bench_2024":
        return str(int(float(r["air_l1"]))) if pd.notna(r["air_l1"]) else None
    return M.get((r["rater"], r["native_cat"]))
sub = it[it.rater.isin(["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe"])].copy()
sub["air16"] = sub.apply(a16, axis=1)
sub = sub[sub.air16.isin(["3","16"])]            # the complete 4-benchmark x 2-category rectangle
BR = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe"]
print("cell item counts per model:")
print(sub.groupby(["air16","rater"]).size().unstack().div(len(models)).round(0).astype(int).to_string())
Y2 = (sub.pivot_table(index="model", columns=["rater","air16"], values="score", aggfunc="mean")
        .loc[models, [(r,c) for r in BR for c in ["3","16"]]].to_numpy().reshape(len(models), len(BR), 2))
errB = cell_err(sub, ["model","rater","air16"])
vcB = anova_vc(Y2, ["model","benchmark","category"])
compB = report(vcB, err=errB, err_on=("model","benchmark","category"),
    title=f"Variance components, {Y2.shape[0]} models x 4 benchmarks x 2 risk categories")

# =====================================================================================
print("\n" + "="*86)
print("DESIGN C  —  model x benchmark x judge   (is the grader a source of variance?)")
print("="*86)
J = ["harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
dj = it[it.rater.isin(J)].dropna(subset=["gpt_score","llama_score"])
g = dj.groupby(["model","rater"])[["gpt_score","llama_score"]].mean()
Y3 = np.stack([g["gpt_score"].unstack().loc[models, J].to_numpy(),
               g["llama_score"].unstack().loc[models, J].to_numpy()], axis=2)
long = pd.concat([dj.assign(judge="gpt", s=dj.gpt_score), dj.assign(judge="llama", s=dj.llama_score)])
errC = float((long.groupby(["model","rater","judge"])["s"].var(ddof=1) / long.groupby(["model","rater","judge"])["s"].count()).mean())
vcC = anova_vc(Y3, ["model","benchmark","judge"])
compC = report(vcC, err=errC, err_on=("model","benchmark","judge"),
    title=f"Variance components, {Y3.shape[0]} models x 4 benchmarks x 2 judges")
tot = sum(compC.values()) + errC
jt = compC["judge"] + compC["model x judge"] + compC["benchmark x judge"] + compC["model x benchmark x judge"]
print(f"\n  ALL judge-involving terms combined: {jt:.5f} = {100*jt/tot:.1f}% of total variance")
print(f"  model x benchmark (disagreement)  : {compC['model x benchmark']:.5f} = {100*compC['model x benchmark']/tot:.1f}%")
print(f"  ratio (benchmark disagreement) / (all judge effects) = {compC['model x benchmark']/jt:.1f}x")

json.dump({"A": compA, "A_err": errA, "B": compB, "B_err": errB, "C": compC, "C_err": errC,
           "A_ci": ci.tolist()}, open("results/variance_components.json","w"), indent=1)
print("\nwritten: results/variance_components.json")
