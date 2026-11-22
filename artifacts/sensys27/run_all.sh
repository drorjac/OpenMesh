#!/usr/bin/env bash
# Runs the notebooks headless. Figures and results tables go to figures/, the executed notebooks to
# figures/executed/. The two Zenodo records are downloaded by DOI into cache/ on the first run (about 640 MB).
#   ./run_all.sh                 # all four notebooks
#   ./run_all.sh 01_experiments  # one of them
set -euo pipefail
cd "$(dirname "$0")"
export MPLBACKEND=Agg
mkdir -p figures/executed
NBS=("${@:-01_experiments 02_openmesh_analysis 03_methods 04_storm_workflow}")
for nb in ${NBS[@]}; do
  echo "== ${nb}"
  start=$(date +%s)
  python -m nbconvert --to notebook --execute --ExecutePreprocessor.timeout=3600 \
    --output-dir figures/executed "${nb}.ipynb"
  echo "== ${nb}: $(( $(date +%s) - start )) s"
done
python - <<'EOF'
import pandas as pd, pathlib
for p in sorted(pathlib.Path("figures").glob("results_*.csv")):
    d = pd.read_csv(p)
    print(f"{p}: {len(d)} rows,", ", ".join(f"{k} {v}" for k, v in d.status.value_counts().items()))
EOF
