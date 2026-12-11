#!/usr/bin/env bash
# Usage: ./run_all.sh [fast]
#   fast : tests + R/R baselines + break-even + dt check + tables/CAD/viewer/calibration  (~2 min, single core)
#   (none): everything, including all blowdown sweeps and sensitivities                    (~15 min, single core)
set -euo pipefail
cd "$(dirname "$0")/results"; export PYTHONPATH=../src
python3 ../src/run_study.py --group tests
GRPS="rr"
[ "${1:-}" != "fast" ] && GRPS="rr rb0 rb1 rb2 rb3 rb4 rbalu sens1 sens2 sigma600 sigma750 sigma900"
for g in $GRPS; do python3 ../src/run_study.py --group "$g" | grep -E "done|FAIL" || true; done
if [ "${1:-}" != "fast" ]; then python3 ../src/breakeven.py; python3 ../src/verify_dt.py; fi
python3 ../src/make_outputs.py > /dev/null && mv -f fig_glom.png ../figures/
python3 ../src/export_cad.py > /dev/null
python3 ../src/build_cad.py
python3 ../src/make_viewer.py
python3 ../src/calibrate_electron.py | tee calibration_electron.txt
echo "done. Open cad/viewer.html in a browser; STEP files are in cad/."
