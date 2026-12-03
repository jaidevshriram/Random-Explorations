"""Turn PPTArt DSL examples into multi-turn PowerPoint tool-calling sessions.

python build_tool_dataset.py --src data3 --out data_tools --n 1200 --err 0.3

Each artwork becomes a conversation: system (tool list) -> user prompt ->
assistant steps of <tool_call>s -> tool reports -> ... -> finish().
One step draws one object (a group: parts in a local frame, then group +
place_group) or a run of up to --chunk plain shapes.

With probability --err a session gets one injected mistake that the next step
repairs after reading the report: an invalid argument (re-issued correctly),
a shape pushed off the slide (move_shape), a full-slide shape hiding the art
(delete_shape), or a group left unplaced (place_group). The mistaken call is
excluded from the loss, so the model learns to fix errors, not to make them.

Every session is replayed through pptart.tools.Session, so the reports in the
data are exactly what the live environment returns.
Record: {"prompt", "segments": [[text, trainable], ...], "ntok", "err"}
"""
import argparse
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pptart.dsl import parse_line  # noqa: E402
from pptart.tools import SYSTEM, Session, dsl_to_call, fmt_call, fmt_results  # noqa: E402

PRE_ASSIST = "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def steps_from_dsl(dsl, chunk, rng):
    """List of steps; a step is a list of ('draw', name, args) or ('group', n_members, place_args)."""
    steps, cur, grp = [], [], None
    for line in dsl.splitlines():
        s = parse_line(line)
        if s is None:
            continue
        if s.kind == "group":
            if cur:
                steps.append(cur)
                cur = []
            x, y, sc = s.geom
            pa = {"x": _n(x), "y": _n(y), "scale": _n(sc, 2)}
            if s.attrs.get("flip"):
                pa["flip"] = "h"
            grp = {"draws": [], "place": pa}
            continue
        if s.kind == "end":
            steps.append(_group_step(grp))
            grp = None
            continue
        name, args = dsl_to_call(s, line.strip())
        if grp is not None:
            grp["draws"].append(("draw", name, args))
            continue
        cur.append(("draw", name, args))
        if len(cur) >= rng.randint(max(2, chunk - 2), chunk) and name != "set_background":
            steps.append(cur)
            cur = []
    if grp is not None:
        steps.append(_group_step(grp))
    if cur:
        steps.append(cur)
    return [st for st in steps if st]


def _group_step(grp):
    if len(grp["draws"]) < 2:      # a one-shape "group": just draw it placed (no group call)
        return grp["draws"] and [("single_group", grp["draws"][0], grp["place"])]
    return grp["draws"] + [("group", len(grp["draws"]), grp["place"])]


def _n(v, nd=1):
    v = round(float(v), nd)
    return int(v) if v == int(v) else v


KINDS = ["bad_arg", "off_slide", "cover", "unplaced"]


def realise(prompt, steps, rng, err, kinds_w=None):
    """Execute steps through a Session, injecting at most one mistake. Returns segments."""
    sess = Session()
    segs = [[f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n", False]]
    kinds = []
    if rng.random() < err:
        ks, ws = zip(*(kinds_w or {k: 1 for k in KINDS}).items())
        kinds = rng.choices(ks, ws)
    pending_fix = []          # calls to issue at the start of the next step
    n_fix = None
    injected = None
    total_steps = len(steps)
    for si, step in enumerate(steps):
        parts, results = [], []   # parts: (text, trainable)
        before = set(sess.items)

        def do(name, args, trainable=True):
            parts.append((fmt_call(name, args), trainable))
            results.append(sess.call(name, args))
            return results[-1]

        def do_bad_json(name, args):
            parts.append((break_json(fmt_call(name, args), rng), False))
            results.append("error: could not parse the tool call JSON")

        for name, args in pending_fix:
            do(name, args)
        pending_fix = []
        draw_calls = [c for c in step if c[0] == "draw"]
        can_inject = kinds and injected is None and si >= 1
        # choose an injection site in this step
        inj_idx, multi = None, set()
        if can_inject and kinds[0] in ("bad_arg", "off_slide", "bad_json") and draw_calls and step[-1][0] == "draw" \
                and rng.random() < 0.5:
            cands = [i for i, c in enumerate(step) if c[0] == "draw" and c[1] == "add_shape"]
            if kinds[0] == "bad_json":
                cands = [i for i, c in enumerate(step) if c[0] == "draw"]
            if cands:
                inj_idx = rng.choice(cands)
        if can_inject and kinds[0] == "off_slide_multi" and step[-1][0] == "draw" and rng.random() < 0.5:
            cands = [i for i, c in enumerate(step) if c[0] == "draw" and c[1] == "add_shape"]
            if len(cands) >= 2:
                k = rng.randint(2, min(5, len(cands)))
                start = rng.randrange(len(cands) - k + 1)
                multi = set(cands[start:start + k])     # a run of shapes that drifted off together
                drift = (0, rng.choice([560, 600, 700])) if rng.random() < 0.6 else (rng.choice([970, 1000, 1100]), 0)
        for i, c in enumerate(step):
            if c[0] == "draw":
                name, args = c[1], c[2]
                if i in multi:
                    moved = dict(args, left=_n(args["left"] + drift[0]), top=_n(args["top"] + drift[1]))
                    r = do(name, moved, trainable=False)
                    sid = int(r.split("#")[1])
                    x0, y0, _, _ = sess._bbox(sid)
                    pending_fix.append(("move_shape", {"id": sid, "left": _n(x0 - drift[0]), "top": _n(y0 - drift[1])}))
                    injected = "off_slide_multi"
                elif i == inj_idx and kinds[0] == "bad_json":
                    do_bad_json(name, args)
                    pending_fix.append((name, args))
                    injected = "bad_json"
                elif i == inj_idx and kinds[0] == "bad_arg":
                    bad = corrupt(args, rng)
                    do(name, bad, trainable=False)
                    pending_fix.append((name, args))
                    injected = "bad_arg"
                elif i == inj_idx and kinds[0] == "off_slide":
                    moved = dict(args)
                    if rng.random() < 0.5:
                        moved["left"] = _n(args["left"] + rng.choice([970, 1000, 1200]) + args["width"])
                    else:
                        moved["top"] = _n(args["top"] + rng.choice([560, 600, 800]) + args["height"])
                    r = do(name, moved, trainable=False)
                    sid = int(r.split("#")[1])
                    x0, y0, _, _ = sess._bbox(sid)
                    dx, dy = moved["left"] - args["left"], moved["top"] - args["top"]
                    pending_fix.append(("move_shape", {"id": sid, "left": _n(x0 - dx), "top": _n(y0 - dy)}))
                    injected = "off_slide"
                else:
                    do(name, args)
            elif c[0] == "single_group":
                (_, name, args), pa = c[1], c[2]
                # draw the part directly at its placed position: same as a 1-shape group
                from pptart.dsl import apply_group, Shape
                s = parse_line(_call_line(name, args))
                g = Shape("group", [pa["x"], pa["y"], pa["scale"]], {"flip": pa.get("flip")})
                w = apply_group(s, g, 0)
                w.attrs.pop("_grp", None)
                name2, args2 = dsl_to_call(w, _shape_line(w))
                do(name2, args2)
            else:  # group
                n, pa = c[1], c[2]
                last = sess.next_id - 1
                first = last - n + 1
                r = do("group", {"first": first, "last": last})
                gid = int(r.split("#")[1].split()[0])
                if can_inject and kinds[0] == "unplaced" and injected is None and rng.random() < 0.6:
                    pending_fix.append(("place_group", {"id": gid, **pa}))
                    injected = "unplaced"
                else:
                    do("place_group", {"id": gid, **pa})
        if can_inject and kinds[0] == "cover" and injected is None and len(sess.order) >= 3 and rng.random() < 0.5:
            col = "#%06x" % rng.randrange(1 << 24)
            r = do("add_shape", {"type": "rectangle", "left": 0, "top": 0, "width": 960, "height": 540, "fill": col},
                   trainable=False)
            pending_fix.append(("delete_shape", {"id": int(r.split("#")[1])}))
            injected = "cover"
        if pending_fix and n_fix is None:
            n_fix = len(pending_fix)
        # an unfixed injection must be repaired before finishing
        new = [i for i in sess.items if i not in before]
        warns = sess.warnings(new)
        segs.append([PRE_ASSIST, False])
        for j, (t, tr) in enumerate(parts):
            segs.append([t + ("\n" if j < len(parts) - 1 else ""), tr])
        segs.append(["<|im_end|>\n", True])
        segs.append([f"<|im_start|>user\n{fmt_results(results, warns)}<|im_end|>\n", False])
        if si == total_steps - 1 and pending_fix:
            # one more step for the fix
            parts2, res2 = [], []
            for name, args in pending_fix:
                parts2.append(fmt_call(name, args))
                res2.append(sess.call(name, args))
            pending_fix = []
            segs.append([PRE_ASSIST, False])
            segs.append(["\n".join(parts2), True])
            segs.append(["<|im_end|>\n", True])
            segs.append([f"<|im_start|>user\n{fmt_results(res2, sess.warnings())}<|im_end|>\n", False])
    segs.append([PRE_ASSIST, False])
    segs.append([fmt_call("finish", {}), True])
    segs.append(["<|im_end|>\n", True])
    sess.call("finish", {})
    sess.n_fix = n_fix or 0
    return segs, sess, injected


def _call_line(name, args):
    from pptart.tools import call_to_dsl
    return call_to_dsl(name, args)


def _shape_line(s):
    """Rebuild a DSL line for a transformed shape (attrs re-serialised)."""
    from pptart.dsl import BOX_SHAPES
    a = s.attrs
    toks = []
    if s.kind == "ell":
        toks = ["ell"] + [str(_n(v)) for v in s.geom]
    elif s.kind in BOX_SHAPES or s.kind == "text":
        toks = [s.kind] + [str(_n(v)) for v in s.geom]
    elif s.kind == "line":
        toks = ["line"] + [str(_n(v)) for v in s.geom]
    elif s.kind == "poly":
        toks = ["poly"] + [f"{_n(x)},{_n(y)}" for x, y in s.geom]
    elif s.kind == "path":
        toks = ["path"] + [f"{c} " + " ".join(str(_n(v)) for v in args) for c, args in s.geom]
    toks += _attr_tokens(a)
    return " ".join(toks)


def _col(c):
    h, al = c
    return f"#{h.lower()}" + (f"@{_n(al)}" if al < 100 else "")


def _fill(f):
    if f[0] == "none":
        return "none"
    if f[0] == "solid":
        return _col(f[1])
    stops = ",".join(f"{_col(c)}:{_n(p)}" for c, p in f[2])
    return f"lin({_n(f[1])},{stops})" if f[0] == "lin" else f"rad({stops})"


def _attr_tokens(a):
    out = []
    if "fill" in a:
        out.append("fill=" + _fill(a["fill"]))
    if "stroke" in a:
        out.append(f"stroke={_col(a['stroke'][0])},{_n(a['stroke'][1])}")
    if a.get("rot"):
        out.append(f"rot={_n(a['rot'])}")
    if a.get("flip"):
        out.append(f"flip={a['flip']}")
    if "adj" in a:
        out.append("adj=" + ",".join(str(_n(x)) for x in a["adj"]))
    if "glow" in a:
        out.append(f"glow={_n(a['glow'][0])},{_col(a['glow'][1])}")
    if "soft" in a:
        out.append(f"soft={_n(a['soft'])}")
    if "shadow" in a:
        b, d, c = a["shadow"]
        out.append(f"shadow={_n(b)},{_n(d)},{_col(c)}")
    return out


def break_json(call_text, rng):
    """Corrupt a tool call's JSON the way small models do."""
    head, body, tail = call_text.split("\n")
    k = rng.choice(["quote", "quote", "brace", "comma"])
    if k == "quote":     # drop the opening quote of some keys: ,"top": -> , top":
        keys = [m.start() for m in re.finditer(r',"[a-z_]+":', body)]
        if keys:
            for p in sorted(rng.sample(keys, min(len(keys), rng.randint(1, 3))), reverse=True):
                body = body[:p + 1] + " " + body[p + 2:]
            return "\n".join([head, body, tail])
    if k == "comma":
        p = body.find(",", body.find("arguments"))
        if p > 0:
            return "\n".join([head, body[:p] + body[p + 1:], tail])
    return "\n".join([head, body[:-1], tail])  # missing closing brace


def corrupt(args, rng):
    a = dict(args)
    k = rng.choice(["color", "type", "missing", "negative"])
    if k == "color" and isinstance(a.get("fill"), str) and a["fill"].startswith("#") and len(a["fill"]) >= 7:
        f = a["fill"]
        a["fill"] = f[:6] + rng.choice("ghjkxz") + f[7:]
    elif k == "type":
        t = a["type"]
        a["type"] = rng.choice([t[:-1], t + "s", t.replace("_", ""), "circle" if t == "oval" else "shape"])
        if a["type"] == t:
            a["type"] = t + "x"
    elif k == "negative":
        a["width"] = -abs(a["width"])
    else:
        a.pop(rng.choice(["height", "width", "top"]))
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data3")
    ap.add_argument("--out", default="data_tools")
    ap.add_argument("--n", type=int, default=1200)
    ap.add_argument("--n-val", type=int, default=40)
    ap.add_argument("--err", type=float, default=0.3)
    ap.add_argument("--chunk", type=int, default=6)
    ap.add_argument("--max-tok", type=int, default=3600)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--kinds", default="", help="mistake weights, e.g. off_slide_multi=3,bad_json=2,bad_arg=1")
    a = ap.parse_args()
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("Qwen/Qwen3-0.6B")
    rng = random.Random(a.seed)
    kw = {k: float(v) for k, v in (x.split("=") for x in a.kinds.split(",") if x)} or None
    os.makedirs(a.out, exist_ok=True)
    for split, fn, n in (("train", "train.jsonl", a.n), ("val", "val.jsonl", a.n_val)):
        src = [json.loads(l) for l in open(os.path.join(a.src, fn))]
        rng.shuffle(src)
        out, stats = [], {"long": 0, "fail": 0, "err": {}}
        for r in src:
            if len(out) >= n:
                break
            try:
                steps = steps_from_dsl(r["dsl"], a.chunk, rng)
                segs, sess, inj = realise(r["prompt"], steps, rng, a.err if split == "train" else 0.0, kw)
            except Exception as ex:
                stats["fail"] += 1
                if stats["fail"] < 5:
                    print("fail", repr(ex)[:200])
                continue
            bad = [l for l in sess.log if l[2].startswith("error")]
            if (inj is None and bad) or (inj == "bad_arg" and len(bad) != 1):
                stats["fail"] += 1
                if stats["fail"] < 5:
                    print("unexpected error", bad[:2])
                continue
            n_warn = sum(t.count("\nwarning: ") for t, _ in segs[1:])
            want = {"off_slide": 1, "off_slide_multi": sess.n_fix, "cover": 1, "unplaced": 1}.get(inj, 0)
            if n_warn != want:
                stats["warn"] = stats.get("warn", 0) + 1     # clean art that trips a warning would teach ignoring it
                continue
            ntok = sum(len(tok(t, add_special_tokens=False)["input_ids"]) for t, _ in segs)
            if ntok > a.max_tok:
                stats["long"] += 1
                continue
            stats["err"][inj] = stats["err"].get(inj, 0) + 1
            out.append({"prompt": r["prompt"], "segments": segs, "ntok": ntok, "err": inj,
                        "n_shapes": sess.n_shapes(), "dsl": r["dsl"]})
        with open(os.path.join(a.out, fn), "w") as f:
            for o in out:
                f.write(json.dumps(o) + "\n")
        tt = sum(o["ntok"] for o in out)
        print(split, len(out), "sessions", tt, "tokens", f"mean {tt / max(1, len(out)):.0f}", stats)


if __name__ == "__main__":
    main()
