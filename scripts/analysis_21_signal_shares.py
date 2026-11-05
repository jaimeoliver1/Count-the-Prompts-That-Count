"""Shares of the variation in headline safety scores for the three designs that the main text compares
(section 4.3, signal_decomposition.png): all five suites, the four suites that store two judges with the
judge as a factor, and the two suites that still measure (AIR-Bench and HarmBench).

The five-suite and judge-design shares are read from results/variance_components.json (analysis_05) and
their intervals from results/variance_ci.json and results/variance_ci_judge.json. The pair is recomputed
with the estimator and the model resamples of analysis_15 (seed 23, 2,000 resamples), so its disagreement
interval reproduces results/pairwise_decomposition.csv and the other three terms gain intervals.
Run from the repo root. Writes results/signal_shares.json.
"""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); from vc import anova_vc

HARM = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
PAIR = ["air_bench_2024", "harm_bench"]
rng = np.random.default_rng(23)   # same seed and draw order as analysis_15
NB = 2000

H = pd.read_csv("results/headline_matrix.csv", index_col=0)
it = pd.read_parquet("data/items.parquet")
it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = list(H.index)
d = it[it.rater.isin(HARM) & it.model.isin(models)]
cell = d.groupby(["model", "rater"])["score"].agg(["mean", "var", "count"])
M = cell["mean"].unstack()[HARM].loc[models]
E = (cell["var"] / cell["count"]).unstack()[HARM].loc[models]


def shares(Msub, Esub):
    """Variance-component shares (%) for a balanced models x suites panel, prompt-sampling corrected
    (identical to analysis_15.shares)."""
    v = anova_vc(Msub.to_numpy(), ["model", "bench"])
    s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    err = float(np.asarray(Esub).mean())
    s["model x bench"] -= err
    tot = sum(max(z, 0) for z in s.values()) + err
    return dict(model=100 * max(s["model"], 0) / tot, bench=100 * max(s["bench"], 0) / tot,
                inter=100 * max(s["model x bench"], 0) / tot, item=100 * err / tot)


IDX = [rng.integers(0, len(models), len(models)) for _ in range(NB)]
pt = shares(M[PAIR], E[PAIR])
bs = [shares(M[PAIR].iloc[i], E[PAIR].iloc[i]) for i in IDX]
pair = {k: {"point": pt[k], "lo": float(np.percentile([b[k] for b in bs], 2.5)),
            "hi": float(np.percentile([b[k] for b in bs], 97.5))} for k in pt}

# cross-check against the stored per-pair decomposition
P = pd.read_csv("results/pairwise_decomposition.csv").set_index("pair").loc["air_bench_2024~harm_bench"]
for k in ("model", "bench", "inter", "item"):
    assert abs(P[k] - pt[k]) < 1e-9, (k, P[k], pt[k])
assert abs(P["inter_lo"] - pair["inter"]["lo"]) < 1e-9 and abs(P["inter_hi"] - pair["inter"]["hi"]) < 1e-9

VC = json.load(open("results/variance_components.json"))
A, eA = VC["A"], VC["A_err"]
tA = sum(A.values()) + eA
CA = json.load(open("results/variance_ci.json"))
five = {"model": CA["model"], "bench": CA["benchmark"], "inter": CA["interaction"], "item": CA["item"]}
for k, key in (("model", "model"), ("bench", "benchmark"), ("inter", "model x benchmark")):
    assert abs(100 * A[key] / tA - five[k]["point"]) < 1e-6, k
assert abs(100 * eA / tA - five["item"]["point"]) < 1e-6

C, eC = VC["C"], VC["C_err"]
tC = sum(C.values()) + eC
CJ = json.load(open("results/variance_ci_judge.json"))
judge_terms = ("judge", "model x judge", "benchmark x judge", "model x benchmark x judge")
judge = {"model": CJ["model"], "bench": CJ["benchmark"], "inter": CJ["interaction"], "judge": CJ["judge_all"],
         "item": {"point": 100 * eC / tC, "lo": None, "hi": None}}
assert abs(100 * C["model"] / tC - judge["model"]["point"]) < 1e-6
assert abs(100 * sum(C[t] for t in judge_terms) / tC - judge["judge"]["point"]) < 1e-6

out = {"five_suites": five, "four_suites_two_judges": judge, "air_bench_harm_bench": pair,
       "notes": "Shares (%) of the variance of headline scores (cell means), prompt-sampling error included in "
                "the total. Intervals: percentile bootstrap over model resamples (five suites 2,000; judge design "
                "1,500; pair 2,000). The judge design reports no interval for prompt sampling."}
json.dump(out, open("results/signal_shares.json", "w"), indent=1)
for name, dsg in out.items():
    if name != "notes":
        print(name, {k: round(v["point"], 2) for k, v in dsg.items()},
              {k: (round(v["lo"], 1), round(v["hi"], 1)) for k, v in dsg.items() if v["lo"] is not None})
