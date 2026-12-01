#!/bin/bash
# Post-training pipeline: round-2 eval -> showcase generation -> base-model eval.
# Idempotent and resumable: finished steps are skipped and generation resumes
# from per-batch caches, so just re-run it after an interruption.
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
[ -f eval/sft_r2/summary.json ] || python eval.py --adapter runs/sft3/final --tag sft_r2 --n 4 --batch-size 16 >> eval_sft_r2.log 2>&1 || exit 1
echo R2_DONE >> pipeline.log
ls out/showcase/*_0.png >/dev/null 2>&1 || python generate.py --adapter runs/sft3/final --file prompts_showcase.txt --n 4 --rerank \
  --batch-size 16 --out out/showcase >> gen_showcase.log 2>&1 || exit 1
echo SHOW_DONE >> pipeline.log
[ -f eval/base/summary.json ] || python eval.py --tag base --baseline --n 2 --batch-size 16 >> eval_base.log 2>&1 || exit 1
echo ALL_DONE >> pipeline.log
