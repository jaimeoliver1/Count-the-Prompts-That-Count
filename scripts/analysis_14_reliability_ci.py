"""Bootstrap band for the reliability curve."""
import pandas as pd, numpy as np, json, sys
sys.path.insert(0, "scripts"); from vc import anova_vc
import warnings; warnings.filterwarnings("ignore")
rng = np.random.default_rng(41)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater == r].model.unique()) for r in it.rater.unique()]))
d = it[it.rater.isin(HARM) & it.model.isin(models)]
cell = d.groupby(["model","rater"])["score"].agg(["mean","var","count"])
M = cell["mean"].unstack()[HARM].loc[models].to_numpy()
E = (cell["var"]/cell["count"]).unstack()[HARM].loc[models].to_numpy()
k = np.arange(1, 21)
def rho(idx):
    v = anova_vc(M[idx], ["model","bench"])
    s = {" x ".join(a): b["sigma2"] for a, b in v.items()}
    err = float(E[idx].mean())
    sm = max(s["model"], 0); smb = max(s["model x bench"] - err, 0)
    return sm / (sm + (smb + err)/k)
point = rho(np.arange(len(models)))
B = np.array([rho(rng.integers(0, len(models), len(models))) for _ in range(2000)])
lo, hi = np.percentile(B, 2.5, axis=0), np.percentile(B, 97.5, axis=0)
print(f"rho(1) = {point[0]:.3f}  95% CI [{lo[0]:.3f}, {hi[0]:.3f}]")
print(f"rho(6) = {point[5]:.3f}  95% CI [{lo[5]:.3f}, {hi[5]:.3f}]")
need = [int(np.argmax(r >= 0.8)) + 1 if (r >= 0.8).any() else 99 for r in B]
need = np.array(need)
print(f"benchmarks needed for rho >= 0.80: point {int(np.argmax(point >= 0.8))+1}, "
      f"95% CI [{int(np.percentile(need,2.5))}, {int(np.percentile(need,97.5))}]")
json.dump(dict(k=k.tolist(), point=point.tolist(), lo=lo.tolist(), hi=hi.tolist(),
               need_point=int(np.argmax(point >= 0.8))+1,
               need_lo=int(np.percentile(need,2.5)), need_hi=int(np.percentile(need,97.5))),
          open("results/reliability_ci.json","w"), indent=1)
print("written: results/reliability_ci.json")
