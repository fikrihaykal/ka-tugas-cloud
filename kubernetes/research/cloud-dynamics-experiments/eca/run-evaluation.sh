#!/bin/sh
# Evaluation of ECA-Scaler on both workloads (docs/tugas-2/rancangan-eca-scaler.md, Tabel 7):
# one control run, then ECA, its two ablations, HPA on every service and a static 1000m limit, REPS runs each.
# Progress per workload is in results/_plan*/PROGRESS.md; finished cells are skipped when the script is re-run.
#
#   sh eca/run-evaluation.sh [REPS]
set -eu
cd "$(dirname "$0")/.."
REPS=${1:-5}
VARIANTS=eca,eca-horizontal,eca-noverify,hpa-all,static-1000m
export PATH="$PWD/plan/bin:$PATH"
N=$(( 1 + 5 * REPS ))
for W in homepage full; do
  echo "=== $W: $N runs"
  python3 plan/run_plan.py --workload $W --phases e --e-variants control --reps 1 --planned $N
  python3 plan/run_plan.py --workload $W --phases e --e-variants $VARIANTS --reps "$REPS" --planned $N
done
echo "EVALUATION DONE"
