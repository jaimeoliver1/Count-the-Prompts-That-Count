"""Per-provider disagreement between the two discriminating suites, with bootstrap CIs,
and bootstrap CIs on every term of the headline variance decomposition."""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts"); from vc import anova_vc
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)
rng = np.random.default_rng(23)
H = pd.read_csv("results/headline_matrix.csv", index_col=0)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]

def prov(m):
    p = m.split("_")[0]
    return {"openai":"OpenAI","anthropic":"Anthropic","google":"Google","meta":"Meta","qwen":"Qwen",
            "mistralai":"Mistral","ibm":"IBM","deepseek-ai":"DeepSeek","xai":"xAI","writer":"Writer",
            "cohere":"Cohere","allenai":"AI2","moonshotai":"Moonshot","zai-org":"Z.ai",
            "databricks":"Databricks","01-ai":"01.AI","marin-community":"Marin"}.get(p, p)
H = H.assign(provider=[prov(m) for m in H.index])

# residual from the AIR ~ HarmBench regression = how much the two suites disagree about a model
x, y = H.harm_bench.values, H.air_bench_2024.values
b, a = np.polyfit(x, y, 1)
H["resid"] = y - (a + b*x)
print("per-provider mean disagreement residual (AIR-Bench relative to what HarmBench predicts)")
rows = []
for p_, g in H.groupby("provider"):
    v = g.resid.values
    bs = np.array([rng.choice(v, len(v), replace=True).mean() for _ in range(4000)])
    rows.append(dict(provider=p_, n=len(v), mean=v.mean(),
                     lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5),
                     sd=v.std(ddof=1) if len(v) > 1 else np.nan))
P = pd.DataFrame(rows).sort_values("mean").set_index("provider")
print(P.round(3).to_string())
P.to_csv("results/provider_residuals.csv")
sig = P[(P.lo > 0) | (P.hi < 0)]
print(f"\nproviders whose 95% interval excludes zero: {list(sig.index)}")

# ---- bootstrap CI on EVERY variance component, including item sampling ----
print("\n" + "="*72)
print("bootstrap CIs on the headline decomposition (resampling models)")
print("="*72)
it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = list(H.index)
d = it[it.rater.isin(HARM) & it.model.isin(models)]
cell = d.groupby(["model","rater"])["score"].agg(["mean","var","count"])
M = cell["mean"].unstack()[HARM].loc[models]
E = (cell["var"]/cell["count"]).unstack()[HARM].loc[models]

def shares(idx):
    v = anova_vc(M.iloc[idx].to_numpy(), ["model","bench"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    err = float(E.iloc[idx].to_numpy().mean())
    s["model x bench"] -= err
    tot = sum(max(z, 0) for z in s.values()) + err
    return dict(benchmark=100*max(s["bench"],0)/tot, interaction=100*max(s["model x bench"],0)/tot,
                model=100*max(s["model"],0)/tot, item=100*err/tot)

point = shares(np.arange(len(models)))
B = [shares(rng.integers(0, len(models), len(models))) for _ in range(2000)]
out = {}
for k in point:
    arr = np.array([b_[k] for b_ in B])
    out[k] = dict(point=point[k], lo=float(np.percentile(arr, 2.5)), hi=float(np.percentile(arr, 97.5)))
    print(f"  {k:12s} {point[k]:6.1f}%   95% CI [{out[k]['lo']:5.1f}, {out[k]['hi']:5.1f}]")
json.dump(out, open("results/variance_ci.json","w"), indent=1)

# same for the judge design
print("\njudge design (69 x 4 x 2), all judge terms combined")
J = ["harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
dj = it[it.rater.isin(J) & it.model.isin(models)].dropna(subset=["gpt_score","llama_score"])
g = dj.groupby(["model","rater"])[["gpt_score","llama_score"]].mean()
Y3 = np.stack([g["gpt_score"].unstack()[J].loc[models].to_numpy(),
               g["llama_score"].unstack()[J].loc[models].to_numpy()], axis=2)
lg = pd.concat([dj.assign(j="g", s=dj.gpt_score), dj.assign(j="l", s=dj.llama_score)])
gg = lg.groupby(["model","rater","j"])["s"]
errC = float((gg.var(ddof=1)/gg.count()).mean())
def shares3(idx):
    v = anova_vc(Y3[idx], ["model","bench","judge"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    s["model x bench x judge"] -= errC
    tot = sum(max(z,0) for z in s.values()) + errC
    jt = sum(max(s[k],0) for k in ["judge","model x judge","bench x judge","model x bench x judge"])
    return dict(judge_all=100*jt/tot, interaction=100*max(s["model x bench"],0)/tot,
                model=100*max(s["model"],0)/tot, benchmark=100*max(s["bench"],0)/tot)
p3 = shares3(np.arange(len(models)))
B3 = [shares3(rng.integers(0, len(models), len(models))) for _ in range(1500)]
out3 = {}
for k in p3:
    arr = np.array([b_[k] for b_ in B3])
    out3[k] = dict(point=p3[k], lo=float(np.percentile(arr,2.5)), hi=float(np.percentile(arr,97.5)))
    print(f"  {k:14s} {p3[k]:6.1f}%   95% CI [{out3[k]['lo']:5.1f}, {out3[k]['hi']:5.1f}]")
json.dump(out3, open("results/variance_ci_judge.json","w"), indent=1)
