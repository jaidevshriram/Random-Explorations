"""Preview generators: python preview.py GEN_NAME [N] [--seed S] [--out DIR]

Generates N samples from a registered generator, compiles them to .pptx,
renders them through LibreOffice and writes a contact sheet PNG with the
prompts underneath. Prints token counts (Qwen3 tokenizer) and parse errors.
"""
import argparse
import os
import random
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from pptart.dsl import compile_dsl  # noqa: E402
from pptart.render import render_pngs  # noqa: E402
from pptart.gen import REGISTRY  # noqa: E402

_TOK = None


def ntok(s):
    global _TOK
    if _TOK is None:
        from transformers import AutoTokenizer
        _TOK = AutoTokenizer.from_pretrained("Qwen/Qwen3-0.6B")
    return len(_TOK(s)["input_ids"])


def contact_sheet(items, out, cols=3, tw=480):
    th = tw * 9 // 16
    cap_h = 54
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + cap_h)), "white")
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 12)
    except OSError:
        font = ImageFont.load_default()
    for i, (png, cap) in enumerate(items):
        x, y = (i % cols) * tw, (i // cols) * (th + cap_h)
        if png and os.path.exists(png):
            sheet.paste(Image.open(png).convert("RGB").resize((tw, th)), (x, y))
        d.multiline_text((x + 4, y + th + 2), "\n".join(textwrap.wrap(cap, 72)[:4]), fill="black", font=font)
    sheet.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gen")
    ap.add_argument("n", type=int, nargs="?", default=9)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    names = [k for k in REGISTRY if k == a.gen or (a.gen.endswith("*") and k.startswith(a.gen[:-1]))]
    if not names:
        sys.exit(f"unknown generator {a.gen}; have: {sorted(REGISTRY)}")
    out = a.out or os.path.join("/tmp", "pptart_preview", a.gen.rstrip("*"))
    os.makedirs(out, exist_ok=True)
    pptxs, caps, toks = [], [], []
    for name in names:
        fn = REGISTRY[name][0]
        for i in range(a.n):
            rng = random.Random(f"{name}-{a.seed}-{i}")
            prompt, dsl = fn(rng)
            p = os.path.join(out, f"{name}_{i}.pptx")
            shapes, errs = compile_dsl(dsl, p)
            if errs:
                print(f"[{name} #{i}] PARSE ERRORS:", errs[:3])
            t = ntok(dsl)
            toks.append(t)
            pptxs.append(p)
            caps.append(f"[{name} #{i}] ({len(shapes)} shapes, {t} tok) {prompt}")
            print(caps[-1])
    pngs = render_pngs(pptxs, out, width=640)
    sheet = contact_sheet(list(zip(pngs, caps)), os.path.join(out, f"sheet_{a.gen.rstrip('*')}.png"))
    print(f"tokens: mean {sum(toks)/len(toks):.0f}, max {max(toks)}  (budget: mean <= 1000, max <= 1600)")
    print("contact sheet:", sheet)


if __name__ == "__main__":
    main()
