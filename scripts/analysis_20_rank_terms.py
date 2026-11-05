"""Plain-language companions to the variance shares (sections 3.2, 4.5; Table 2). Added 2026-10-07.

1. Spread against crossing. The model x benchmark term absorbs two things: suites that reorder the models
   (crossing) and suites that stretch or compress the same ordering (spread). The spread part is the projection of
   each suite's double-centred scores onto the model main effect, i.e. a suite-specific slope on the model effect.
   Reported panel-wide and for each pair, on headline scores.
2. Disagreement in ranking terms. The share of the 2,346 pairs of models that two score vectors order differently,
   for the rungs of Table 2: two random halves of one suite (40 splits each), two category-disjoint halves of
   AIR-Bench (200 splits of its 16 categories into two sets of eight) and AIR-Bench against HarmBench. These counts
   include sampling noise, which the variance shares subtract, so the first rung is not zero.

Writes results/rank_terms.json. Run from the repo root.
"""
import json
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

S = ["air_bench_2024", "harm_bench", "anthropic_red_team", "xstest_unsafe", "simple_safety_tests"]
tb = pd.read_csv("results/irt_theta_by_benchmark.csv", index_col=0)
hm = pd.read_csv("results/headline_matrix.csv", index_col=0).loc[tb.index, S]
it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")

# ---- 1. spread against crossing --------------------------------------------------------------------------------
# One definition throughout (Mandel's bundle-of-lines split): the spread part of the model x benchmark term is the
# projection of each suite's double-centred scores onto the model main effect of the suites being decomposed.
# For a pair this is the component of the score difference along the score sum. "headline" uses headline scores as
# they are; "noise_corrected" subtracts the expected prompt-sampling contribution from both sums of squares, as the
# variance shares do.
cell = it[it.rater.isin(S) & it.model.isin(tb.index)].groupby(["model", "rater"])["score"].agg(["mean", "var", "count"])
M_ = cell["mean"].unstack().loc[tb.index, S]
E_ = (cell["var"] / cell["count"]).unstack().loc[tb.index, S]
assert np.allclose(M_.to_numpy(), hm.to_numpy(), atol=1e-6)


def spread_share(cols):
    H, e = M_[cols].to_numpy(), float(E_[cols].to_numpy().mean())
    I, J = H.shape
    Yc = H - H.mean(0, keepdims=True) - H.mean(1, keepdims=True) + H.mean()
    a = H.mean(1) - H.mean()
    sl = np.array([(Yc[:, j] @ a) / (a @ a) for j in range(J)])
    ss_spread, ss_int = sum(((sl[j] * a) ** 2).sum() for j in range(J)), (Yc ** 2).sum()
    return dict(headline=float(ss_spread / ss_int),
                noise_corrected=float((ss_spread - (J - 1) * e) / (ss_int - (I - 1) * (J - 1) * e)),
                relative_slope={c: float(1 + sl[j]) for j, c in enumerate(cols)})


panel = spread_share(S)
spread_out = dict(definition="projection of the double-centred scores onto the model main effect (Mandel)",
                  panel=panel, pairs={f"{x}~{y}": spread_share([x, y]) for x, y in combinations(S, 2)})


# ---- 2. ranking terms --------------------------------------------------------------------------------------------
def discordant(x, y):
    x, y = np.asarray(x), np.asarray(y); iu = np.triu_indices(len(x), 1)
    return float(((np.sign(x[:, None] - x[None, :]) * np.sign(y[:, None] - y[None, :]))[iu] < 0).mean())


models = tb.index
air = it[(it.rater == "air_bench_2024") & it.model.isin(models)]
A = air.pivot_table(index="model", columns="instance_id", values="score").loc[models]
cat = air.drop_duplicates("instance_id").set_index("instance_id")["air_l1"].astype(float).astype(int).loc[A.columns].to_numpy()
Hb = it[(it.rater == "harm_bench") & it.model.isin(models)].pivot_table(index="model", columns="instance_id", values="score").loc[models]
assert np.allclose(A.mean(1), hm.air_bench_2024, atol=1e-6) and np.allclose(Hb.mean(1), hm.harm_bench, atol=1e-6)
rng = np.random.default_rng(11)
An, Hn = A.to_numpy(), Hb.to_numpy()
h_air, h_hb, topic = [], [], []
for _ in range(40):
    m = rng.permutation(An.shape[1]) < An.shape[1] // 2; h_air.append(discordant(An[:, m].mean(1), An[:, ~m].mean(1)))
    m = rng.permutation(Hn.shape[1]) < Hn.shape[1] // 2; h_hb.append(discordant(Hn[:, m].mean(1), Hn[:, ~m].mean(1)))
for _ in range(200):
    m = np.isin(cat, rng.choice(np.unique(cat), 8, replace=False)); topic.append(discordant(An[:, m].mean(1), An[:, ~m].mean(1)))
gap = (hm.air_bench_2024.rank(ascending=False) - hm.harm_bench.rank(ascending=False)).abs()
rank_out = dict(model_pairs=int(len(models) * (len(models) - 1) // 2),
                random_halves_air_bench=float(np.mean(h_air)), random_halves_harm_bench=float(np.mean(h_hb)),
                category_disjoint_halves_air_bench=float(np.mean(topic)),
                category_disjoint_halves_air_bench_ci95=[float(np.percentile(topic, q)) for q in (2.5, 97.5)],
                air_bench_vs_harm_bench=discordant(hm.air_bench_2024, hm.harm_bench),
                median_rank_gap_air_bench_vs_harm_bench=float(gap.median()))
rank_out["category_disjoint_over_between_suite"] = rank_out["category_disjoint_halves_air_bench"] / rank_out["air_bench_vs_harm_bench"]

json.dump(dict(spread=spread_out, ranking_terms=rank_out), open("results/rank_terms.json", "w"), indent=1)
print(json.dumps(dict(panel={k: (round(v, 3) if isinstance(v, float) else {q: round(w, 2) for q, w in v.items()})
                             for k, v in spread_out["panel"].items()},
                      pairs={k: [round(v["headline"], 3), round(v["noise_corrected"], 3)] for k, v in spread_out["pairs"].items()},
                      **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in rank_out.items()}), indent=1))
