#!/usr/bin/env bash
# Runs the notebooks headless. Figures and results tables go to figures/, the executed notebooks to
# figures/executed/. Default: the bundled samples in data/ (no download). SENSYS27_DATA=full: the complete Zenodo
# records by DOI into cache/ (about 635 MB, 5-15 min the first time).
#   ./run_all.sh                 # all three notebooks
#   ./run_all.sh 01_experiments  # one of them
set -euo pipefail
cd "$(dirname "$0")"
export MPLBACKEND=Agg
mkdir -p figures/executed
NBS=("${@:-01_experiments 02_openmesh_explorer 03_storm_workflow}")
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
    if p.stat().st_size > 0:
        print(f"{p}: {len(pd.read_csv(p))} values")
EOF
