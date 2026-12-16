#!/usr/bin/env bash
# Reproduce the results/ tables and figs/ figures of
# "Count the Prompts That Count: Why Agreeing Is Not Measuring in AI Safety Benchmarks".
# Run from the repository root:
#   bash reproduce.sh            # analyses from the shipped data/items.parquet, then all figures
#   bash reproduce.sh --figures  # figures only, from the shipped results/
#   bash reproduce.sh --raw      # first rebuild data/ from the public HELM archive (~6 GB download)
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="scripts${PYTHONPATH:+:$PYTHONPATH}" MPLBACKEND=Agg
PY=${PYTHON:-python}
mkdir -p results/logs
run() { echo ">> $1"; "$PY" "scripts/$1" > "results/logs/${1%.py}.log" 2>&1 || { echo "FAILED: $1 (see results/logs/${1%.py}.log)"; exit 1; }; }

MODE=${1:-}
if [[ "$MODE" == "--raw" ]]; then
  run list_helm_runs.py        # enumerate runs in the public HELM bucket -> data/helm/runs.csv
  run download_helm.py         # per-run predictions, stats and specs -> data/helm/runs/
  run download_bbq_pis.py      # BBQ per-instance stats
  run build_items.py           # tidy item-level table -> data/items.csv.gz
  run analysis_01_panel.py     # panel, validation against HELM stats.json -> data/items.parquet
fi

if [[ "$MODE" != "--figures" ]]; then
  for s in analysis_02_bkr analysis_03_robust analysis_04_ci analysis_05_anova analysis_06_irt \
           analysis_07_irt_err analysis_08_efficiency analysis_09_robust_irt analysis_10_dimensions \
           analysis_11_splithalf analysis_12_provider analysis_13_category_ci analysis_14_reliability_ci \
           analysis_15_referee analysis_16_battery analysis_17_pair_capacity analysis_18_splitcohort; do
    run "$s.py"
  done
  if compgen -G "data/helm/instances/*" > /dev/null; then run analysis_19_matched_prompts.py
  else echo ">> analysis_19_matched_prompts.py skipped (needs prompt text: bash reproduce.sh --raw)"; fi
  run analysis_20_rank_terms.py
  run analysis_21_signal_shares.py
  run analysis_22_review.py      # review analyses of 2026-12-15 (token limits from results/ unless --raw)
fi

# Figures. The single-figure scripts must run after figures.py, which also writes an older variance figure.
for s in figures figures_irt figures_elim fig_variance fig_labs_providers fig_battery_growth fig_pairwise \
         fig_capacity_agreement fig_signal_decomposition fig_ladder; do
  run "$s.py"
done
echo "done: results/ and figs/ regenerated"
