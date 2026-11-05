"""The decisive test. Split each suite's items at random into two halves and treat the halves as
two separate 'benchmarks'. Compare the model x benchmark interaction BETWEEN real suites with the
model x half interaction WITHIN a single suite.

If between-suite disagreement is much larger, suites are genuinely different instruments.
If it is comparable, then 'which suite' adds nothing beyond 'a different random sample of prompts'.
"""
import pandas as pd, numpy as np, sys, json
sys.path.insert(0, "scripts"); from vc import anova_vc
import warnings; warnings.filterwarnings("ignore")
pd.set_option("display.width", 200)
HARM = ["air_bench_2024","harm_bench","simple_safety_tests","xstest_unsafe","anthropic_red_team"]
it = pd.read_parquet("data/items.parquet"); it["score"] = pd.to_numeric(it["score"], errors="coerce")
models = sorted(set.intersection(*[set(it[it.rater==r].model.unique()) for r in it.rater.unique()]))
d = it[it.rater.isin(HARM) & it.model.isin(models)].copy()

def interaction_share(M, err):
    v = anova_vc(M, ["model","bench"]); s = {" x ".join(k): val["sigma2"] for k, val in v.items()}
    s["model x bench"] = s["model x bench"] - err
    tot = sum(max(x, 0) for x in s.values()) + err
    return dict(model=100*max(s["model"],0)/tot, bench=100*max(s["bench"],0)/tot,
                inter=100*max(s["model x bench"],0)/tot)

rng = np.random.default_rng(17)
print("="*80)
print("WITHIN a suite: split its items into two random halves, treat them as two benchmarks")
print("="*80)
print(f"{'suite':22s}{'n halves':>9s}{'model%':>9s}{'bench%':>9s}{'interaction%':>14s}")
within = {}
for b in HARM:
    sub = d[d.rater == b]
    ids = sub.instance_id.unique()
    reps = []
    for _ in range(40):
        perm = rng.permutation(ids); h = {i: (0 if k < len(ids)//2 else 1) for k, i in enumerate(perm)}
        sub2 = sub.assign(half=sub.instance_id.map(h))
        M = sub2.pivot_table(index="model", columns="half", values="score", aggfunc="mean").loc[models].to_numpy()
        g = sub2.groupby(["model","half"])["score"]
        err = float((g.var(ddof=1)/g.count()).mean())
        reps.append(interaction_share(M, err))
    within[b] = {k: float(np.mean([r[k] for r in reps])) for k in reps[0]}
    print(f"{b:22s}{2:>9d}{within[b]['model']:8.1f}%{within[b]['bench']:8.1f}%{within[b]['inter']:13.1f}%")

print("\n" + "="*80)
print("BETWEEN suites: the real five-benchmark design, and every pair")
print("="*80)
M = d.pivot_table(index="model", columns="rater", values="score", aggfunc="mean").loc[models, HARM].to_numpy()
g = d.groupby(["model","rater"])["score"]; err = float((g.var(ddof=1)/g.count()).mean())
full = interaction_share(M, err)
print(f"{'all five suites':46s}{full['model']:8.1f}%{full['bench']:8.1f}%{full['inter']:13.1f}%")
import itertools
pairs = {}
for a, bb in itertools.combinations(HARM, 2):
    sub = d[d.rater.isin([a, bb])]
    Mp = sub.pivot_table(index="model", columns="rater", values="score", aggfunc="mean").loc[models, [a, bb]].to_numpy()
    gp = sub.groupby(["model","rater"])["score"]; ep = float((gp.var(ddof=1)/gp.count()).mean())
    pairs[(a, bb)] = interaction_share(Mp, ep)
    print(f"{a[:20]+' ~ '+bb[:20]:46s}{pairs[(a,bb)]['model']:8.1f}%{pairs[(a,bb)]['bench']:8.1f}%"
          f"{pairs[(a,bb)]['inter']:13.1f}%")

print("\n" + "="*80)
print("VERDICT")
print("="*80)
w = np.mean([v["inter"] for v in within.values()])
wr = np.mean([within[b]["inter"] for b in ["air_bench_2024","harm_bench"]])
pr = pairs[("air_bench_2024","harm_bench")]["inter"]
print(f"mean interaction from splitting ONE suite in half          : {w:5.1f}%")
print(f"  (unsaturated suites only)                                : {wr:5.1f}%")
print(f"interaction between the two unsaturated REAL suites        : {pr:5.1f}%")
print(f"interaction across all five real suites                    : {full['inter']:5.1f}%")
print(f"\nratio, real suites vs two halves of one suite (unsaturated): {pr/max(wr,1e-9):.1f}x")
json.dump(dict(within=within, between_all=full,
               between_pairs={f"{a}~{b}": v for (a, b), v in pairs.items()},
               mean_within=w, mean_within_unsat=wr, air_harm_between=pr),
          open("results/splithalf.json","w"), indent=1)
print("\nwritten: results/splithalf.json")
