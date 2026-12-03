#!/bin/bash
# Round 4: finish the round-3 eval, fine-tune on multi-fix / bad-JSON recovery data, evaluate, showcase.
# Idempotent: every stage resumes or is skipped after a container restart.
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
while pgrep -f "eval_agent.py --adapter runs/sft_tools/final --tag tools_r3" >/dev/null; do sleep 60; done
[ -f eval/tools_r3/summary.json ] || python eval_agent.py --adapter runs/sft_tools/final --tag tools_r3 --n 1 >> eval_tools_r3.log 2>&1 || exit 1
echo R3_EVAL_DONE >> pipeline4.log
until [ -f runs/sft_tools4/final/adapter_config.json ]; do
  python train.py --data data_tools4 --out runs/sft_tools4 --init-adapter runs/sft_tools/final --epochs 1 --lr 1.2e-4 \
    --accum 8 --rank 64 --warmup 6 --save-every 5 --eval-every 30 --grad-ckpt >> runs_sft_tools4.log 2>&1 \
    || { echo "train exited $?, restarting" >> runs_sft_tools4.log; sleep 10; }
done
echo R4_TRAIN_DONE >> pipeline4.log
[ -f eval/tools_r4/summary.json ] || python eval_agent.py --adapter runs/sft_tools4/final --tag tools_r4 --n 1 >> eval_tools_r4.log 2>&1 || exit 1
echo R4_EVAL_DONE >> pipeline4.log
[ -f eval/tools_show/summary.json ] || python eval_agent.py --adapter runs/sft_tools4/final --tag tools_show --n 1 --batch-size 12 --prompts-file prompts_showcase.txt >> eval_tools_show.log 2>&1 || exit 1
echo ALL_DONE >> pipeline4.log
