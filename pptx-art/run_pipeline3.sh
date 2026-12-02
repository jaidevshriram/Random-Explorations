#!/bin/bash
# After round-3 training: live tool-calling eval, then the showcase. Resumable; re-run after any interruption.
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
until [ -f runs/sft_tools/final/adapter_config.json ]; do sleep 60; done
while pgrep -f "train.py --data data_tools" >/dev/null; do sleep 20; done
[ -f eval/tools_r3/summary.json ] || python eval_agent.py --adapter runs/sft_tools/final --tag tools_r3 --n 1 >> eval_tools_r3.log 2>&1 || exit 1
echo R3_EVAL_DONE >> pipeline3.log
[ -f eval/tools_show/summary.json ] || python eval_agent.py --adapter runs/sft_tools/final --tag tools_show --n 3 --prompts-file prompts_showcase.txt >> eval_tools_show.log 2>&1 || exit 1
echo ALL_DONE >> pipeline3.log
