"""Evaluate a model (base or fine-tuned) on held-out + novel prompts.

python eval.py --adapter runs/sft/final --tag sft --n 4
python eval.py --tag base --baseline          # base Qwen3-0.6B, DSL spec + example in the system prompt
python eval.py --tag reference                # renders of the ground-truth val DSL (upper reference)

Metrics per sample: parses cleanly, number of shapes, renders, CLIP score of
render vs prompt. Reports mean CLIP (first sample) and best-of-n CLIP.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pptart.dsl import compile_dsl, parse  # noqa: E402
from pptart.render import render_pngs  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

BASELINE_SYSTEM = open(os.path.join(HERE, "pptart", "dsl.py")).read().split('"""')[1] + """
Reply with ONLY DSL lines, no prose. Example for "a sun over the sea":
bg lin(90,#4a90d9,#d6eefc)
ell 480 200 60 60 fill=#fff3b0 glow=30,#ffd27f@60
rect 0 330 960 210 fill=lin(90,#2a6f97,#013a63)
rect 430 350 100 3 fill=#fff3b0@60
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--n", type=int, default=4)
    ap.add_argument("--n-val", type=int, default=24)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--data", default="data")
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--novel-only", action="store_true")
    ap.add_argument("--out", default="eval")
    a = ap.parse_args()
    out = os.path.join(a.out, a.tag)
    os.makedirs(out, exist_ok=True)
    val = [json.loads(l) for l in open(os.path.join(a.data, "val.jsonl"))][: a.n_val]
    novel = [l.strip() for l in open(os.path.join(HERE, "prompts_novel.txt")) if l.strip()]
    items = [("val", r["prompt"], r["dsl"]) for r in val] + [("novel", p, None) for p in novel]
    if a.novel_only:
        items = [it for it in items if it[0] == "novel"]

    if a.tag == "reference":
        samples = [[r[2]] if r[2] else [] for r in items]
    else:
        from generate import generate, load_model
        tok, model = load_model(a.adapter)
        system = BASELINE_SYSTEM if a.baseline else None
        samples = generate(tok, model, [p for _, p, _ in items], n=a.n, temperature=a.temperature, batch_size=a.batch_size,
                           system=system, max_new_tokens=1600,
                           cache=os.path.join(out, "gen_cache.jsonl"))

    recs, pptxs = [], []
    for i, ((split, prompt, _), ss) in enumerate(zip(items, samples)):
        for k, dsl in enumerate(ss):
            base = os.path.join(out, f"{i:03d}_{k}")
            shapes, errs = parse(dsl)
            nonbg = [s for s in shapes if s.kind != "bg"]
            try:
                compile_dsl(dsl, base + ".pptx")
                pptxs.append(base + ".pptx")
                compiled = True
            except Exception:
                compiled = False
            open(base + ".art", "w").write(dsl)
            recs.append({"i": i, "k": k, "split": split, "prompt": prompt, "n_shapes": len(nonbg),
                         "n_err_lines": len(errs), "compiled": compiled, "pptx": base + ".pptx"})
    pngs = dict(zip(pptxs, render_pngs(pptxs, out, width=640)))
    from clipscore import ClipScorer
    scorer = ClipScorer()
    for r in recs:
        r["png"] = pngs.get(r["pptx"])
        r["valid"] = bool(r["compiled"] and r["png"] and r["n_shapes"] >= 3 and r["n_err_lines"] == 0)
    scores = scorer.score([r["prompt"] for r in recs], [r["png"] if r["n_shapes"] >= 1 else None for r in recs])
    for r, s in zip(recs, scores):
        r["clip"] = s
    with open(os.path.join(out, "samples.jsonl"), "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")

    summary = {}
    for split in ("val", "novel"):
        rs = [r for r in recs if r["split"] == split]
        if not rs:
            continue
        first = [r for r in rs if r["k"] == 0]
        by_i = {}
        for r in rs:
            by_i.setdefault(r["i"], []).append(r)
        best = [max(v, key=lambda r: r["clip"]) for v in by_i.values()]
        summary[split] = {
            "prompts": len(by_i),
            "samples": len(rs),
            "valid_rate": sum(r["valid"] for r in rs) / len(rs),
            "mean_shapes": sum(r["n_shapes"] for r in rs) / len(rs),
            "clip_first": sum(r["clip"] for r in first) / len(first),
            "clip_mean_all": sum(r["clip"] for r in rs) / len(rs),
            "clip_best_of_n": sum(r["clip"] for r in best) / len(best),
        }
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
