#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

MODE="${1:-full}"
PYTHON_BIN="${PYTHON:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

echo "==> Running in mode: $MODE (using $PYTHON_BIN)"

if [ "$MODE" = "fast" ]; then
  echo "==> [1/6] Running unit tests & R/R baselines..."
  "$PYTHON_BIN" src/run_study.py --fast

  echo "==> [2/6] Running Electron ascent calibration check..."
  "$PYTHON_BIN" src/calibrate_electron.py

  echo "==> [3/6] Regenerating tables and GLOM figure..."
  "$PYTHON_BIN" src/make_outputs.py

  echo "==> [4/6] Exporting CAD dimension sheet..."
  "$PYTHON_BIN" src/export_cad.py

  echo "==> [5/6] Building 3D CAD STEP/STL assemblies..."
  "$PYTHON_BIN" src/build_cad.py

  echo "==> [6/6] Building offline WebGL viewer & rendering static CAD PNGs..."
  "$PYTHON_BIN" src/make_viewer.py
  "$PYTHON_BIN" src/render_cad_figures.py
else
  echo "==> [1/8] Running full trade-study sweeps & sensitivity matrix..."
  "$PYTHON_BIN" src/run_study.py

  echo "==> [2/8] Running feed-system breakeven multiplier sweep..."
  "$PYTHON_BIN" src/breakeven.py

  echo "==> [3/8] Running time-step convergence check..."
  "$PYTHON_BIN" src/verify_dt.py

  echo "==> [4/8] Running Electron ascent calibration check..."
  "$PYTHON_BIN" src/calibrate_electron.py

  echo "==> [5/8] Regenerating tables and GLOM figure..."
  "$PYTHON_BIN" src/make_outputs.py

  echo "==> [6/8] Exporting CAD dimension sheet..."
  "$PYTHON_BIN" src/export_cad.py

  echo "==> [7/8] Building 3D CAD STEP/STL assemblies..."
  "$PYTHON_BIN" src/build_cad.py

  echo "==> [8/8] Building offline WebGL viewer & rendering static CAD PNGs..."
  "$PYTHON_BIN" src/make_viewer.py
  "$PYTHON_BIN" src/render_cad_figures.py
fi

echo "==> Done. Updated outputs in results/, cad/, and figures/."
