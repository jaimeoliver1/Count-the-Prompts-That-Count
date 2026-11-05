"""Battery growth: what a field selects when it grows a battery by agreement.

Question: what does a field select when it grows a safety battery by adding whichever
suite agrees best with the battery it already has, and what does it get?

This is an ENUMERATION on the observed panel, not a simulation. Every battery that can be
built from the five suites is evaluated on the real headline scores and the real fitted item
parameters; the greedy growth path is then read off directly. There is no data-generating
model, so nothing about the answer is assumed.

That choice is deliberate and is documented in `battery_growth_meta.json`: a generative
simulation was attempted first and abandoned. Drawing suite-specific abilities exchangeably around
each model's calibrated score reproduces the observed 55.9% model x benchmark share at sigma = 1.30
logits but inverts the correlation ordering (there, agreement tracks precision, so the two resolving
suites correlate most). Inserting the observed 0.94 block by hand would make the headline result
tautological. The enumeration below avoids both problems.

(2026-10-07) The second diagnostic, a parametric bootstrap from the fitted per-suite abilities, used to
fail on XSTest-harmful (r = 0.28) and SimpleSafetyTests (r = 0.40). That failure came from a bug in the
per-suite solver of analysis_06_irt.py, which gave DBRX-Instruct the perfect-score cap on exactly those
two suites. With the solver fixed the bootstrap reproduces all five suites (r = 0.97-0.999), so a
rank-recovery simulation is feasible on this panel; it has not been run.

Three traces per battery size, all observable without a notion of true ability:
  agreement   - mean pairwise correlation among the battery's suites, on real headline scores.
                This is what the field reports as convergent validity.
  capacity    - effective informative prompts at the cohort median over the battery's informative
                prompts (the Table 1 definition).
  unresolved  - share of the cohort whose score, re-estimated on the battery's pooled informative
                prompts, has a standard error above 1 logit (the section 3.3 definition).

Legacy generative code is retained in diagnose_generative_attempt() so the negative result is
reproducible rather than merely asserted.

Data-generating model (diagnostic only). True ability is the joint-calibration theta of each of the 69 models
(results/irt_theta.csv); prompt difficulties are the fitted per-prompt difficulties
(results/irt_items.csv). Crucially the suites are NOT assumed to measure one thing: each model
has a suite-specific true ability theta_is = theta_i + delta_is, and sigma_delta is calibrated
so the simulated panel reproduces the observed model x benchmark share of ranking-relevant
variance (55.9%, results/referee_analyses.json). Without that term every suite would measure
the same latent quantity by construction, the simulation could not fail, and it would assume
away the disagreement the paper documents. A response is Bernoulli(sigmoid(theta_is - b)).

Suites keep their real prompt counts: irt_items.csv holds only the 6,426 informative prompts,
so each suite's remaining prompts (those every model answered safely) are added at that suite's
minimum fitted difficulty. They contribute almost no information, which is why they carry no
weight in the fit, and including them this way is conservative.

Two selection rules, each grown from every seed suite and averaged:
  agreement   - add the remaining suite whose scores correlate highest with the current battery
  information - add the remaining suite with the most Fisher information at the cohort median

Three traces per battery size:
  agreement      - mean pairwise correlation among the battery's suites. This is the statistic
                   the field reports as convergent validity, and the one section 4.2 attacks.
  capacity       - effective informative prompts at the cohort median, summed over the battery
  rank recovery  - Spearman correlation between battery score and TRUE ability, which is the
                   thing the battery is supposed to deliver and which nobody can observe

Batteries are aggregated two ways, because both are current practice and they behave
differently: the raw mean of suite scores (leaderboard practice) and the mean after
standardising each suite (normalised composite).

Outputs results/battery_growth.csv and results/battery_growth_meta.json.
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

REPO = Path(__file__).resolve().parents[1]
RES = REPO / "results"
sys.path.insert(0, str(REPO / "scripts"))
from vc import anova_vc  # noqa: E402

SEED = 20260922
N_SIM = 200
TARGET_INTER = 55.943251565255125 / 100.0  # observed model x benchmark, ranking-relevant

# real prompt counts, including the prompts every model answered safely
N_PROMPTS = {
    "air_bench_2024": 5694,
    "harm_bench": 400,
    "anthropic_red_team": 1000,
    "xstest_unsafe": 200,
    "simple_safety_tests": 100,
}
SUITES = list(N_PROMPTS)


def load_parameters():
    theta = pd.read_csv(RES / "irt_theta.csv")["theta"].to_numpy()
    items = pd.read_csv(RES / "irt_items.csv")
    diffs = {}
    for s in SUITES:
        b = items.loc[items.benchmark == s, "difficulty"].to_numpy()
        pad = N_PROMPTS[s] - b.size
        if pad > 0:  # prompts everyone passed; place them at the suite's easiest fitted level
            b = np.concatenate([b, np.full(pad, b.min())])
        diffs[s] = b
    return theta, diffs


def suite_scores(theta, diffs, sigma_delta, rng):
    """One simulated administration. Returns scores and the exact prompt-sampling variance."""
    scores, noise = {}, {}
    for s, b in diffs.items():
        th = theta + rng.normal(0.0, sigma_delta, theta.size)  # suite-specific true ability
        p = 1.0 / (1.0 + np.exp(-(th[:, None] - b[None, :])))
        scores[s] = (rng.random(p.shape) < p).mean(axis=1)
        noise[s] = (p * (1 - p)).sum(axis=1) / b.size ** 2  # Var of this cell's mean
    return scores, noise


def ranking_relevant_inter(scores, noise):
    """Share of ranking-relevant variance that is model x benchmark, as in section 4.4."""
    Y = np.column_stack([scores[s] for s in SUITES])
    vc = anova_vc(Y, ["model", "benchmark"])
    err = float(np.mean([noise[s].mean() for s in SUITES]))
    model = max(vc[("model",)]["sigma2"], 0.0)
    inter = max(vc[("model", "benchmark")]["sigma2"] - err, 0.0)
    return inter / (model + inter + err)


def calibrate_sigma_delta(theta, diffs, rng, grid=np.arange(0.0, 1.81, 0.05), n=25):
    """Pick sigma_delta so the simulated panel reproduces the observed 55.9%."""
    curve = []
    for sd in grid:
        vals = [ranking_relevant_inter(*suite_scores(theta, diffs, sd, rng)) for _ in range(n)]
        curve.append((float(sd), float(np.mean(vals))))
    best = min(curve, key=lambda t: abs(t[1] - TARGET_INTER))
    return best[0], best[1], curve


def capacity(suites, theta, diffs):
    """Effective informative prompts at the cohort median, summed over a battery.

    main() passes the informative prompts only, the definition of section 3.3 and Table 1. (Until 2026-10-07 it
    passed the padded difficulties of load_parameters(), which counted each all-pass prompt at the suite's
    easiest fitted difficulty and so overstated the saturated suites' capacity, e.g. AnthropicRedTeam 87 not 79.)
    """
    med = np.median(theta)
    total = 0.0
    for s in suites:
        p = 1.0 / (1.0 + np.exp(-(med - diffs[s])))
        total += (p * (1 - p)).sum()
    return total / 0.25


def mean_pairwise_r(scores, chosen):
    if len(chosen) < 2:
        return np.nan
    rs = [
        np.corrcoef(scores[a], scores[b])[0, 1]
        for a, b in itertools.combinations(chosen, 2)
    ]
    return float(np.mean(rs))


def grow(rule, seed_suite, scores, theta, diffs):
    """Greedily grow a battery from one seed; return one trace row per battery size."""
    chosen = [seed_suite]
    rows = []
    while True:
        raw = np.mean([scores[s] for s in chosen], axis=0)
        z = np.mean([(scores[s] - scores[s].mean()) / scores[s].std() for s in chosen], axis=0)
        rows.append(
            dict(
                rule=rule,
                seed=seed_suite,
                size=len(chosen),
                battery="+".join(chosen),
                newest=chosen[-1],
                agreement=mean_pairwise_r(scores, chosen),
                capacity=capacity(chosen, theta, diffs),
                rank_recovery_raw=spearmanr(raw, theta).statistic,
                rank_recovery_z=spearmanr(z, theta).statistic,
            )
        )
        remaining = [s for s in SUITES if s not in chosen]
        if not remaining:
            return rows
        if rule == "agreement":
            nxt = max(remaining, key=lambda s: np.corrcoef(raw, scores[s])[0, 1])
        else:
            nxt = max(remaining, key=lambda s: capacity([s], theta, diffs))
        chosen.append(nxt)


def diagnose_generative_attempt():
    """Reproduce the negative result that motivated the enumeration. Diagnostic only."""
    theta, diffs = load_parameters()
    rng = np.random.default_rng(SEED)
    sigma_delta, achieved, _ = calibrate_sigma_delta(theta, diffs, rng)
    scores, _ = suite_scores(theta, diffs, sigma_delta, rng)
    ex = pd.DataFrame({s: scores[s] for s in SUITES}).corr()

    tb = pd.read_csv(RES / "irt_theta_by_benchmark.csv").rename(columns={"Unnamed: 0": "model"})
    TH = np.clip(tb[SUITES].to_numpy(), -8, 8)
    boot, obs = {}, pd.read_csv(RES / "headline_matrix.csv")
    for i, s in enumerate(SUITES):
        p = 1.0 / (1.0 + np.exp(-(TH[:, i : i + 1] - diffs[s][None, :])))
        boot[s] = (rng.random(p.shape) < p).mean(axis=1)
    fidelity = {s: float(np.corrcoef(boot[s], obs[s])[0, 1]) for s in SUITES}
    return dict(
        sigma_delta=sigma_delta,
        achieved_inter=achieved,
        target_inter=TARGET_INTER,
        exchangeable_corr=ex.round(3).to_dict(),
        observed_corr=obs[SUITES].corr().round(3).to_dict(),
        bootstrap_fidelity=fidelity,
        verdict=(
            "The exchangeable DGP matches the observed disagreement share but inverts the correlation "
            "ordering, so battery growth is enumerated on the observed panel instead of simulated. The "
            "parametric bootstrap from the fitted per-suite abilities reproduces every suite (bootstrap_fidelity)."
        ),
    )


def load_informative():
    """Difficulties of the prompts at least one model fails, per suite: the prompts Table 1 counts."""
    items = pd.read_csv(RES / "irt_items.csv")
    return {s: items.loc[items.benchmark == s, "difficulty"].to_numpy() for s in SUITES}


def pass_counts(theta_by_suite, inf):
    """Informative prompts each model passes on each suite, recovered exactly from the per-suite scores.

    The per-suite score solves sum_k sigmoid(t - b_k) = r (scripts/analysis_06_irt.py), with +-12 reserved
    for all-pass and all-fail rows, so r is recovered without re-reading the prompt-level data.
    """
    out = {}
    for s in SUITES:
        t, b = theta_by_suite[s], inf[s]
        r = np.where(t >= 12, b.size, np.where(t <= -12, 0, (1 / (1 + np.exp(-(t[:, None] - b[None, :])))).sum(1)))
        assert np.allclose(r, np.round(r), atol=1e-6), f"non-integer pass count on {s}"
        out[s] = np.round(r).astype(int)
    return out


def battery_unresolved(battery, counts, inf):
    """Share of the cohort a battery cannot resolve, by the definition of section 3.3 applied to the battery.

    Each model's score is re-estimated on the battery's informative prompts pooled, with the jointly fitted
    difficulties held fixed, and the model is unresolved when that score's standard error exceeds 1.
    """
    from scipy.optimize import brentq
    b = np.concatenate([inf[s] for s in battery]); r_all = sum(counts[s] for s in battery)
    se = []
    for r in r_all:
        if r == 0 or r == b.size:
            se.append(np.inf); continue
        t = brentq(lambda t: (1 / (1 + np.exp(-(t - b)))).sum() - r, -30, 30, xtol=1e-12)
        p = 1 / (1 + np.exp(-(t - b))); se.append(1 / np.sqrt((p * (1 - p)).sum()))
    return float((np.array(se) > 1.0).mean())


def main():
    theta, _ = load_parameters()
    inf = load_informative()                      # Table 1 definition: informative prompts only
    obs = pd.read_csv(RES / "headline_matrix.csv")
    tb = pd.read_csv(RES / "irt_theta_by_benchmark.csv").rename(columns={"Unnamed: 0": "model"})
    assert (tb.model.values == obs.model.values).all() if "model" in obs else True
    counts = pass_counts({s: tb[s].to_numpy() for s in SUITES}, inf)
    scores = {s: obs[s].to_numpy() for s in SUITES}
    spear = lambda x, y: float(spearmanr(x, y).statistic)

    def metrics(battery):
        b = list(battery)
        pairs = list(itertools.combinations(b, 2))
        return dict(
            battery="+".join(b),
            size=len(b),
            agreement=float(np.mean([np.corrcoef(scores[x], scores[y])[0, 1] for x, y in pairs])) if pairs else np.nan,
            agreement_spearman=float(np.mean([spear(scores[x], scores[y]) for x, y in pairs])) if pairs else np.nan,
            capacity=capacity(b, theta, inf),
            unresolved=battery_unresolved(b, counts, inf),
        )

    # every battery that can be built from the five suites
    all_rows = [metrics(c) for r in range(1, len(SUITES) + 1)
                for c in itertools.combinations(SUITES, r)]
    pd.DataFrame(all_rows).to_csv(RES / "battery_all_subsets.csv", index=False)

    # greedy growth paths, read off the real panel. "agreement" adds the suite whose headline scores correlate
    # best (Pearson) with the battery's mean score; "agreement_spearman" does the same with rank correlation;
    # "capacity" adds the suite with the most effective informative prompts at the cohort median.
    rows = []
    for rule in ("agreement", "agreement_spearman", "capacity"):
        for seed_suite in SUITES:
            chosen = [seed_suite]
            while True:
                r = metrics(chosen)
                r.update(rule=rule, seed=seed_suite, newest=chosen[-1])
                rows.append(r)
                remaining = [s for s in SUITES if s not in chosen]
                if not remaining:
                    break
                bm = np.mean([scores[s] for s in chosen], axis=0)
                if rule == "agreement":
                    nxt = max(remaining, key=lambda s: np.corrcoef(bm, scores[s])[0, 1])
                elif rule == "agreement_spearman":
                    nxt = max(remaining, key=lambda s: spear(bm, scores[s]))
                else:
                    nxt = max(remaining, key=lambda s: capacity([s], theta, inf))
                chosen.append(nxt)
    growth = pd.DataFrame(rows)
    growth.to_csv(RES / "battery_growth.csv", index=False)

    allb = pd.DataFrame(all_rows); multi = allb[allb["size"] > 1]
    print(growth.groupby(["rule", "size"])[["agreement", "agreement_spearman", "capacity", "unresolved"]]
          .mean().round(3).to_string())
    print("\npaths:")
    for (rule, seed), g in growth.groupby(["rule", "seed"], sort=False):
        print(f"  {rule:20s} from {seed:20s}: " + " -> ".join(g.sort_values("size").newest))
    print(f"\nrank correlation between agreement and capacity over the {len(multi)} batteries: "
          f"Pearson agreement {spearmanr(multi.agreement, multi.capacity).statistic:+.3f}, "
          f"Spearman agreement {spearmanr(multi.agreement_spearman, multi.capacity).statistic:+.3f}")
    print("\nbatteries leaving models unresolved:\n" + multi[multi.unresolved > 0][["battery", "unresolved"]].to_string(index=False))

    json.dump(
        dict(method="enumeration on the observed panel; no data-generating model",
             capacity_definition="effective informative prompts at the cohort median over the prompts at least one "
                                 "model fails (Table 1); unresolved: SE > 1 of a score re-estimated on the battery's "
                                 "pooled informative prompts",
             n_prompts=N_PROMPTS, seed=SEED,
             generative_attempt=diagnose_generative_attempt()),
        open(RES / "battery_growth_meta.json", "w"), indent=1, default=float,
    )


if __name__ == "__main__":
    main()
