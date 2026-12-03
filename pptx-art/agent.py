"""Draw in PowerPoint step by step: the model calls tools, reads the report, continues.

python agent.py --adapter runs/sft_tools/final --out out/agent "a fox under the northern lights"
Options: --n samples per prompt, --rerank keeps the best by CLIP score.
Writes per sample: <slug>_<k>.pptx (the slide), .png (render), .txt (the full
tool-calling transcript) and .bas (a VBA macro that replays the calls in PowerPoint).
"""
import argparse
import json
import os
import re
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate import load_model, slug  # noqa: E402
from pptart.tools import SYSTEM, Session, parse_calls, run_turn  # noqa: E402

PRE_ASSIST = "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def start_text(prompt):
    return f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n"


class Episode:
    def __init__(self, prompt):
        self.prompt = prompt
        self.text = start_text(prompt)
        self.sess = Session()
        self.steps = 0
        self.done = False
        self.stop_reason = None

    def feed(self, turn, max_steps, max_ctx_chars):
        """Apply one generated assistant turn."""
        self.steps += 1
        self.text += PRE_ASSIST + turn + "<|im_end|>\n"
        if not parse_calls(turn):
            self.done, self.stop_reason = True, "no tool call"
            return
        report = run_turn(self.sess, turn)
        if self.sess.done:
            self.done, self.stop_reason = True, "finish"
            return
        self.text += f"<|im_start|>user\n{report}<|im_end|>\n"
        if self.steps >= max_steps:
            self.done, self.stop_reason = True, "max steps"
        elif len(self.text) > max_ctx_chars:
            self.done, self.stop_reason = True, "context limit"


def replay(prompt, text, stop, steps, done=True):
    """Rebuild an Episode (session state included) from its transcript."""
    e = Episode(prompt)
    for part in text.split(PRE_ASSIST)[1:]:
        if e.done:
            break
        e.feed(part.split("<|im_end|>")[0], 10 ** 6, 10 ** 12)
    e.text, e.stop_reason, e.steps, e.done = text, stop, steps, done
    return e


@torch.no_grad()
def run_episodes(tok, model, prompts, n=1, temperature=0.7, top_p=0.95, batch_size=8, max_steps=40,
                 max_new_per_step=1400, max_ctx_tokens=5000, seed=0, log=None, state=None):
    """Run n episodes per prompt. Episodes are batched; each round generates one step for every live episode.
    state: optional JSON path; the batch is checkpointed there after every round and resumed from it."""
    torch.manual_seed(seed)
    eps = [Episode(p) for p in prompts for _ in range(n)]
    end_id = tok.convert_tokens_to_ids("<|im_end|>")
    for b0 in range(0, len(eps), batch_size):
        batch = eps[b0:b0 + batch_size]
        rnd = 0
        sid = [b0, [e.prompt for e in batch]]
        if state and os.path.exists(state):
            st = json.load(open(state))
            if st["id"] == sid:
                batch = [replay(e.prompt, x["text"], x["stop"], x["steps"], x["done"]) for e, x in zip(batch, st["eps"])]
                eps[b0:b0 + batch_size] = batch
                rnd = st["round"]
                torch.manual_seed(seed + 7919 * rnd)
                if log:
                    log(f"resumed batch {b0 // batch_size} at round {rnd}")
        while True:
            live = [e for e in batch if not e.done]
            if not live:
                break
            rnd += 1
            texts = [e.text + PRE_ASSIST for e in live]
            enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False)
            L = enc["input_ids"].shape[1]
            t0 = time.time()
            gen = model.generate(**enc, do_sample=temperature > 0, temperature=temperature or None,
                                 top_p=top_p if temperature > 0 else None, max_new_tokens=max_new_per_step,
                                 pad_token_id=tok.pad_token_id, eos_token_id=end_id)
            for e, g in zip(live, gen[:, L:]):
                turn = tok.decode(g, skip_special_tokens=True)
                turn = re.sub(r"<think>.*?</think>", "", turn, flags=re.S).strip()
                e.feed(turn, max_steps, max_ctx_tokens * 3)
            if state:
                tmp = state + ".tmp"
                json.dump({"id": sid, "round": rnd, "eps": [{"text": e.text, "stop": e.stop_reason, "steps": e.steps,
                                                             "done": e.done} for e in batch]}, open(tmp, "w"))
                os.replace(tmp, state)
            if log:
                log(f"batch {b0 // batch_size} round {rnd}: {len(live)} live, ctx {L} tok, {time.time() - t0:.0f}s")
    return [eps[i * n:(i + 1) * n] for i in range(len(prompts))]


def save_episode(e, base):
    from pptart.vba import to_vba
    e.sess.save(base + ".pptx")
    open(base + ".txt", "w").write(e.text)
    open(base + ".bas", "w").write(to_vba(e.sess, e.prompt))
    return base + ".pptx"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompts", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--adapter", default="runs/sft_tools4/final")
    ap.add_argument("--out", default="out/agent")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--rerank", action="store_true")
    a = ap.parse_args()
    prompts = list(a.prompts) + ([l.strip() for l in open(a.file) if l.strip()] if a.file else [])
    os.makedirs(a.out, exist_ok=True)
    tok, model = load_model(a.adapter)
    res = run_episodes(tok, model, prompts, n=a.n, temperature=a.temperature, batch_size=a.batch_size, log=print)
    from pptart.render import render_pngs
    for p, eps in zip(prompts, res):
        paths = [save_episode(e, os.path.join(a.out, f"{slug(p)}_{k}")) for k, e in enumerate(eps)]
        pngs = render_pngs(paths, a.out)
        best = 0
        if a.rerank and len(eps) > 1:
            from clipscore import ClipScorer
            sc = ClipScorer().score([p] * len(pngs), pngs)
            best = max(range(len(sc)), key=lambda i: sc[i])
        e = eps[best]
        errs = sum(1 for _, _, r in e.sess.log if str(r).startswith("error"))
        print(f"{p!r}: best {best} -> {paths[best]} ({e.sess.n_shapes()} shapes, {e.steps} steps, "
              f"{len(e.sess.log)} calls, {errs} errors, stop: {e.stop_reason})")


if __name__ == "__main__":
    main()
