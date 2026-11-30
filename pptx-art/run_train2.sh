#!/bin/bash
# Round 2: continue from the epoch-1 adapter on grouped-format data (local-frame characters + compositional scenes).
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
until python train.py --data data3 --out runs/sft3 --init-adapter runs/sft/final --epochs 1 --lr 1e-4 --accum 8 --rank 64 --warmup 8 --save-every 20 --eval-every 75 --grad-ckpt >> runs_sft3.log 2>&1; do
  echo "train.py exited with $?, restarting in 10s" >> runs_sft3.log; sleep 10
done
