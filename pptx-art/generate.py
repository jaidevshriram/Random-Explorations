"""Generate PowerPoint art from prompts with the fine-tuned model.

python generate.py --adapter runs/sft/final --out out/ "a fox under the northern lights" "synthwave sunset"
Options: --n 4 samples per prompt, --rerank picks the best sample by CLIP score.
Writes <out>/<slug>.pptx (+ .png render, + .art DSL source).
"""
import argparse
import os
import re
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, StoppingCriteria, StoppingCriteriaList

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pptart.dsl import compile_dsl, parse  # noqa: E402

BASE = "Qwen/Qwen3-0.6B"


def load_model(adapter=None, merge=True):
    tok = AutoTokenizer.from_pretrained(BASE)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
        if merge:
            model = model.merge_and_unload()
    model.eval()
    return tok, model


class RunawayLineStop(StoppingCriteria):
    """Stop a sequence whose current line exceeds max_chars (degenerate repetition
    inside one freeform path). Training data lines are <= 765 chars."""

    def __init__(self, tok, prompt_len, max_chars=800):
        self.tok, self.prompt_len, self.max_chars = tok, prompt_len, max_chars

    def __call__(self, input_ids, scores, **kw):
        out = []
        for row in input_ids:
            tail = self.tok.decode(row[max(self.prompt_len, len(row) - 400):], skip_special_tokens=True)
            cur = tail.rsplit("\n", 1)[-1]
            out.append(len(cur) > self.max_chars or (len(cur) >= len(tail) and len(row) - self.prompt_len > 400))
        return torch.tensor(out, dtype=torch.bool, device=input_ids.device)


def clean_output(s):
    """Drop a truncated last line (no newline after it and unparsable)."""
    from pptart.dsl import parse_line
    lines = s.split("\n")
    if lines:
        try:
            parse_line(lines[-1])
        except Exception:
            lines = lines[:-1]
    return "\n".join(l for l in lines if len(l) <= 800)


def chat(tok, prompt, system=None):
    msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)


@torch.no_grad()
def generate(tok, model, prompts, n=1, temperature=0.8, top_p=0.95, max_new_tokens=1700, system=None,
             batch_size=8, seed=0, cache=None):
    """Returns list (per prompt) of n DSL strings.

    cache: optional JSONL path; each finished batch is appended there and
    batches already in it are skipped, so an interrupted run resumes."""
    import json
    flat = [(i, p) for i, p in enumerate(prompts) for _ in range(n)]
    outs = [[] for _ in prompts]
    done = {}
    if cache and os.path.exists(cache):
        for line in open(cache):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            done[r["b"]] = r["outs"]
    for b in range(0, len(flat), batch_size):
        chunk = flat[b:b + batch_size]
        if b in done and len(done[b]) == len(chunk):
            for (i, _), s in zip(chunk, done[b]):
                outs[i].append(s)
            continue
        torch.manual_seed(seed + b)
        texts = [chat(tok, p, system) for _, p in chunk]
        enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False)
        gen = model.generate(**enc, do_sample=temperature > 0, temperature=temperature if temperature > 0 else None,
                             top_p=top_p if temperature > 0 else None, max_new_tokens=max_new_tokens,
                             pad_token_id=tok.pad_token_id, eos_token_id=tok.convert_tokens_to_ids("<|im_end|>"),
                             stopping_criteria=StoppingCriteriaList([RunawayLineStop(tok, enc["input_ids"].shape[1])]))
        batch_out = []
        for (i, _), g in zip(chunk, gen[:, enc["input_ids"].shape[1]:]):
            s = tok.decode(g, skip_special_tokens=True)
            s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
            outs[i].append(clean_output(s))
            batch_out.append(outs[i][-1])
        if cache:
            with open(cache, "a") as f:
                f.write(json.dumps({"b": b, "outs": batch_out}) + "\n")
    return outs


def slug(s, n=48):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="*")
    ap.add_argument("--file", help="text file with one prompt per line")
    ap.add_argument("--adapter", default="runs/sft/final")
    ap.add_argument("--out", default="out")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--rerank", action="store_true")
    ap.add_argument("--batch-size", type=int, default=8)
    a = ap.parse_args()
    prompts = list(a.prompts)
    if a.file:
        prompts += [l.strip() for l in open(a.file) if l.strip()]
    os.makedirs(a.out, exist_ok=True)
    tok, model = load_model(a.adapter)
    t = time.time()
    outs = generate(tok, model, prompts, n=a.n, temperature=a.temperature, batch_size=a.batch_size,
                    cache=os.path.join(a.out, "gen_cache.jsonl"))
    print(f"generated {len(prompts) * a.n} samples in {time.time() - t:.0f}s")
    from pptart.render import render_pngs
    for p, samples in zip(prompts, outs):
        paths = []
        for k, dsl in enumerate(samples):
            base = os.path.join(a.out, f"{slug(p)}_{k}")
            open(base + ".art", "w").write(dsl)
            compile_dsl(dsl, base + ".pptx")
            paths.append(base + ".pptx")
        pngs = render_pngs(paths, a.out)
        best = 0
        if a.rerank and len(samples) > 1:
            from clipscore import ClipScorer
            sc = ClipScorer().score([p] * len(pngs), pngs)
            best = max(range(len(sc)), key=lambda i: sc[i])
        print(f"{p!r}: best sample {best} -> {paths[best]}  ({len(parse(samples[best])[0])} shapes)")


if __name__ == "__main__":
    main()
