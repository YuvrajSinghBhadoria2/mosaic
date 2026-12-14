#!/bin/zsh
set -x
SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR/.."
python3 -u benchmarks/exp_j_mape.py > benchmarks/results/exp_j_run.log 2>&1
python3 -u benchmarks/exp_e_ssd.py > benchmarks/results/exp_e_run.log 2>&1
python3 -u benchmarks/exp_g2.py > benchmarks/results/exp_g2_run.log 2>&1
python3 -u benchmarks/exp_abc.py --exp B --reps 5 > benchmarks/results/exp_b_run.log 2>&1
python3 -u benchmarks/exp_abc.py --exp A --reps 5 > benchmarks/results/exp_a_run.log 2>&1
python3 -u benchmarks/exp_i_conc.py --reps 5 > benchmarks/results/exp_i_run.log 2>&1
python3 -u benchmarks/exp_abc.py --exp C --reps 5 > benchmarks/results/exp_c_run.log 2>&1
python3 -u benchmarks/exp_h2.py --trace low --reps 5 > benchmarks/results/exp_h2_low_run.log 2>&1
python3 -u benchmarks/exp_h2.py --trace shift --reps 5 > benchmarks/results/exp_h2_shift_run.log 2>&1
echo QUEUE_DONE
