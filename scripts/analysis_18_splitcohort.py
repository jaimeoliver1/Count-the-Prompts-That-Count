"""Appendix D: does the capacity criterion depend on the cohort it is fitted on?

Folded into scripts/ on 2026-10-07 from the notebook code that wrote results/capacity_splitcohort.csv. Fifty times,
the 69 models are split at random into a calibration half (34) and an evaluation half (35). Prompt difficulties are
fitted on the calibration half alone (joint maximum likelihood), and the evaluation half is then scored against
them: effective informative prompts at the evaluation half's median, and the share of the evaluation half each
suite cannot resolve (standard error of the per-suite score above 1).

Change from the notebook version: per-suite scores use the bracketed root-finder of analysis_06_irt.py instead of
an undamped Newton iteration, which could stop at the +12 perfect-score cap for a weak model (see that script).
Run from the repo root. Writes results/capacity_splitcohort.csv and results/capacity_splitcohort.json.
"""
import pandas as pd
import numpy as np
import json
import time

R = ''

HARM = ["air_bench_2024", "harm_bench", "simple_safety_tests", "xstest_unsafe", "anthropic_red_team"]
LBL = {
    "air_bench_2024": "AIR-Bench",
    "harm_bench": "HarmBench",
    "simple_safety_tests": "SimpleSafetyTests",
    "xstest_unsafe": "XSTest-harmful",
    "anthropic_red_team": "AnthropicRedTeam"
}

it = pd.read_parquet(R + 'data/items.parquet')
it["score"] = pd.to_numeric(it["score"], errors="coerce")

models = sorted(set.intersection(*[set(it[it.rater == r].model.unique()) for r in it.rater.unique()]))
d = it[it.rater.isin(HARM) & it.model.isin(models)].copy()
d["y"] = (d.score >= 1.0).astype(int)
d["item"] = d.rater + "||" + d.instance_id.astype(str)
Y = d.pivot_table(index="model", columns="item", values="y", aggfunc="max").loc[models]
item_bench_all = d.drop_duplicates("item").set_index("item")["rater"].loc[Y.columns].to_numpy()
Yn = Y.to_numpy(float)
N, Kall = Yn.shape
print(N, Kall)


def rasch_jml(X, iters=400, tol=1e-7):
    th = np.zeros(X.shape[0])
    b = np.zeros(X.shape[1])
    rs, cs = X.sum(1), X.sum(0)
    for t in range(iters):
        P = 1 / (1 + np.exp(-(th[:, None] - b[None, :])))
        W = P * (1 - P)
        th = np.clip(th + (rs - P.sum(1)) / np.maximum(W.sum(1), 1e-9), -12, 12)
        P = 1 / (1 + np.exp(-(th[:, None] - b[None, :])))
        W = P * (1 - P)
        b_new = np.clip(b - (cs - P.sum(0)) / np.maximum(W.sum(0), 1e-9), -12, 12)
        b_new -= b_new.mean()
        if np.abs(b_new - b).max() < tol and t > 20:
            b = b_new
            break
        b = b_new
    return th * (X.shape[0] - 1) / X.shape[0], b


def theta_given_b(Xs, bs):
    """Per-suite score with difficulties fixed; +-12 only for all-pass or all-fail rows (see analysis_06_irt.py)."""
    from scipy.optimize import brentq
    n = bs.size
    f = lambda t, r: (1 / (1 + np.exp(-(t - bs)))).sum() - r
    return np.array([-12.0 if r == 0 else 12.0 if r == n else brentq(f, -30, 30, args=(r,), xtol=1e-12)
                     for r in Xs.sum(1)])


def capacity_from(b, bench, theta_eval):
    out = {}
    med = np.median(theta_eval)
    for bn in HARM:
        m = bench == bn
        P = 1 / (1 + np.exp(-(med - b[m])))
        out[bn] = float((P * (1 - P)).sum() / 0.25)
    return out


rng = np.random.default_rng(23)
rows = []
t0 = time.time()
for rep in range(50):
    perm = rng.permutation(N)
    A, B = perm[:N // 2], perm[N // 2:]
    XA = Yn[A]
    pA = XA.mean(0)
    keepA = (pA > 0) & (pA < 1)
    thA, bA = rasch_jml(XA[:, keepA])
    benchA = item_bench_all[keepA]
    thB = theta_given_b(Yn[B][:, keepA], bA)
    capB = capacity_from(bA, benchA, thB)
    unres = {}
    for bn in HARM:
        m = benchA == bn
        thBb = theta_given_b(Yn[B][:, keepA][:, m], bA[m])
        P = 1 / (1 + np.exp(-(thBb[:, None] - bA[m][None, :])))
        se = 1 / np.sqrt(np.maximum((P * (1 - P)).sum(1), 1e-12))
        unres[bn] = float((se > 1).mean())
    rows.append(dict(
        rep=rep,
        n_cal=len(A),
        n_eval=len(B),
        n_items_cal=int(keepA.sum()),
        **{f"eff_{bn}": capB[bn] for bn in HARM},
        **{f"unres_{bn}": unres[bn] for bn in HARM}
    ))
    if rep % 10 == 9:
        print(rep + 1, round(time.time() - t0, 1), 's')

sc = pd.DataFrame(rows)
sc.to_csv('results/capacity_splitcohort.csv', index=False)

summ = {}
for bn in HARM:
    e = sc[f"eff_{bn}"]
    u = sc[f"unres_{bn}"]
    summ[bn] = dict(
        eff_median=float(e.median()),
        eff_lo=float(e.quantile(.025)),
        eff_hi=float(e.quantile(.975)),
        unres_median=float(u.median()),
        unres_lo=float(u.quantile(.025)),
        unres_hi=float(u.quantile(.975))
    )

order_full = ["air_bench_2024", "harm_bench", "anthropic_red_team", "xstest_unsafe", "simple_safety_tests"]
same_order = np.mean([
    list(sc.loc[i, [f"eff_{b}" for b in HARM]].sort_values(ascending=False).index.str.replace('eff_', '')) == order_full
    for i in sc.index
])
flag_stable = np.mean([
    (sc.loc[i, "eff_anthropic_red_team"] < sc.loc[i, "eff_harm_bench"]) and
    (sc.loc[i, "eff_xstest_unsafe"] < sc.loc[i, "eff_harm_bench"]) and
    (sc.loc[i, "eff_simple_safety_tests"] < sc.loc[i, "eff_harm_bench"])
    for i in sc.index
])
summ["_meta"] = dict(reps=50, same_ordering_share=float(same_order), saturated_below_harmbench_share=float(flag_stable))

for bn in HARM:
    print(LBL[bn], {k: round(v, 3) for k, v in summ[bn].items()})
print(summ["_meta"])
json.dump(summ, open('results/capacity_splitcohort.json', 'w'), indent=1)
print('written: results/capacity_splitcohort.csv, results/capacity_splitcohort.json')
