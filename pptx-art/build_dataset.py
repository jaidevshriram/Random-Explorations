"""Sample every registered generator into train/val JSONL.

python build_dataset.py --n 3000 --val 60 --out data
Each record: {"prompt", "dsl", "gen", "seed", "ntok"}.
Samples are drawn in proportion to generator weight; anything that fails to
parse, is over the token budget, or duplicates an earlier prompt+dsl is dropped.
"""
import argparse
import hashlib
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from transformers import AutoTokenizer  # noqa: E402

from pptart.dsl import parse  # noqa: E402
from pptart.gen import REGISTRY  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3000)
    ap.add_argument("--val", type=int, default=60)
    ap.add_argument("--max-tok", type=int, default=1600)
    ap.add_argument("--out", default="data")
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--extra", nargs="*", default=[], help="extra JSONL files with prompt/dsl records (e.g. painting fits)")
    ap.add_argument("--extra-max-tok", type=int, default=1800)
    ap.add_argument("--include", nargs="*", default=None, help="only generators with these name prefixes")
    ap.add_argument("--exclude", nargs="*", default=[], help="skip generators with these name prefixes")
    ap.add_argument("--extra-limit", type=int, default=0, help="use at most this many records per extra file")
    a = ap.parse_args()
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-0.6B")
    names = sorted(k for k in REGISTRY
                   if (a.include is None or any(k.startswith(p) for p in a.include))
                   and not any(k.startswith(p) for p in a.exclude))
    weights = [REGISTRY[k][1] for k in names]
    rng = random.Random(a.seed)
    seen, recs, stats = set(), [], {}
    total = a.n + a.val
    tries = 0
    while len(recs) < total and tries < total * 5:
        tries += 1
        name = rng.choices(names, weights)[0]
        seed = rng.randrange(1 << 30)
        try:
            prompt, dsl = REGISTRY[name][0](random.Random(seed))
        except Exception as ex:  # a generator bug should not kill the build
            stats.setdefault(name, {}).setdefault("crash", 0)
            stats[name]["crash"] += 1
            print("crash", name, seed, repr(ex)[:200])
            continue
        shapes, errs = parse(dsl)
        n = len(tok(dsl)["input_ids"])
        st = stats.setdefault(name, {"ok": 0, "err": 0, "long": 0, "dup": 0, "tok": 0})
        if errs:
            st["err"] += 1
            continue
        if n > a.max_tok:
            st["long"] += 1
            continue
        h = hashlib.md5(dsl.encode()).hexdigest()
        if h in seen:
            st["dup"] += 1
            continue
        seen.add(h)
        st["ok"] += 1
        st["tok"] += n
        recs.append({"prompt": prompt, "dsl": dsl, "gen": name, "seed": seed, "ntok": n})
    for fn in a.extra:
        lines = open(fn).readlines()
        if a.extra_limit:
            lines = random.Random(a.seed).sample(lines, min(a.extra_limit, len(lines)))
        for line in lines:
            r = json.loads(line)
            shapes, errs = parse(r["dsl"])
            n = len(tok(r["dsl"])["input_ids"])
            st = stats.setdefault(r.get("gen", "extra"), {"ok": 0, "err": 0, "long": 0, "dup": 0, "tok": 0})
            if errs or n > a.extra_max_tok:
                st["err" if errs else "long"] += 1
                continue
            st["ok"] += 1
            st["tok"] += n
            r["ntok"] = n
            recs.append(r)
    names = sorted(stats)
    rng.shuffle(recs)
    os.makedirs(a.out, exist_ok=True)
    val, train = recs[:a.val], recs[a.val:]
    for fn, rs in (("train.jsonl", train), ("val.jsonl", val)):
        with open(os.path.join(a.out, fn), "w") as f:
            for r in rs:
                f.write(json.dumps(r) + "\n")
    print(f"{'generator':28s} {'ok':>5} {'err':>4} {'long':>5} {'dup':>4} {'meantok':>7}")
    for k in names:
        st = stats.get(k, {})
        ok = st.get("ok", 0)
        print(f"{k:28s} {ok:5d} {st.get('err', 0):4d} {st.get('long', 0):5d} {st.get('dup', 0):4d} "
              f"{(st.get('tok', 0) / ok if ok else 0):7.0f}  crash={st.get('crash', 0)}")
    tt = sum(r["ntok"] for r in train)
    print(f"train {len(train)} ex, {tt} dsl tokens (mean {tt / max(1, len(train)):.0f}); val {len(val)}")


if __name__ == "__main__":
    main()
