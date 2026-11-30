"""Fit every downloaded painting several times -> paintings.jsonl (prompt, dsl).

python paintings/build.py IMG_DIR OUT.jsonl --variants 5 --workers 2
Variants differ in shape kind (ellipses / triangles / mixed), opacity, seed and,
for framed portraits, wall and frame colours. Shapes are fitted coarse-to-fine,
so the DSL is truncated to the longest prefix under the token budget.
"""
import argparse
import json
import os
import random
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from catalog import CATALOG  # noqa: E402
from fit import fit_painting  # noqa: E402

SHAPE_WORDS = {
    "ell": ["translucent ellipses", "overlapping transparent ovals", "soft ellipses", "see-through circles and ovals"],
    "tri": ["low-poly triangles", "translucent triangles", "geometric triangle shards", "overlapping triangles"],
    "mixed": ["ellipses and triangles", "translucent geometric shapes", "overlapping shapes", "abstract shapes"],
}
TEMPLATES = [
    "{title} by {artist}",
    "{artist}'s {title}, made of {shapes}",
    "Recreate {title} in PowerPoint using {shapes}",
    "{title} ({artist}) as abstract shape art",
    "Paint {title} with {shapes}",
    "famous painting: {title}",
    "Make {title} by {artist} out of {shapes}",
    "{title} in {shapes}",
    "an impressionistic shape version of {artist}'s {title}",
    "Draw {title}",
]


def caption(rng, art, kind, framed):
    _, artist, title, alts = art
    t = rng.choice([title] * 3 + list(alts))
    last = artist.split()[-1] if rng.random() < 0.5 else artist
    if artist in ("Rembrandt", "Michelangelo"):
        last = artist
    p = rng.choice(TEMPLATES).format(title=t, artist=last, shapes=rng.choice(SHAPE_WORDS[kind]))
    if framed and rng.random() < 0.6:
        wall, wall_name, frame, frame_name = framed
        p += rng.choice([f", hanging in a {frame_name} frame on a {wall_name} wall",
                         f", framed on a {wall_name} wall", f" in a {frame_name} frame"])
    if rng.random() < 0.3:
        p = p[0].lower() + p[1:]
    return p


_TOK = None


def ntok(s):
    global _TOK
    if _TOK is None:
        from transformers import AutoTokenizer
        _TOK = AutoTokenizer.from_pretrained("Qwen/Qwen3-0.6B")
    return len(_TOK(s)["input_ids"])


def job(args):
    img_dir, art, v, max_tok = args
    path = os.path.join(img_dir, art[0].replace("/", "_") + ".jpg")
    if not os.path.exists(path):
        return None
    rng = random.Random(f"{art[0]}-{v}")
    kind = ["ell", "tri", "mixed", "ell", "mixed"][v % 5]
    alpha = rng.choice([0.6, 0.7, 0.75, 0.85])
    dsl, framed, err = fit_painting(path, n=72, kind=kind, alpha=alpha, seed=v * 7919 + 1)
    lines = dsl.split("\n")
    while ntok("\n".join(lines)) > max_tok:
        lines = lines[:-2]
    dsl = "\n".join(lines)
    return {"prompt": caption(rng, art, kind, framed), "dsl": dsl, "gen": "painting_fit",
            "seed": v, "ntok": ntok(dsl), "painting": art[2], "kind": kind}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("img_dir")
    ap.add_argument("out")
    ap.add_argument("--variants", type=int, default=5)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--max-tok", type=int, default=1750)
    a = ap.parse_args()
    jobs = [(a.img_dir, art, v, a.max_tok) for art in CATALOG for v in range(a.variants)]
    with Pool(a.workers) as pool, open(a.out, "w") as f:
        for i, r in enumerate(pool.imap_unordered(job, jobs)):
            if r:
                f.write(json.dumps(r) + "\n")
                f.flush()
            if i % 20 == 0:
                print(f"{i}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
