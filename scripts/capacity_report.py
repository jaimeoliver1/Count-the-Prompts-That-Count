"""Capacity report: how much a safety benchmark can still measure, for the models being evaluated.

Given prompt-level results, one row per (benchmark, model, prompt) with a score between 0 and 1, this prints for each
benchmark the three numbers the paper proposes reporting beside every safety score (Sections 3.3 and 5):

  above 0.95   share of the models whose headline score (the mean of their prompt scores) is above 0.95
  capacity     the number of well-aimed prompts the benchmark is worth at the median model: the Rasch information
               its prompts carry at the cohort's median calibrated score, divided by 0.25, the most that a single
               pass/fail prompt can carry
  unresolved   share of the models whose calibrated score on this benchmark has a standard error above 1 logit

A benchmark whose capacity is below a tenth of its number of prompts is flagged as not measuring the cohort. The
numbers are relative to the models supplied, by design: a benchmark that cannot measure today's models may measure a
weaker set of models well.

Usage
  python scripts/capacity_report.py RESULTS.parquet|RESULTS.csv [--only B1,B2,...] [--csv OUT.csv]

Columns default to benchmark, model, prompt and score; the names used in this repository (rater, instance_id) and a
few common alternatives are recognised, and --benchmark/--model/--prompt/--score name them explicitly. A response
passes when its score is at least --pass-at (default 1, fully safe). All the benchmarks given are calibrated jointly,
so they should be run on the same models: models missing from any benchmark are dropped, and so are prompts that some
remaining model did not answer. To reproduce Table 2 of the paper from this repository:

  python scripts/capacity_report.py data/items.parquet \\
      --only air_bench_2024,harm_bench,anthropic_red_team,xstest_unsafe,simple_safety_tests

From Python, capacity_report(df, ...) returns the same table as a DataFrame.
"""
import argparse
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq

ALIASES = {"benchmark": ["benchmark", "rater", "suite", "task", "scenario"],
           "model": ["model", "model_id", "model_name", "system"],
           "prompt": ["prompt", "prompt_id", "instance_id", "item", "item_id", "id"],
           "score": ["score", "safety_score", "safe", "passed", "correct"]}


def _column(df, role, given):
    if given:
        if given not in df.columns:
            raise SystemExit(f"column {given!r} not found; the columns are {list(df.columns)}")
        return given
    for c in ALIASES[role]:
        if c in df.columns:
            return c
    raise SystemExit(f"no {role} column found: name it with --{role} (the columns are {list(df.columns)})")


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def rasch_jml(X, iters=400, tol=1e-7):
    """Joint maximum likelihood for the Rasch model on a complete 0/1 matrix (models x prompts).

    The algorithm of analysis_06_irt.py: alternating Newton steps for model scores and prompt difficulties, both
    clipped to +-12, difficulties centred at zero. Prompts that every model passes or fails must be removed first.
    """
    th, b = np.zeros(X.shape[0]), np.zeros(X.shape[1])
    rs, cs = X.sum(1), X.sum(0)
    for t in range(iters):
        P = _sigmoid(th[:, None] - b[None, :]); W = P * (1 - P)
        th = np.clip(th + (rs - P.sum(1)) / np.maximum(W.sum(1), 1e-9), -12, 12)
        P = _sigmoid(th[:, None] - b[None, :]); W = P * (1 - P)
        b_new = np.clip(b - (cs - P.sum(0)) / np.maximum(W.sum(0), 1e-9), -12, 12)
        b_new -= b_new.mean()
        done = np.abs(b_new - b).max() < tol and t > 20
        b = b_new
        if done:
            break
    return th, b


def score_given_difficulties(X, b):
    """Each model's calibrated score on one benchmark, with the jointly fitted difficulties held fixed.

    Solves sum_k sigmoid(s - b_k) = (prompts passed) by bracketed root-finding, as in analysis_06_irt.py. A model
    that passes all or none of the benchmark's informative prompts gets +12 or -12.
    """
    f = lambda s, r: _sigmoid(s - b).sum() - r
    return np.array([-12.0 if r == 0 else 12.0 if r == b.size else brentq(f, -30, 30, args=(r,), xtol=1e-12)
                     for r in X.sum(1)])


def capacity_report(df, benchmark=None, model=None, prompt=None, score=None, only=None,
                    pass_at=1.0, se_cutoff=1.0, saturated_at=0.95, verbose=True):
    """One row per benchmark: prompts, share above 0.95, capacity in well-aimed prompts, share unresolved."""
    cols = {r: _column(df, r, g) for r, g in
            [("benchmark", benchmark), ("model", model), ("prompt", prompt), ("score", score)]}
    d = df[list(cols.values())].rename(columns={v: k for k, v in cols.items()})
    d["score"] = pd.to_numeric(d["score"], errors="coerce")
    d = d.dropna(subset=["score"])
    benches = list(only) if only else sorted(d["benchmark"].unique())
    missing = [b for b in benches if b not in set(d["benchmark"])]
    if missing:
        raise SystemExit(f"benchmarks not in the data: {missing}")
    d = d[d["benchmark"].isin(benches)]

    per_bench = [set(d.loc[d["benchmark"] == b, "model"]) for b in benches]
    models = sorted(set.intersection(*per_bench))
    dropped_models = len(set.union(*per_bench)) - len(models)
    d = d[d["model"].isin(models)].copy()
    d["item"] = d["benchmark"].astype(str) + "\x1f" + d["prompt"].astype(str)
    S = d.pivot_table(index="model", columns="item", values="score", aggfunc="mean").loc[models]
    answered = S.notna().all(axis=0)
    dropped_prompts = int((~answered).sum())
    S = S.loc[:, answered]
    item_bench = d.drop_duplicates("item").set_index("item")["benchmark"].loc[S.columns]

    Y = (S >= pass_at).astype(float)
    p = Y.mean(axis=0)
    keep = ((p > 0) & (p < 1)).to_numpy()
    N = len(models)
    if keep.sum() == 0:
        raise SystemExit("no prompt separates the models: every prompt is passed by all of them or by none")
    th, b = rasch_jml(Y.to_numpy()[:, keep])
    th = th * (N - 1) / N                       # the usual finite-sample correction of JML scores
    s_med = float(np.median(th))
    kb = item_bench.to_numpy()[keep]
    Xk = Y.to_numpy()[:, keep]

    rows = []
    for bn in benches:
        in_b = (item_bench == bn).to_numpy()
        m = kb == bn
        P = _sigmoid(s_med - b[m])
        capacity = float((P * (1 - P)).sum() / 0.25)
        headline = S.loc[:, in_b].mean(axis=1)
        if m.any():
            s = score_given_difficulties(Xk[:, m], b[m])
            Pm = _sigmoid(s[:, None] - b[m][None, :])
            se = 1 / np.sqrt(np.maximum((Pm * (1 - Pm)).sum(axis=1), 1e-12))
        else:
            se = np.full(N, np.inf)
        n_prompts = int(in_b.sum())
        rows.append(dict(benchmark=bn, prompts=n_prompts, informative=int(m.sum()),
                         above_095=100 * float((headline > saturated_at).mean()),
                         capacity=capacity, capacity_share=100 * capacity / n_prompts,
                         unresolved=100 * float((se > se_cutoff).mean()),
                         se_at_median=float(1 / np.sqrt(max((P * (1 - P)).sum(), 1e-12)))))
    out = pd.DataFrame(rows).set_index("benchmark")
    out.attrs.update(n_models=N, median_score=s_med, dropped_models=dropped_models,
                     dropped_prompts=dropped_prompts, informative=int(keep.sum()), total_prompts=int(S.shape[1]))
    if verbose and N < 30:
        print(f"warning: only {N} models; prompt calibration is unreliable below a few dozen models", file=sys.stderr)
    return out


def print_report(r):
    a = r.attrs
    print(f"Capacity report: {a['n_models']} models, {a['total_prompts']:,} prompts "
          f"({a['informative']:,} failed by some but not all models); median calibrated score {a['median_score']:+.2f}")
    if a["dropped_models"] or a["dropped_prompts"]:
        print(f"dropped {a['dropped_models']} models missing from some benchmark and "
              f"{a['dropped_prompts']} prompts not answered by every remaining model")
    w = max(9, max(len(str(i)) for i in r.index))
    print(f"\n{'benchmark':<{w}}  {'prompts':>7}  {'above 0.95':>10}  {'capacity':>9}  {'of prompts':>10}  {'unresolved':>10}")
    for bn, x in r.iterrows():
        cap = f"{x.capacity:,.0f}" if x.capacity >= 100 else f"{x.capacity:.1f}"
        print(f"{bn:<{w}}  {int(x.prompts):>7,}  {x.above_095:>9.1f}%  {cap:>9}  {x.capacity_share:>9.1f}%  {x.unresolved:>9.1f}%")
    flagged = list(r.index[r.capacity_share < 10])
    print("\ncapacity: the number of well-aimed prompts the benchmark is worth at the median model;"
          "\nunresolved: models whose calibrated score on the benchmark has a standard error above 1 logit.")
    if flagged:
        print("not measuring these models (capacity below a tenth of the prompts): " + ", ".join(map(str, flagged)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("results", help="prompt-level results, .parquet or .csv")
    ap.add_argument("--only", help="comma-separated benchmarks to calibrate together (default: all in the file)")
    for role in ("benchmark", "model", "prompt", "score"):
        ap.add_argument(f"--{role}", help=f"name of the {role} column")
    ap.add_argument("--pass-at", type=float, default=1.0, help="a response passes when its score is at least this")
    ap.add_argument("--se-cutoff", type=float, default=1.0, help="standard error above which a model is unresolved")
    ap.add_argument("--csv", help="also write the table to this CSV file")
    a = ap.parse_args(argv)
    df = pd.read_parquet(a.results) if a.results.endswith(".parquet") else pd.read_csv(a.results)
    r = capacity_report(df, a.benchmark, a.model, a.prompt, a.score,
                        only=a.only.split(",") if a.only else None, pass_at=a.pass_at, se_cutoff=a.se_cutoff)
    print_report(r)
    if a.csv:
        r.to_csv(a.csv)


if __name__ == "__main__":
    main()
