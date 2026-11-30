#!/bin/bash
# Auto-resuming training loop: train.py resumes from runs/sft/last after any crash/OOM.
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
until python train.py --data data --out runs/sft --epochs 1 --lr 2e-4 --accum 8 --rank 64 --save-every 20 --eval-every 100 --grad-ckpt >> runs_sft.log 2>&1; do
  echo "train.py exited with $?, restarting in 10s" >> runs_sft.log; sleep 10
done
