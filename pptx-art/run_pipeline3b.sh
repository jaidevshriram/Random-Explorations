#!/bin/bash
# Waits for the round-3 eval (started by run_pipeline3.sh), then runs the showcase prompts once each.
cd "$(dirname "$0")"
export MALLOC_ARENA_MAX=2
while pgrep -f "eval_agent.py --adapter runs/sft_tools/final --tag tools_r3" >/dev/null; do sleep 60; done
[ -f eval/tools_r3/summary.json ] || python eval_agent.py --adapter runs/sft_tools/final --tag tools_r3 --n 1 >> eval_tools_r3.log 2>&1 || exit 1
echo R3_EVAL_DONE >> pipeline3.log
[ -f eval/tools_show/summary.json ] || python eval_agent.py --adapter runs/sft_tools/final --tag tools_show --n 1 --batch-size 12 --prompts-file prompts_showcase.txt >> eval_tools_show.log 2>&1 || exit 1
echo ALL_DONE >> pipeline3.log
