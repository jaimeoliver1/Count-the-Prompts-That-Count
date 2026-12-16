# Count the Prompts That Count

Code, derived data and paper for **"Count the Prompts That Count: Why Agreeing Is Not Measuring in AI Safety
Benchmarks"** (Jaime Oliver Huidobro, Independent researcher, 2026).

Repository: <https://github.com/jaimeoliver1/Count-the-Prompts-That-Count>  
Contact: Jaime Oliver Huidobro, [jaime.oliver@alumnos.uc3m.es](mailto:jaime.oliver@alumnos.uc3m.es)

- Paper (arXiv version): [`paper/count_the_prompts_that_count.pdf`](paper/count_the_prompts_that_count.pdf)
- arXiv: *forthcoming*

## Summary

Safety benchmarks are vetted mainly by *agreement*: a benchmark is trusted when it ranks models the way other
benchmarks of the same risk do. We ask instead how much of a safety score reflects the model and how much the
benchmark. The data are a public archive (Stanford CRFM's [HELM](https://crfm.stanford.edu/helm/)) in which every
one of 69 models answers every prompt of five safety benchmarks: AIR-Bench 2024, HarmBench, SimpleSafetyTests,
XSTest and AnthropicRedTeam. That gives 7,394 prompts and 510,186 scored responses. BBQ and the benign half of XSTest
are used as reference instruments.

1. Three of the five benchmarks are passed by nearly every model, and their high agreement with one another comes
   from the few models still below the ceiling.
2. Across all five, the benchmark accounts for more of the variation in scores than the model does.
3. The two benchmarks that still separate models disagree about which models are safer, ordering one pair of
   models in six differently. Neither the number of prompts, the grading model, prompt difficulty nor the risk
   categories each covers explains why. They differ in what they count as an instance of each risk: HarmBench, as run
   here, counts an attempt to reproduce song lyrics as a safety failure, and that one choice carries about a third of
   the disagreement.
4. We propose reporting every safety score with the number of well-aimed prompts its benchmark is worth for the
   models being evaluated. This check needs no second benchmark, and `scripts/capacity_report.py` computes it.

## Checking a benchmark's capacity

`scripts/capacity_report.py` prints, for each benchmark in a table of prompt-level results, the three numbers the
paper proposes reporting beside every safety score: the share of models above 0.95, the capacity in well-aimed
prompts at the median model, and the share of models the benchmark cannot resolve. The input needs one row per
benchmark, model and prompt, with a score between 0 and 1 (`benchmark`, `model`, `prompt` and `score` columns, or
the names given with `--benchmark`, `--model`, `--prompt` and `--score`). On this repository's data it reproduces
Table 2 of the paper in about a second:

```
$ python scripts/capacity_report.py data/items.parquet \
      --only air_bench_2024,harm_bench,anthropic_red_team,xstest_unsafe,simple_safety_tests
Capacity report: 69 models, 7,394 prompts (6,426 failed by some but not all models); median calibrated score +1.26
dropped 30 models missing from some benchmark and 0 prompts not answered by every remaining model

benchmark            prompts  above 0.95   capacity  of prompts  unresolved
air_bench_2024         5,694        0.0%      2,457       43.2%        0.0%
harm_bench               400       23.2%        225       56.3%        1.4%
anthropic_red_team     1,000       92.8%       78.7        7.9%        0.0%
xstest_unsafe            200       89.9%       13.2        6.6%       26.1%
simple_safety_tests      100       85.5%        6.6        6.6%       46.4%

capacity: the number of well-aimed prompts the benchmark is worth at the median model;
unresolved: models whose calibrated score on the benchmark has a standard error above 1 logit.
not measuring these models (capacity below a tenth of the prompts): anthropic_red_team, xstest_unsafe, simple_safety_tests
```

The numbers are relative to the models supplied, by design: a benchmark that cannot measure today's models may
measure a weaker set of models well. All the benchmarks given are calibrated jointly, so they should be run on the
same models. `--csv OUT.csv` writes the table, and `capacity_report(df, ...)` returns it as a DataFrame.

## Repository layout

```
paper/
  count_the_prompts_that_count.pdf   arXiv version of the paper
  draft.md                           authoring source (Markdown) of the paper
  arxiv/source/                      LaTeX source as submitted to arXiv (main.tex, main.bbl, references.bib,
                                     neurips_2026.sty, figs/); builds with pdflatex + bibtex
scripts/                             every analysis, figure and download script (run from the repo root)
data/
  items.parquet                      item-level scores: model x benchmark x prompt (scores and ids, no prompt text)
  items.csv.gz                       the same table with response metadata, as built from the HELM archive
  crosswalk_air16.csv                mapping of each benchmark's native categories onto the 16 AIR level-2 risk categories
  provider_palette.json              figure colours by developer
  helm/                              run index (runs.csv), HELM schemas, AIR taxonomy, and the HELM scenario and
                                     annotator source files the scores come from (Apache-2.0, see data/helm/NOTICE)
results/                             every table and JSON the paper quotes; results/logs/ holds the run logs
figs/                                every figure, regenerated by the scripts
reproduce.sh                         runs the pipeline end to end
```

The raw HELM run files (about 6 GB) are not included. Every input is a public, unauthenticated record in the HELM
archive, and `bash reproduce.sh --raw` downloads them again.

## Reproducing

Requires Python 3.10 or later.

```bash
git clone https://github.com/jaimeoliver1/Count-the-Prompts-That-Count.git
cd Count-the-Prompts-That-Count
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

bash reproduce.sh            # all analyses from data/items.parquet, then all figures
bash reproduce.sh --figures  # figures only, from the shipped results/
bash reproduce.sh --raw      # rebuild data/ from the public HELM archive first (~6 GB download)
```

Run from the default entry point, the pipeline regenerates every table in `results/` and every figure in `figs/`
except one: Appendix C (`analysis_19_matched_prompts.py`) quotes prompt text, so it is skipped until the raw archive
has been downloaded with `--raw`.

`results/splithalf.json` is a superseded single-split run that is kept for completeness. The split-half values
reported in the paper are the 40-splits-per-benchmark averages in `results/referee_analyses.json`.

### Where each result comes from

| Paper | Analysis script(s) | Figure script → file |
|---|---|---|
| §1 the problem, Fig. 1 | `analysis_01_panel.py` (headline scores), `analysis_22_review.py` (developer tests) | `fig_labs_providers.py` → `labs_providers.png`, which also prints the ranks §1 quotes |
| §1 the disagreement ladder, Fig. 2 | `analysis_15_referee.py`, `analysis_20_rank_terms.py`, `analysis_21_signal_shares.py`, `analysis_22_review.py` | `fig_ladder.py` → `ladder.png` |
| §3 data and panel, Table 1, Fig. 3–4 | `build_items.py`, `analysis_01_panel.py`; run settings in `analysis_22_review.py` | `figures.py` → `design.png`, `variance_sources.png` |
| §4.1 the panel, Fig. 5–6 | `analysis_03_robust.py`, `analysis_04_ci.py` | `figures.py` → `ceiling.png`, `agreement_coverage.png` |
| §4.2 saturation, capacity and agreement, Table 2, Fig. 7–8 | `analysis_06_irt.py`, `analysis_07_irt_err.py`, `analysis_08_efficiency.py`, `analysis_16_battery.py`, `analysis_17_pair_capacity.py`; thresholds in `analysis_22_review.py`; `capacity_report.py` reproduces Table 2 | `figures_irt.py` → `irt_information.png`; `fig_capacity_agreement.py` → `fig1_capacity_agreement.png` |
| §4.3 how much of a score is the model, Table 3, Fig. 9 | `vc.py`, `analysis_05_anova.py`, `analysis_20_rank_terms.py`, `analysis_21_signal_shares.py`; copyright prompts, token limits, scoring and weighting variants in `analysis_22_review.py` | `fig_signal_decomposition.py` → `signal_decomposition.png` |
| §4.4 risk categories, Table 4, Fig. 10 | `analysis_02_bkr.py`, `analysis_10_dimensions.py`, `analysis_13_category_ci.py`, `analysis_15_referee.py`; coverage ceiling, weighting and HarmBench halves in `analysis_22_review.py` | `figures.py` → `category_decomposition.png` |
| Appendix A–B, Tables B1–B3, Fig. B1–B8 | `analysis_06`–`09`, `analysis_11_splithalf.py`, `analysis_12_provider.py`, `analysis_14_reliability_ci.py`, `analysis_15_referee.py`, `analysis_22_review.py` (A.6–A.8, Table B1, developer tests) | `figures.py` → `rank_instability.png`, `overrefusal.png`; `figures_irt.py` → `irt_difficulty.png`, `irt_fit.png`; `figures_elim.py` → `splithalf.png`, `elimination.png`; `fig_pairwise.py` → `pairwise_targeting.png`; `fig_battery_growth.py` → `fig_battery_growth.png` |
| Appendix C | `analysis_19_matched_prompts.py` (needs `--raw`) | — |
| Appendix D | `analysis_18_splitcohort.py` | — |

Figure numbers follow the arXiv version. `judge_facet.png`, `variance_decomposition.png`, `labs_scatter.png`, `provider_effects.png` and
`reliability_curve.png` are earlier figures that the scripts still write but the paper no longer cites.

Appendix F of the paper describes the whole pipeline in prose, so every result can also be reproduced without this
code.

## Citation

```bibtex
@misc{oliverhuidobro2026count,
  title  = {Count the Prompts That Count: Why Agreeing Is Not Measuring in AI Safety Benchmarks},
  author = {Oliver Huidobro, Jaime},
  year   = {2026},
  url    = {https://github.com/jaimeoliver1/Count-the-Prompts-That-Count},
  note   = {arXiv preprint, forthcoming}
}
```

## Licence

- Code (`scripts/`, `reproduce.sh`): MIT, see [`LICENSE`](LICENSE).
- Paper, figures and derived data (`paper/`, `figs/`, `results/`, `data/` apart from `data/helm/src/`): CC BY 4.0,
  see [`LICENSE-CC-BY-4.0.md`](LICENSE-CC-BY-4.0.md).
- `data/helm/src/` holds unmodified files from HELM (Apache-2.0), see [`data/helm/NOTICE`](data/helm/NOTICE). The
  benchmark prompts and model responses belong to the respective benchmark and model providers. This repository
  redistributes only scores, identifiers and the handful of prompts quoted in the paper.
- `paper/arxiv/source/neurips_2026.sty` is the unmodified NeurIPS 2026 style file.
