"""Evaluate the tool-calling model with live tool execution.

python eval_agent.py --adapter runs/sft_tools/final --tag tools_r3 --n 1
Same 48 prompts as eval.py (24 held-out from data/val + 24 novel). Per episode:
finished (called finish), shapes, tool calls, error results, warnings seen,
whether the final slide is clean (no outstanding warnings), and CLIP score.
Resumable: finished batches are cached in eval/<tag>/episodes.jsonl.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent import PRE_ASSIST, Episode, run_episodes, save_episode  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def replay(prompt, text, stop, steps):
    """Rebuild an Episode (session state included) from its cached transcript."""
    e = Episode(prompt)
    for part in text.split(PRE_ASSIST)[1:]:
        if e.done:
            break
        e.feed(part.split("<|im_end|>")[0], 10 ** 6, 10 ** 12)
    e.text, e.stop_reason, e.steps, e.done = text, stop, steps, True
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="runs/sft_tools/final")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--n-val", type=int, default=24)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--data", default="data")
    ap.add_argument("--prompts-file", help="evaluate these prompts instead (split 'show')")
    a = ap.parse_args()
    out = os.path.join("eval", a.tag)
    os.makedirs(out, exist_ok=True)
    val = [json.loads(l) for l in open(os.path.join(a.data, "val.jsonl"))][: a.n_val]
    novel = [l.strip() for l in open(os.path.join(HERE, "prompts_novel.txt")) if l.strip()]
    items = [("val", r["prompt"]) for r in val] + [("novel", p) for p in novel]
    if a.prompts_file:
        items = [("show", l.strip()) for l in open(a.prompts_file) if l.strip()]
    flat = [(i, k) for i in range(len(items)) for k in range(a.n)]
    cache = os.path.join(out, "episodes.jsonl")
    done = {}
    if os.path.exists(cache):
        for l in open(cache):
            r = json.loads(l)
            done[(r["i"], r["k"])] = r
    todo = [ik for ik in flat if ik not in done]
    if todo:
        from generate import load_model
        tok, model = load_model(a.adapter)
        for b in range(0, len(todo), a.batch_size):
            chunk = todo[b:b + a.batch_size]
            res = run_episodes(tok, model, [items[i][1] for i, _ in chunk], n=1, temperature=a.temperature,
                               batch_size=a.batch_size, seed=1000 + b,
                               log=lambda m: print(m, flush=True))
            with open(cache, "a") as f:
                for (i, k), (e,) in zip(chunk, res):
                    r = {"i": i, "k": k, "text": e.text, "stop": e.stop_reason, "steps": e.steps}
                    done[(i, k)] = r
                    f.write(json.dumps(r) + "\n")
    recs, pptxs = [], []
    for i, k in flat:
        r = done[(i, k)]
        split, prompt = items[i]
        e = replay(prompt, r["text"], r["stop"], r["steps"])
        base = os.path.join(out, f"{i:03d}_{k}")
        pptxs.append(save_episode(e, base))
        log = e.sess.log
        reports = r["text"].count("warning: ")
        recs.append({"i": i, "k": k, "split": split, "prompt": prompt, "pptx": base + ".pptx",
                     "finished": r["stop"] == "finish", "stop": r["stop"], "steps": r["steps"],
                     "calls": len(log), "errors": sum(1 for _, _, x in log if str(x).startswith("error")),
                     "warnings_seen": reports, "final_warnings": len(e.sess.warnings()),
                     "n_shapes": e.sess.n_shapes(),
                     "fix_calls": sum(1 for n, _, x in log if n in ("move_shape", "delete_shape") and str(x).startswith("ok"))})
    from pptart.render import render_pngs
    pngs = dict(zip(pptxs, render_pngs(pptxs, out, width=640)))
    from clipscore import ClipScorer
    scores = ClipScorer().score([r["prompt"] for r in recs], [pngs.get(r["pptx"]) if r["n_shapes"] >= 1 else None for r in recs])
    for r, s in zip(recs, scores):
        r["clip"] = s
        r["png"] = pngs.get(r["pptx"])
        r["valid"] = bool(r["png"] and r["n_shapes"] >= 3 and r["final_warnings"] == 0)
    with open(os.path.join(out, "samples.jsonl"), "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    summary = {}
    for split in ("val", "novel", "show"):
        rs = [r for r in recs if r["split"] == split]
        if not rs:
            continue
        first = [r for r in rs if r["k"] == 0]
        by_i = {}
        for r in rs:
            by_i.setdefault(r["i"], []).append(r)
        best = [max(v, key=lambda r: r["clip"]) for v in by_i.values()]
        m = lambda key: sum(r[key] for r in rs) / len(rs)  # noqa: E731
        summary[split] = {
            "prompts": len(by_i), "samples": len(rs),
            "valid_rate": m("valid"), "finished_rate": m("finished"), "mean_shapes": m("n_shapes"),
            "mean_steps": m("steps"), "mean_calls": m("calls"),
            "error_call_rate": sum(r["errors"] for r in rs) / max(1, sum(r["calls"] for r in rs)),
            "episodes_with_warnings": sum(1 for r in rs if r["warnings_seen"]) / len(rs),
            "warned_and_clean_at_end": sum(1 for r in rs if r["warnings_seen"] and not r["final_warnings"])
                                       / max(1, sum(1 for r in rs if r["warnings_seen"])),
            "clip_first": sum(r["clip"] for r in first) / len(first),
            "clip_best_of_n": sum(r["clip"] for r in best) / len(best),
        }
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
