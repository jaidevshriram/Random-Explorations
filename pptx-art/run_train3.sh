#!/bin/bash
# Round 3: step-by-step PowerPoint tool calling, continued from the round-2 adapter.
# Resumable: re-run after any interruption (train.py resumes from runs/sft_tools/last).
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
until python train.py --data data_tools --out runs/sft_tools --init-adapter runs/sft3/final --epochs 1 --lr 1.5e-4 --accum 8 --rank 64 --warmup 8 --save-every 10 --eval-every 40 --grad-ckpt >> runs_sft_tools.log 2>&1; do
  echo "train.py exited with $?, restarting in 10s" >> runs_sft_tools.log; sleep 10
done
