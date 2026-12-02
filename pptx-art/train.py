"""LoRA SFT of Qwen3-0.6B on (prompt -> PPTArt DSL) pairs, on CPU (bf16 + AMX).

python train.py --data data --out runs/sft --epochs 1
Resumable: re-running with the same --out continues from the last checkpoint.
"""
import argparse
import json
import math
import os
import random
import time

import ctypes
import resource

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

_libc = ctypes.CDLL("libc.so.6")


def _rss_gb():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * resource.getpagesize() / 1e9


BASE = os.environ.get("PPTART_BASE", "Qwen/Qwen3-0.6B")


def encode(tok, prompt, dsl):
    """Chat-format the pair; labels = -100 on the prompt part."""
    msgs = [{"role": "user", "content": prompt}]
    pre = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    full = pre + dsl + "<|im_end|>\n"
    p_ids = tok(pre, add_special_tokens=False)["input_ids"]
    ids = tok(full, add_special_tokens=False)["input_ids"]
    labels = [-100] * len(p_ids) + ids[len(p_ids):]
    return ids, labels


def encode_segments(tok, segs):
    """Multi-turn tool-calling session: [[text, trainable], ...]; loss only on trainable text."""
    ids, labels = [], []
    for text, tr in segs:
        t = tok(text, add_special_tokens=False)["input_ids"]
        ids += t
        labels += t if tr else [-100] * len(t)
    return ids, labels


def enc_rec(tok, r):
    return encode_segments(tok, r["segments"]) if "segments" in r else encode(tok, r["prompt"], r["dsl"])


def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="runs/sft")
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--accum", type=int, default=8)
    ap.add_argument("--rank", type=int, default=64)
    ap.add_argument("--warmup", type=int, default=15)
    ap.add_argument("--save-every", type=int, default=25)
    ap.add_argument("--eval-every", type=int, default=50)
    ap.add_argument("--max-steps", type=int, default=0)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--grad-ckpt", action="store_true", help="recompute activations (much lower peak RAM, ~30%% slower)")
    ap.add_argument("--init-adapter", default=None, help="start from an existing adapter (for continued training)")
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(0)
    os.makedirs(a.out, exist_ok=True)

    tok = AutoTokenizer.from_pretrained(BASE)
    train = load(os.path.join(a.data, "train.jsonl"))
    val = load(os.path.join(a.data, "val.jsonl"))[:40]
    train_enc = [enc_rec(tok, r) for r in train]
    val_enc = [enc_rec(tok, r) for r in val]

    # epoch order: shuffled, fixed by seed so resume is deterministic
    order = []
    n_ep = math.ceil(a.epochs)
    for ep in range(n_ep):
        idx = list(range(len(train_enc)))
        random.Random(ep).shuffle(idx)
        order += idx
    order = order[: int(len(train_enc) * a.epochs)]
    total_steps = len(order) // a.accum
    if a.max_steps:
        total_steps = min(total_steps, a.max_steps)

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.bfloat16).to(dev)
    ckpt = os.path.join(a.out, "last")
    state_path = os.path.join(ckpt, "state.pt")
    if os.path.exists(state_path):
        model = PeftModel.from_pretrained(model, ckpt, is_trainable=True)
        print("resuming from", ckpt)
    elif a.init_adapter:
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
    else:
        cfg = LoraConfig(r=a.rank, lora_alpha=a.rank * 2, lora_dropout=0.0,
                         target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
        model = get_peft_model(model, cfg)
    if a.grad_ckpt:
        model.get_base_model().gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        model.get_base_model().enable_input_require_grads()
    model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0, betas=(0.9, 0.99))

    def lr_at(step):
        if step < a.warmup:
            return a.lr * (step + 1) / a.warmup
        prog = (step - a.warmup) / max(1, total_steps - a.warmup)
        return a.lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * min(1.0, prog))))

    step = 0
    if os.path.exists(state_path):
        st = torch.load(state_path)
        opt.load_state_dict(st["opt"])
        step = st["step"]

    import torch.nn.functional as F
    from torch.utils.checkpoint import checkpoint

    def fwd(ids, labels, chunk=256):
        """Causal-LM loss with the vocab projection done in recomputed chunks:
        never materialises the full (seq x 152k) fp32 logits, ~25% less peak RAM."""
        x = torch.tensor([ids], device=dev)
        tgt = torch.tensor(labels[1:] + [-100], device=dev)
        inner = model.get_base_model()
        h = inner.model(input_ids=x).last_hidden_state[0]
        n = (tgt != -100).sum().clamp(min=1)

        def part(hc, tc):
            return F.cross_entropy(inner.lm_head(hc).float(), tc, ignore_index=-100, reduction="sum")
        tot = 0.0
        for s0 in range(0, h.shape[0], chunk):
            if (tgt[s0:s0 + chunk] != -100).any():
                tot = tot + checkpoint(part, h[s0:s0 + chunk], tgt[s0:s0 + chunk], use_reentrant=False)
        return tot / n

    def evaluate():
        model.eval()
        with torch.no_grad():
            ls = [fwd(*e).item() for e in val_enc]
        model.train()
        return sum(ls) / len(ls)

    def save(tag="last"):
        d = os.path.join(a.out, tag)
        model.save_pretrained(d)
        torch.save({"opt": opt.state_dict(), "step": step}, os.path.join(d, "state.pt.tmp"))
        os.replace(os.path.join(d, "state.pt.tmp"), os.path.join(d, "state.pt"))

    log = open(os.path.join(a.out, "log.jsonl"), "a")
    model.train()
    print(f"{len(train_enc)} train examples, {total_steps} optimizer steps of {a.accum}; starting at step {step}")
    if step == 0:
        v = evaluate()
        log.write(json.dumps({"step": 0, "val_loss": v}) + "\n")
        log.flush()
        print(f"step 0 val_loss {v:.4f}", flush=True)
    t0, start_step, seen_tok = time.time(), step, 0
    while step < total_steps:
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        batch = order[step * a.accum:(step + 1) * a.accum]
        tot_tok = sum(sum(1 for l in train_enc[i][1] if l != -100) for i in batch)
        loss_sum, ntok = 0.0, 0
        for i in batch:
            ids, labels = train_enc[i]
            n = sum(1 for l in labels if l != -100)
            loss = fwd(ids, labels)
            (loss * n / tot_tok).backward()  # token-weighted mean over the batch
            loss_sum += loss.item() * n
            ntok += len(ids)
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        opt.zero_grad(set_to_none=True)
        step += 1
        _libc.malloc_trim(0)  # CPU allocator fragments with variable-length steps; hand memory back
        el = time.time() - t0
        seen_tok += ntok
        rec = {"step": step, "loss": loss_sum / tot_tok, "lr": lr_at(step - 1), "tok": ntok, "elapsed": el,
               "rss_gb": round(_rss_gb(), 2)}
        if step % a.eval_every == 0 or step == total_steps:
            rec["val_loss"] = evaluate()
        log.write(json.dumps(rec) + "\n")
        log.flush()
        print(f"step {step}/{total_steps} loss {rec['loss']:.4f} lr {rec['lr']:.2e} "
              f"{seen_tok / max(1e-6, el):.0f} tok/s, {el / 60:.1f} min, rss {rec['rss_gb']}GB"
              + (f" val {rec['val_loss']:.4f}" if "val_loss" in rec else ""), flush=True)
        if step % a.save_every == 0 or step == total_steps:
            save("last")
    save("final")
    print("done")


if __name__ == "__main__":
    main()
