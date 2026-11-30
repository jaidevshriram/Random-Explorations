"""Abstract + geometric art generators.

Bauhaus posters, mid-century tiles, Mondrian grids, soft gradient meshes,
concentric rings / op-art, mandalas, sunbursts, isometric blocks, circle
packing, Memphis patterns and flowing ribbons. Every generator favours a few
big, well-composed shapes over hundreds of tiny ones (token budget).
"""
from __future__ import annotations

import math
import re

from .common import (A, Canvas, P, lin, rad, mix, lighten, darken, hsl, shift_hue,
                     smooth_path, harmonious, PALETTES, make_prompt, register,
                     join_list, color_name, to_rgb)

W, H = 960, 540


# ------------------------------------------------------------------ helpers
def _lum(c):
    r, g, b = to_rgb(c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _cap(s):
    return s[0].upper() + s[1:] if s else s


def _finish(rng, p):
    """Random casing / punctuation so prompts don't all look alike."""
    p = re.sub(r"\b([Aa]) ([aeiouAEIOU])", r"\1n \2", p.strip())
    p = re.sub(r"\s+", " ", p).replace(" ,", ",")
    r = rng.random()
    if r < 0.12:
        p = p.lower()
    else:
        p = _cap(p)
    if rng.random() < 0.25:
        p += "."
    return p


def _opener(rng):
    return rng.choice(["", "", "", "", "Make ", "Draw ", "Create ", "Design ", "Generate ",
                       "PowerPoint art: ", "Slide background: ", "I want ", "Give me ",
                       "Make me ", "Compose "])


def _with(rng):
    return rng.choice([" with ", " featuring ", ", with ", " made of ", " using "])


def _art(phrase):
    return ("an " if phrase[:1].lower() in "aeiou" else "a ") + phrase


def _named(cols):
    """[(hex, name)] -> list of names without duplicates (order kept)."""
    out = []
    for _, n in cols:
        if n not in out:
            out.append(n)
    return out


def _poisson(rng, n, min_d, x0=0, y0=0, x1=W, y1=H, tries=40, existing=()):
    pts = list(existing)
    out = []
    for _ in range(n):
        for _t in range(tries):
            p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= min_d for q in pts):
                pts.append(p)
                out.append(p)
                break
    return out


def _pie_box(cx, cy, r):
    return cx - r, cy - r, 2 * r, 2 * r


# ======================================================================
# 1. Bauhaus poster composition
# ======================================================================
BAUHAUS_SCHEMES = [
    ("#f2ece0", "cream", [("#d62828", "red"), ("#f2b705", "yellow"), ("#1d4e89", "blue"),
                          ("#1d1d1b", "black")], "primary colours"),
    ("#efe7d6", "off-white", [("#e63946", "red"), ("#f4b400", "yellow"), ("#264d8c", "blue"),
                              ("#222222", "black")], "red, yellow and blue"),
    ("#ede4d3", "beige", [("#c0553a", "terracotta"), ("#e0a526", "mustard"), ("#2f5d62", "teal"),
                          ("#22223b", "charcoal")], "muted earthy tones"),
    ("#f6f1e9", "ivory", [("#f28482", "coral"), ("#f6bd60", "apricot"), ("#84a59d", "sage"),
                          ("#3d405b", "slate")], "soft pastels"),
    ("#1d1d1b", "black", [("#e63946", "red"), ("#f1c40f", "yellow"), ("#3a86ff", "blue"),
                          ("#f4efe6", "cream")], "bright primaries"),
    ("#14213d", "navy", [("#fca311", "orange"), ("#e63946", "red"), ("#8ecae6", "light blue"),
                         ("#f1ede4", "cream")], "warm accents"),
    ("#e9e2d0", "sand", [("#bc4b51", "brick red"), ("#f4a259", "orange"), ("#5b8e7d", "green"),
                         ("#2b2d42", "ink")], "retro tones"),
]


def _overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return max(0, min(ax + aw, bx + bw) - max(ax, bx)) * max(0, min(ay + ah, by + bh) - max(ay, by))


def _place(rng, w, h, occupied, margin=40, n=40, x0=0, y0=0, x1=W, y1=H):
    """Random box (x, y, w, h) inside the frame with the least overlap."""
    best, bscore = None, None
    for _ in range(n):
        x = rng.uniform(x0 + margin, x1 - margin - w)
        y = rng.uniform(y0 + margin, y1 - margin - h)
        b = (x, y, w, h)
        sc = sum(_overlap(b, o) for o in occupied)
        if bscore is None or sc < bscore:
            best, bscore = b, sc
    return best


def _pie(c, cx, cy, r, a0, a1, **kw):
    c.shape("pie", *_pie_box(cx, cy, r), adj=[a0 % 360, a1 % 360], **kw)


@register("abstract_bauhaus", weight=1.2)
def gen_bauhaus(rng):
    bgc, bgname, cols, scheme_words = rng.choice(BAUHAUS_SCHEMES)
    c = Canvas()
    c.bg(bgc)
    ink = [x for x in cols if _lum(x[0]) < 0.25 and x[0] != bgc] or [cols[-1]]
    ink = ink[0]
    accents = [x for x in cols if x != ink]
    rng.shuffle(accents)
    ai = [0]

    def nxt(avoid=()):
        for _ in range(len(accents)):
            col = accents[ai[0] % len(accents)]
            ai[0] += 1
            if col not in avoid:
                return col
        return col

    desc = []
    occ = []
    side = rng.choice([-1, 1])           # big circle on left (-1) or right (+1)
    R = rng.choice([150, 165, 180, 195])
    cx = 480 + side * rng.choice([140, 170, 200])
    cy = 270 + rng.choice([-20, 0, 0, 25])

    # background block behind the circle
    block = None
    if rng.random() < 0.4:
        col = block = nxt()
        bw = rng.choice([R * 2, R * 2 + 60])
        bx = cx - R + rng.choice([-1, 1]) * rng.choice([40, 70])
        if rng.random() < 0.5:
            c.rect(bx, 0, bw, H, fill=col[0])
        else:
            c.rect(bx, cy - R - 40, bw, 2 * R + 80, fill=col[0])
        desc.append(f"{_art(col[1])} colour block")

    # quarter circle in the opposite corner
    if rng.random() < 0.65:
        col = nxt()
        qr = rng.choice([130, 160, 190])
        corner_x = 0 if side > 0 else W
        corner_y = rng.choice([0, H])
        a0 = {(0, 0): 0, (W, 0): 90, (W, H): 180, (0, H): 270}[(corner_x, corner_y)]
        _pie(c, corner_x, corner_y, qr, a0, a0 + 90, fill=col[0])
        occ.append((corner_x - qr, corner_y - qr, 2 * qr, 2 * qr))
        desc.append(f"{_art(col[1])} quarter circle in the corner")

    # stripes group
    if rng.random() < 0.3:
        sc = rng.choice([ink, nxt()])
        n = rng.randint(3, 5)
        th = rng.choice([8, 10, 14])
        L = rng.choice([180, 240, 300])
        sx = 480 - side * rng.choice([120, 200]) - L / 2
        sy = rng.choice([60, H - 60 - n * th * 2])
        for i in range(n):
            c.rect(sx, sy + i * th * 2, L, th, fill=sc[0])
        occ.append((sx, sy, L, n * th * 2))
        desc.append(f"{n} parallel {sc[1]} stripes")

    # main circle
    main = nxt(avoid=(block,))
    split = rng.random() < 0.3
    if split:
        other = nxt(avoid=(main, block))
        a = rng.choice([0, 90, 45, 135])
        _pie(c, cx, cy, R, a, a + 180, fill=main[0])
        _pie(c, cx, cy, R, a + 180, a, fill=other[0])
        desc.insert(0, f"a large circle split into {main[1]} and {other[1]} halves")
    else:
        c.circle(cx, cy, R, fill=main[0])
        desc.insert(0, f"a large {main[1]} circle")
    occ.append((cx - R, cy - R, 2 * R, 2 * R))

    # concentric arc around the circle
    if rng.random() < 0.55:
        gap = rng.choice([24, 32, 40])
        ar = R + gap + 14
        a = rng.choice([0, 90, 180, 270])
        span = rng.choice([90, 180, 180])
        th = rng.choice([14, 18, 22])
        c.shape("blkarc", *_pie_box(cx, cy, ar), fill=ink[0],
                adj=[a % 360, (a + span) % 360, round(th / (2 * ar) * 100)])
        desc.append(f"a thin {ink[1]} arc")

    # half circle(s)
    hc = nxt(avoid=(main, block))
    hr = rng.choice([80, 100, 120])
    orient = rng.choice([0, 90, 180, 270])
    if rng.random() < 0.3:     # row of scallops
        n = rng.randint(3, 4)
        hr = rng.choice([40, 50, 60])
        bw = n * 2 * hr
        bx, by, _, _ = _place(rng, bw, hr, occ)
        down = rng.random() < 0.5
        for i in range(n):
            if down:
                _pie(c, bx + hr + i * 2 * hr, by, hr, 0, 180, fill=hc[0])
            else:
                _pie(c, bx + hr + i * 2 * hr, by + hr, hr, 180, 0, fill=hc[0])
        occ.append((bx, by, bw, hr))
        desc.append(f"a row of {n} {hc[1]} half circles")
    else:
        if rng.random() < 0.5:   # attached to the main circle
            hx = cx - side * (R + rng.choice([20, 50, 80]) + hr)
            hy = cy + rng.choice([-1, 1]) * rng.choice([0, 60, 100])
            hx = min(max(hx, hr + 30), W - hr - 30)
            hy = min(max(hy, hr + 20), H - hr - 20)
        else:
            bx, by, _, _ = _place(rng, 2 * hr, 2 * hr, occ, margin=10)
            hx, hy = bx + hr, by + hr
        _pie(c, hx, hy, hr, orient, orient + 180, fill=hc[0])
        occ.append((hx - hr, hy - hr, 2 * hr, 2 * hr))
        desc.append(f"{_art(hc[1])} half circle")

    # bar
    bar = nxt(avoid=(block,)) if rng.random() < 0.6 else ink
    kind = rng.choice(["h", "h", "v", "diag"])
    bt = rng.choice([22, 30, 40])
    if kind == "h":
        by = rng.choice([cy + R + 30, cy - R - 30 - bt, cy - bt / 2])
        by = min(max(by, 30), H - 30 - bt)
        bx0 = rng.choice([60, 120, 200])
        bw = W - bx0 - rng.choice([60, 120, 200])
        c.rect(bx0, by, bw, bt, fill=bar[0])
        occ.append((bx0, by, bw, bt))
        desc.append(f"a horizontal {bar[1]} bar")
    elif kind == "v":
        bx = cx - side * (R + rng.choice([40, 70]))
        bx = min(max(bx, 40), W - 40 - bt)
        by, bh = rng.choice([0, 50]), rng.choice([400, 440, H])
        c.rect(bx, by, bt, bh, fill=bar[0])
        occ.append((bx, by, bt, bh))
        desc.append(f"a vertical {bar[1]} bar")
    else:
        L = rng.choice([520, 640, 760])
        c.rect(480 - L / 2, 270 - bt / 2, L, bt, fill=bar[0], rot=-side * rng.choice([30, 45]))
        occ.append((480 - L / 4, 270 - L / 4, L / 2, L / 2))
        desc.append(f"a diagonal {bar[1]} bar")

    # triangle
    if rng.random() < 0.5:
        tc = nxt()
        ts = rng.choice([90, 120, 150])
        tx, ty, _, _ = _place(rng, ts, ts * 0.87, occ)
        c.shape("tri", tx, ty, ts, ts * 0.87, fill=tc[0], rot=rng.choice([0, 0, 90, 180, 270]))
        occ.append((tx, ty, ts, ts))
        desc.append(f"{_art(tc[1])} triangle")

    # thin lines
    nl = rng.choice([0, 1, 2, 2])
    if nl:
        vertical = rng.random() < 0.5
        base = (cx + rng.choice([-1, 1]) * R * 0.5) if vertical else (cy + rng.choice([-1, 1]) * R * 0.6)
        for i in range(nl):
            o = base + i * rng.choice([14, 18])
            if vertical:
                c.line(o, 0, o, H, color=ink[0], width=3)
            else:
                c.line(0, o, W, o, color=ink[0], width=3)
        desc.append(f"thin {ink[1]} lines")

    # dots
    if rng.random() < 0.6:
        dc = rng.choice([ink, nxt()])
        n = rng.randint(3, 5)
        dr = rng.choice([9, 12, 15])
        gap = dr * 3.2
        dx, dy, _, _ = _place(rng, (n - 1) * gap + 2 * dr, 2 * dr, occ)
        for i in range(n):
            c.circle(dx + dr + i * gap, dy + dr, dr, fill=dc[0])
        desc.append(f"a row of small {dc[1]} dots")

    # small accent circle inside the main circle
    if rng.random() < 0.35 and not split:
        ac = nxt(avoid=(main,))
        c.circle(cx + side * R * 0.35, cy - R * 0.3, R * 0.28, fill=ac[0])
        desc.append(f"a small {ac[1]} circle inside it")

    style = rng.choice(["Bauhaus", "Bauhaus-style", "Bauhaus-inspired", "mid-century Bauhaus",
                        "modernist Bauhaus"])
    noun = rng.choice(["poster", "composition", "geometric poster", "abstract composition",
                       "poster art", "artwork"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice([f"{style} poster art", f"{style} geometric composition",
                        f"bauhaus shapes on {bgname}", f"{style} {noun} in {scheme_words}"])
    else:
        k = len(desc) if r > 0.55 else rng.randint(2, len(desc))
        items = desc[:1] + rng.sample(desc[1:], min(len(desc) - 1, k - 1))
        p = (_opener(rng) + _art(f"{style} {noun}") + _with(rng) + join_list(items)
             + rng.choice([f" on a {bgname} background", f" on {bgname}", f", {bgname} background"]))
        if rng.random() < 0.4:
            p += rng.choice([", flat colours", ", clean flat shapes", ", bold and minimal",
                             ", modernist", f", {scheme_words}"])
    return _finish(rng, p), c.dsl()


# ======================================================================
# 2. Mid-century geometric tiles (quarter circles, half circles ...)
# ======================================================================
TILE_SCHEMES = [
    ("#f3e9d2", "cream", [("#e0a526", "mustard"), ("#1f6f6b", "teal"), ("#c4572f", "rust"),
                          ("#22333b", "navy")], "mid-century"),
    ("#f4efe6", "cream", [("#264653", "dark teal"), ("#2a9d8f", "teal"), ("#e9c46a", "saffron"),
                          ("#f4a261", "sandy orange"), ("#e76f51", "coral")], "retro"),
    ("#f6efe6", "ivory", [("#a4503f", "terracotta"), ("#d98a5f", "peach"), ("#3f2e3e", "plum"),
                          ("#e9c9a6", "sand")], "terracotta"),
    ("#fbf5ec", "off-white", [("#e63946", "red"), ("#1d3557", "navy"), ("#457b9d", "steel blue"),
                              ("#f1c40f", "yellow")], "bold"),
    ("#efe9e1", "linen", [("#9caf88", "sage"), ("#e8b4a0", "blush"), ("#556b2f", "olive"),
                          ("#d4a373", "camel")], "earthy boho"),
    ("#1b1b2f", "midnight", [("#e43f5a", "pink-red"), ("#f9c74f", "gold"), ("#4ecdc4", "aqua"),
                             ("#f1faee", "white")], "vibrant"),
    ("#fff8f0", "white", [("#ff6b6b", "coral"), ("#ffd93d", "sunny yellow"), ("#6bcB77", "green"),
                          ("#4d96ff", "blue")], "playful"),
    ("#f2e8cf", "parchment", [("#386641", "forest green"), ("#6a994e", "leaf green"),
                              ("#bc4749", "brick red"), ("#f2a541", "amber")], "folk"),
]


def _tile_motif(c, rng, x, y, s, col, col2):
    """Draw one motif inside tile (x, y, s). Returns motif noun."""
    m = rng.choice(["quarter", "quarter", "quarter", "half", "half", "circle", "tri", "qq",
                    "arc", "hh", "tear", "ring"])
    corners = [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]
    if m == "quarter":
        k = rng.randrange(4)
        _pie(c, *corners[k], s, 90 * k, 90 * k + 90, fill=col)
        return "quarter circles"
    if m == "qq":  # two quarter circles in opposite corners
        k = rng.randrange(2)
        for j, cc in ((k, col), (k + 2, col2)):
            _pie(c, *corners[j], s / 2, 90 * j, 90 * j + 90, fill=cc)
        return "quarter circles"
    if m == "half":
        k = rng.randrange(4)
        cx, cy = [(x + s / 2, y), (x + s, y + s / 2), (x + s / 2, y + s), (x, y + s / 2)][k]
        a = [0, 90, 180, 270][k]
        _pie(c, cx, cy, s / 2, a, a + 180, fill=col)
        return "half circles"
    if m == "hh":  # a circle split into two halves
        a = rng.choice([0, 90])
        r = s * 0.4
        _pie(c, x + s / 2, y + s / 2, r, a, a + 180, fill=col)
        _pie(c, x + s / 2, y + s / 2, r, a + 180, a, fill=col2)
        return "split circles"
    if m == "circle":
        c.circle(x + s / 2, y + s / 2, s * rng.choice([0.3, 0.36, 0.42]), fill=col)
        return "circles"
    if m == "ring":
        c.shape("donut", x + s * 0.12, y + s * 0.12, s * 0.76, s * 0.76, fill=col, adj=rng.choice([14, 20]))
        return "rings"
    if m == "tri":
        flip = rng.choice([None, "h", "v", "hv"])
        c.shape("rtri", x, y, s, s, fill=col, flip=flip)
        return "triangles"
    if m == "arc":
        k = rng.randrange(4)
        r = s * 0.8
        c.shape("blkarc", *_pie_box(*corners[k], r), fill=col,
                adj=[90 * k, (90 * k + 90) % 360, 19])
        return "arcs"
    c.shape("tear", x + s * 0.12, y + s * 0.12, s * 0.76, s * 0.76,
            fill=col, rot=rng.choice([0, 90, 180, 270]))
    return "teardrops"


@register("abstract_geotiles", weight=1.0)
def gen_geotiles(rng):
    bgc, bgname, cols, mood = rng.choice(TILE_SCHEMES)
    c = Canvas()
    c.bg(bgc)
    layout = rng.choice(["full", "full", "block"])
    if layout == "full":
        s = rng.choice([180, 180, 240, 200])
        ncol, nrow = math.ceil(W / s), math.ceil(H / s)
    else:
        ncol, nrow, s = rng.choice([(4, 2, 170), (5, 3, 130), (6, 3, 120), (3, 3, 140), (4, 3, 130),
                                    (2, 2, 200)])
    ox, oy = (W - ncol * s) / 2, (H - nrow * s) / 2
    palette_ = cols[:]
    motifs = set()
    allc = [bgc] + [x[0] for x in palette_]
    tilec = allc if layout == "full" else [x[0] for x in palette_]
    above = {}
    for j in range(nrow):
        left = None
        for i in range(ncol):
            x, y = ox + i * s, oy + j * s
            choices = [cc for cc in tilec if cc != above.get(i) and cc != left] or tilec
            tb = rng.choice(choices)
            if tb != bgc:
                c.rect(x, y, s, s, fill=tb)
            above[i] = left = tb
            fg = [cc for cc in allc if cc != tb]
            col = rng.choice(fg)
            col2 = rng.choice([cc for cc in fg if cc != col])
            motifs.add(_tile_motif(c, rng, x, y, s, col, col2))
    if layout == "block" and rng.random() < 0.5:
        # soft drop shadow under the whole block
        c.lines.insert(1, f"rect {round(ox)} {round(oy)} {ncol * s} {nrow * s} fill={bgc} "
                          f"shadow=24,10,#000000@30")
    names = _named(palette_)
    rng.shuffle(names)
    shapes_ = sorted(motifs)
    rng.shuffle(shapes_)
    subj = rng.choice(["geometric tile pattern", "mid-century modern tile pattern",
                       "grid of geometric tiles", "abstract tile mosaic", "geometric pattern",
                       "modular tile design"])
    if layout == "block":
        subj = rng.choice([f"{ncol} by {nrow} grid of geometric tiles",
                           "block of geometric tiles", "geometric tile print"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice([f"{mood} geometric tiles", "mid-century quarter circle pattern",
                        f"{mood} tile pattern"])
    else:
        p = (_opener(rng) + _art(f"{mood} {subj}") + _with(rng)
             + join_list(shapes_[:rng.randint(2, 4)])
             + rng.choice([" in ", ", colours: ", ", palette of "]) + join_list(names[:4])
             + (rng.choice([f" on {bgname}", f", {bgname} background"]) if layout == "block" else ""))
    return _finish(rng, p), c.dsl()


# ======================================================================
# 3. Mondrian-style grid
# ======================================================================
MONDRIAN_SCHEMES = [
    ("#111111", "black", "#f5f1e6", [("#d62828", "red"), ("#f2c12e", "yellow"), ("#1d4e89", "blue")],
     "classic primary"),
    ("#1a1a1a", "black", "#fbfaf5", [("#e63946", "red"), ("#ffd166", "yellow"), ("#118ab2", "blue")],
     "bright primary"),
    ("#2b2d42", "charcoal", "#f1ece2", [("#e07a5f", "terracotta"), ("#f2cc8f", "sand"),
                                        ("#81b29a", "sage"), ("#3d405b", "slate")], "muted modern"),
    ("#3a3a3a", "dark grey", "#fffaf3", [("#f4a6a6", "pink"), ("#a3c4f3", "baby blue"),
                                         ("#fde68a", "butter yellow"), ("#b9fbc0", "mint")], "pastel"),
    ("#0b132b", "navy", "#f8f5ee", [("#ef476f", "pink"), ("#ffd166", "yellow"), ("#06d6a0", "green"),
                                    ("#118ab2", "blue")], "vibrant"),
    ("#222222", "black", "#efe9dd", [("#bc6c25", "ochre"), ("#606c38", "olive"), ("#283618", "dark green"),
                                     ("#dda15e", "tan")], "earthy"),
]


def _split(rng, rect, depth, out, minw=90, minh=70):
    x, y, w, h = rect
    if depth <= 0 or (w < 2 * minw and h < 2 * minh) or (depth < 3 and rng.random() < 0.18):
        out.append(rect)
        return
    vert = w / max(h, 1) > rng.uniform(0.7, 1.6)
    if vert and w >= 2 * minw:
        t = rng.choice([0.25, 0.33, 0.4, 0.5, 0.6, 0.67, 0.75])
        a = round(w * t / 10) * 10
        a = min(max(a, minw), w - minw)
        _split(rng, (x, y, a, h), depth - 1, out, minw, minh)
        _split(rng, (x + a, y, w - a, h), depth - 1, out, minw, minh)
    elif h >= 2 * minh:
        t = rng.choice([0.25, 0.33, 0.4, 0.5, 0.6, 0.67, 0.75])
        a = round(h * t / 10) * 10
        a = min(max(a, minh), h - minh)
        _split(rng, (x, y, w, a), depth - 1, out, minw, minh)
        _split(rng, (x, y + a, w, h - a), depth - 1, out, minw, minh)
    else:
        out.append(rect)


@register("abstract_mondrian", weight=0.9)
def gen_mondrian(rng):
    linec, linename, white, cols, mood = rng.choice(MONDRIAN_SCHEMES)
    c = Canvas()
    framed = rng.random() < 0.3
    lw = rng.choice([8, 10, 12, 14])
    if framed:
        bgc = rng.choice(["#e9e4da", "#d9d4c7", "#2b2b2b", "#f3efe7"])
        if bgc == linec or abs(_lum(bgc) - _lum(white)) < 0.05:
            bgc = "#cfc8b8"
        c.bg(bgc)
        fw, fh = rng.choice([(560, 420), (640, 440), (420, 420), (700, 420)])
        fx, fy = (W - fw) / 2, (H - fh) / 2
        c.rect(fx, fy, fw, fh, fill=linec, shadow=(18, 8, A("#000000", 35)))
        region = (fx + lw, fy + lw, fw - lw, fh - lw)
    else:
        c.bg(linec)
        region = (-lw, -lw, W + 2 * lw, H + 2 * lw)
        region = (0, 0, W + lw, H + lw)
    cells = []
    for _ in range(20):
        cells = []
        _split(rng, region, rng.randint(3, 5), cells)
        if 6 <= len(cells) <= 15:
            break
    # colour assignment: biggest cell white, few coloured
    order = sorted(range(len(cells)), key=lambda i: -cells[i][2] * cells[i][3])
    fills = {i: (white, None) for i in range(len(cells))}
    ncolour = min(len(cells) - 1, rng.randint(3, 5))
    cand = order[1:] if rng.random() < 0.7 else order[:]
    rng.shuffle(cand)
    used = []
    for k, i in enumerate(cand[:ncolour]):
        col = cols[k % len(cols)]
        fills[i] = col
        used.append(col)
    black = False
    if rng.random() < 0.4 and len(cells) > 6 and _lum(linec) < 0.3:  # a small black block
        free = [i for i in order[len(order) // 2:] if fills[i][1] is None]
        if free:
            fills[rng.choice(free)] = (mix(linec, "#000000", 0.1), linename)
            black = True
    for i, (x, y, w, h) in enumerate(cells):
        c.rect(x, y, w - lw, h - lw, fill=fills[i][0])
    names = _named([u for u in used if u[1]])
    r = rng.random()
    subj = rng.choice(["Mondrian-style grid composition", "De Stijl composition",
                       "Mondrian-inspired abstract grid", "neoplasticist grid painting",
                       "geometric grid of rectangles"])
    if r < 0.15:
        p = rng.choice(["mondrian style art", "De Stijl grid", f"{mood} mondrian grid"])
    else:
        p = (_opener(rng) + _art(subj) + rng.choice([" with thick ", ", bold "]) + linename
             + " lines and " + rng.choice(["blocks of ", "rectangles in ", "panels of "])
             + join_list(names) + rng.choice([f" on {color_name(white)}", ", plus lots of white space",
                                               ""]))
        if black:
            p += rng.choice([f", one small {linename} block", f" and a {linename} square"])
        if framed:
            p += rng.choice([", framed on a plain wall", ", as a framed canvas with a soft shadow",
                             ", framed print"])
        if rng.random() < 0.4:
            p += f", {mood} palette"
    return _finish(rng, p), c.dsl()


# ======================================================================
# 4. Soft gradient mesh blobs (modern wallpaper)
# ======================================================================
MESH_SCHEMES = [
    ("#0b0b1e", "dark navy", ["#ff3cac", "#784ba0", "#2b86c5", "#00d4ff"], "pink, violet and blue"),
    ("#0d0d12", "near black", ["#ff6a00", "#ee0979", "#7f00ff", "#ffb88c"], "orange, magenta and purple"),
    ("#fbf7f2", "warm white", ["#ffafcc", "#a2d2ff", "#b9fbc0", "#ffd6a5", "#cdb4db"], "pastel"),
    ("#fdf6f0", "cream", ["#ff9a8b", "#ff6a88", "#ffd36e", "#f6a5c0"], "peach, pink and gold"),
    ("#0a1a2f", "deep blue", ["#00f5a0", "#00d9f5", "#5b5fff", "#0072ff"], "aqua, teal and blue"),
    ("#120c1f", "dark purple", ["#c471f5", "#fa71cd", "#4facfe", "#f5576c"], "neon violet and pink"),
    ("#eef3f7", "pale grey", ["#89f7fe", "#66a6ff", "#a18cd1", "#fbc2eb"], "cool blue and lilac"),
    ("#1b1b1b", "charcoal", ["#f9d423", "#ff4e50", "#fc913a", "#ff8a5c"], "warm sunset"),
    ("#06141b", "dark teal", ["#11998e", "#38ef7d", "#1d6fa3", "#a8e063"], "green aurora"),
    ("#f4f1ff", "lavender white", ["#7f7fd5", "#86a8e7", "#91eae4", "#e0c3fc"], "periwinkle and aqua"),
]


@register("abstract_mesh", weight=1.1)
def gen_mesh(rng):
    if rng.random() < 0.25:
        base = rng.uniform(0, 360)
        dark = rng.random() < 0.55
        bgc = hsl(base + 200, 0.45, 0.08) if dark else hsl(base, 0.35, 0.96)
        cols = [hsl(base + d, rng.uniform(0.75, 0.95), rng.uniform(0.55, 0.65) if dark else rng.uniform(0.68, 0.78))
                for d in rng.choice([(0, 30, 60, 90), (0, 40, 180, 220), (0, -30, 30, 150), (0, 25, -25, 50)])]
        bgname = "dark" if dark else "light"
        words = join_list(_named([(x, color_name(x)) for x in cols])[:3])
    else:
        bgc, bgname, cols, words = rng.choice(MESH_SCHEMES)
        cols = cols[:]
    dark = _lum(bgc) < 0.3
    c = Canvas()
    c.bg(lin(rng.choice([0, 45, 90, 135]), bgc, mix(bgc, rng.choice(cols), 0.3 if dark else 0.35)))
    rng.shuffle(cols)
    n = rng.randint(5, 7)
    pts = _poisson(rng, n, 230, -40, -40, W + 40, H + 40, tries=80)
    while len(pts) < n:
        pts.append((rng.uniform(0, W), rng.uniform(0, H)))
    for k, (x, y) in enumerate(pts):
        col = cols[k % len(cols)]
        if rng.random() < 0.5:
            rx = rng.uniform(300, 430)
            ry = rx * rng.uniform(0.6, 1.0)
            c.ell(x, y, rx, ry, fill=A(col, rng.randint(85, 100)), soft=rng.randint(110, 150),
                  rot=rng.randint(0, 179))
        else:
            r = rng.uniform(260, 400)
            c.circle(x, y, r, fill=rad((col, 0), (A(col, 70), 30), (A(col, 0), 70)))
    # a couple of bright highlights keep it lively
    for _ in range(rng.randint(0, 2)):
        x, y = rng.uniform(150, 810), rng.uniform(100, 440)
        col = lighten(rng.choice(cols), 0.3)
        c.circle(x, y, rng.uniform(140, 220), fill=rad((A(col, 85), 0), (A(col, 0), 70)))
    extras = []
    # optional focal element
    f = rng.random()
    if f < 0.3:
        cw, ch = rng.choice([(520, 300), (440, 280), (600, 320)])
        c.shape("rrect", (W - cw) / 2, (H - ch) / 2, cw, ch, adj=rng.choice([8, 10, 14]),
                fill=A("#ffffff", 14 if dark else 30), stroke=A("#ffffff", 45 if dark else 80), sw=1.5,
                shadow=(30, 10, A("#000000", 25 if dark else 10)))
        extras.append("a frosted glass card in the centre")
    elif f < 0.5:
        r0 = rng.choice([150, 180, 210])
        ring = A("#ffffff", 55 if dark else 85)
        for i in range(rng.randint(2, 4)):
            c.circle(480, 270, r0 + i * 34, fill="none", stroke=A("#ffffff", (55 if dark else 85) - i * 12),
                     sw=1.5)
        extras.append("thin concentric white rings")
        del ring
    elif f < 0.62:
        orb = rng.choice(cols)
        c.circle(rng.choice([330, 480, 630]), 270, rng.choice([110, 140]),
                 fill=lin(135, lighten(orb, 0.5), orb, darken(orb, 0.3)),
                 shadow=(40, 16, A("#000000", 30)))
        extras.append("a glossy gradient sphere")
    if rng.random() < 0.3 and dark:
        for (x, y) in _poisson(rng, rng.randint(6, 12), 60):
            c.circle(x, y, rng.choice([1.5, 2, 2.5]), fill=A("#ffffff", rng.randint(50, 90)))
        extras.append("tiny sparkles")
    subj = rng.choice(["soft gradient mesh background", "blurred gradient blob wallpaper",
                       "aurora-style gradient background", "abstract mesh gradient",
                       "dreamy blurred colour blobs", "modern fluid gradient wallpaper"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice(["mesh gradient", "blurry gradient wallpaper", f"{words} gradient blobs"])
    else:
        p = _opener(rng) + _art(subj) + rng.choice([" in ", " with blended ", ", colours: "]) + words
        p += rng.choice([f" on {_art(bgname)} base" if bgname not in ("dark", "light") else f" on a {bgname} base",
                         f", {bgname} background", ""])
        if extras:
            p += rng.choice([" and ", ", plus ", " with "]) + join_list(extras)
    return _finish(rng, p), c.dsl()


# ======================================================================
# 5. Concentric rings / op-art / rainbow arches
# ======================================================================
def _f(v):
    """Compact float formatting for adj values."""
    v = round(v, 1)
    return str(int(v)) if v == int(v) else str(v)


def _blkarc(c, cx, cy, r, a0, a1, thick, fill, **kw):
    """Block arc of outer radius r and band thickness `thick` (exact, via decimal adj)."""
    extra = Canvas._attrs(**kw)
    c.add(f"blkarc {round(cx - r)} {round(cy - r)} {round(2 * r)} {round(2 * r)} fill={fill} "
          f"adj={a0 % 360},{a1 % 360},{_f(thick / (2 * r) * 100)}{extra}")


RING_SCHEMES = [
    ("#f3ead8", "cream", ["#e07a5f", "#f2cc8f", "#81b29a", "#3d405b"], "earthy retro"),
    ("#fbf3e4", "ivory", ["#c8553d", "#f28f3b", "#ffd5c2", "#588b8b"], "warm boho"),
    ("#f6efe6", "off-white", ["#a4503f", "#d98a5f", "#e9c9a6", "#8c9a7b", "#3f2e3e"], "terracotta"),
    ("#10131c", "black", ["#ff3864", "#2de2e6", "#f6019d", "#ffd319"], "neon"),
    ("#0f1c3f", "navy", ["#e07a8f", "#f9c6a8", "#8e4a7f", "#ffd166"], "dusky"),
    ("#fffdf7", "white", ["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"], "retro 70s"),
    ("#1f2421", "charcoal", ["#dce1de", "#9cc5a1", "#49a078", "#216869"], "green"),
]


@register("abstract_rings", weight=1.0)
def gen_rings(rng):
    mode = rng.choice(["tunnel", "targets", "rainbow", "split", "corners", "tunnel", "rainbow"])
    bgc, bgname, cols, mood = rng.choice(RING_SCHEMES)
    c = Canvas()
    c.bg(bgc)
    cols = cols[:]
    rng.shuffle(cols)
    if mode == "tunnel":
        n = rng.randint(9, 15)
        h0 = rng.uniform(0, 360)
        dh = rng.choice([-1, 1]) * rng.uniform(30, 100)
        sat = rng.uniform(0.55, 0.85)
        l0, l1 = rng.choice([(0.18, 0.78), (0.8, 0.22), (0.3, 0.85), (0.15, 0.6)])
        ramp = [hsl(h0 + dh * t, sat, l0 + (l1 - l0) * t) for t in (i / (n - 1) for i in range(n))]
        c0, c1 = ramp[0], ramp[-1]
        c.lines[0] = f"bg {c0}"
        bgname = color_name(c0)
        x0, y0 = 480, 270
        x1, y1 = 480 + rng.uniform(-260, 260), 270 + rng.uniform(-130, 130)
        rmax = rng.choice([560, 620])
        alt = rng.random() < 0.4
        if alt:
            ca, cb = (bgc, cols[0]) if _lum(bgc) > 0.5 else (cols[0], cols[1])
        for i in range(n):
            t = i / (n - 1)
            r = rmax * (1 - t) ** 1.25 + 14
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            col = (ca if i % 2 == 0 else cb) if alt else ramp[i]
            c.circle(x, y, r, fill=col)
        if alt:
            p_detail = f"alternating {color_name(ca)} and {color_name(cb)} concentric circles drifting off-centre"
        else:
            p_detail = (f"{n} nested circles shading from {color_name(c0)} to {color_name(c1)}, "
                        "drifting off-centre like a tunnel")
        subj = rng.choice(["op-art tunnel of concentric circles", "hypnotic concentric circle tunnel",
                           "abstract circle tunnel"])
        short = "concentric circle tunnel"
    elif mode == "targets":
        k = rng.randint(3, 5)
        pts = _poisson(rng, k, 230, 120, 100, 840, 440, tries=80)
        nr = 0
        for (x, y) in pts:
            R = rng.choice([110, 140, 170, 200])
            m = rng.randint(3, 5)
            cs = rng.sample(cols, min(len(cols), 3))
            for i in range(m):
                r = R * (1 - i / m)
                c.circle(x, y, r, fill=cs[i % len(cs)] if i % 2 == 0 or rng.random() < 0.5 else bgc,
                         shadow=(16, 6, A("#000000", 22)) if i == 0 else None)
                nr += 1
                if nr > 22:
                    break
        p_detail = f"{len(pts)} overlapping concentric target circles in {join_list(_named([(x, color_name(x)) for x in cols])[:3])}"
        subj = rng.choice(["retro concentric circle composition", "mid-century target circles pattern",
                           "abstract bullseye circles"])
        short = "retro target circles"
    elif mode == "rainbow":
        groups = rng.choice([1, 1, 2, 3])
        n = rng.randint(4, 6) if groups == 1 else rng.randint(3, 5)
        band = rng.choice([22, 28, 34]) if groups == 1 else rng.choice([16, 20, 24])
        gap = rng.choice([0, 6, 10])
        R = n * (band + gap) + rng.choice([40, 70])
        centres = {1: [(480, 430)], 2: [(300, 400), (660, 400)], 3: [(200, 360), (480, 430), (760, 360)]}[groups]
        if groups == 1:
            R = max(R, rng.choice([240, 280]))
            band = (R - rng.choice([50, 80])) / n - gap
        for g, (x, y) in enumerate(centres):
            Rg = R * (1 if groups == 1 or g % 2 == 0 else 0.85)
            for i in range(n):
                r = Rg - i * (band + gap)
                _blkarc(c, x, y, r, 180, 0, band, cols[(i + g) % len(cols)])
        if rng.random() < 0.5:
            c.rect(0, max(y for _, y in centres), W, H, fill=mix(bgc, cols[-1], 0.18))
            ground = True
        else:
            ground = False
        names = _named([(x, color_name(x)) for x in cols])
        p_detail = (f"{'a' if groups == 1 else groups} {'rainbow' if groups == 1 else 'rainbows'} "
                    f"of {n} nested arches in {join_list(names[:4])}" + (" above a horizon band" if ground else ""))
        subj = rng.choice(["boho rainbow arches", "minimal rainbow arch art", "mid-century rainbow print",
                           "Scandinavian boho rainbow"])
        short = "boho rainbow"
    elif mode == "split":
        n = rng.randint(7, 11)
        ca, cb = rng.choice([("#111111", "#f4f1ea"), (cols[0], bgc), ("#1d1d1b", cols[0])])
        c.lines[0] = f"bg {cb}"
        bgname = color_name(cb)
        R = 250
        shift = rng.choice([40, 60, 80])
        ang = rng.choice([0, 90, 45, 135])
        dx, dy = shift / 2 * math.cos(math.radians(ang)), shift / 2 * math.sin(math.radians(ang))
        for i in range(n):
            r = R * (1 - i / n)
            col = ca if i % 2 == 0 else cb
            _pie(c, 480 - dx, 270 - dy, r, ang + 180, ang, fill=col)
            _pie(c, 480 + dx, 270 + dy, r, ang, ang + 180, fill=col)
        p_detail = (f"{color_name(ca)} and {color_name(cb)} concentric half circles offset against each other")
        subj = rng.choice(["op-art composition", "optical illusion of shifted half rings",
                           "Vasarely-style op art"])
        short = "op art rings"
    else:  # corners: quarter rings radiating from two opposite corners
        n = rng.randint(5, 8)
        corners = rng.choice([((0, 0), (W, H)), ((W, 0), (0, H))])
        R = rng.choice([420, 480, 520])
        for (x, y) in corners:
            a0 = {(0, 0): 0, (W, 0): 90, (W, H): 180, (0, H): 270}[(x, y)]
            cs = cols[:]
            rng.shuffle(cs)
            for i in range(n):
                r = R * (1 - i / n)
                _pie(c, x, y, r, a0, a0 + 90, fill=cs[i % len(cs)])
        names = _named([(x, color_name(x)) for x in cols])
        p_detail = f"concentric quarter circles radiating from two opposite corners in {join_list(names[:4])}"
        subj = rng.choice(["mid-century concentric arcs", "retro quarter-circle rings",
                           "abstract corner arcs composition"])
        short = "retro corner arcs"
    r = rng.random()
    if r < 0.15:
        p = rng.choice([short, f"{mood} {short}"])
    else:
        sub2 = f"{mood} {subj}" if rng.random() < 0.5 and mood.split()[0] not in subj else subj
        p = _opener(rng) + _art(sub2) + _with(rng) + p_detail
        if rng.random() < 0.7:
            p += rng.choice([f" on {bgname}", f", {bgname} background", f" on a {bgname} backdrop"])
    return _finish(rng, p), c.dsl()


# ======================================================================
# 6. Mandala / rosette
# ======================================================================
MANDALA_SCHEMES = [
    ("#14112b", "deep indigo", ["#f6c453", "#f08a4b", "#d64f6a", "#8e4a9e", "#3fb8af"], "jewel-toned", True),
    ("#0e1a24", "midnight", ["#e9c46a", "#2a9d8f", "#e76f51", "#f4a261", "#a8dadc"], "warm and teal", True),
    ("#f5eee2", "cream", ["#c8553d", "#f28f3b", "#588b8b", "#2f4858", "#ffd5c2"], "folk", False),
    ("#fdf6ec", "ivory", ["#e07a5f", "#3d405b", "#81b29a", "#f2cc8f", "#d4a5a5"], "earthy", False),
    ("#0b0b0b", "black", ["#ffd700", "#ffb347", "#ff6f61", "#ffe9a8", "#c0a060"], "gold", True),
    ("#1b263b", "navy", ["#e0e1dd", "#a9d6e5", "#61a5c2", "#f2b880", "#ffffff"], "icy blue and peach", True),
    ("#fff5f7", "blush", ["#ff8fab", "#fb6f92", "#c9184a", "#ffc2d1", "#590d22"], "pink", False),
]


@register("abstract_mandala", weight=1.0)
def gen_mandala(rng):
    bgc, bgname, cols, mood, dark = rng.choice(MANDALA_SCHEMES)
    c = Canvas()
    if dark:
        c.bg(rad(mix(bgc, cols[0], 0.18), bgc))
    else:
        c.bg(bgc)
    cx = rng.choice([480, 480, 480, 300, 660])
    cy = 270
    S = rng.choice([245, 255])
    cols = cols[:]
    rng.shuffle(cols)
    ci = [0]

    def col():
        v = cols[ci[0] % len(cols)]
        ci[0] += 1
        return v

    desc = []
    # halo
    if dark and rng.random() < 0.6:
        c.circle(cx, cy, S * 1.05, fill=rad((A(cols[0], 35), 0), (A(cols[0], 0), 70)))
        desc.append("a soft glow")
    elif not dark and rng.random() < 0.5:
        c.circle(cx, cy, S, fill=mix(bgc, cols[-1], 0.15))
        desc.append("a pale backing disc")
    n = rng.choice([8, 8, 10, 12, 12, 16])
    dots = rng.random() < (0.6 if n <= 12 else 0.0)
    step = 360 / n
    # outer spiky / petal ring
    outer = rng.choice(["petal", "spike", "tear", "dot"])
    tear_dir = rng.choice([45, 225])
    oc = col()
    L = S * 0.36
    d = S - L / 2
    wid = 2 * math.pi * d / n * rng.uniform(0.45, 0.7)
    for i in range(n):
        th = i * step - 90
        x, y = cx + d * math.cos(math.radians(th)), cy + d * math.sin(math.radians(th))
        if outer == "petal":
            c.ell(x, y, wid / 2, L / 2, fill=oc, rot=th + 90)
        elif outer == "spike":
            c.shape_c("tri", x, y, wid, L, fill=oc, rot=th + 90)
        elif outer == "tear":
            c.shape_c("tear", x, y, L * 0.7, L * 0.7, fill=oc, rot=th + tear_dir)
        else:
            c.circle(x, y, min(wid, L) * 0.42, fill=oc)
    desc.append({"petal": f"{n} {color_name(oc)} outer petals", "spike": f"{n} {color_name(oc)} pointed spikes",
                 "tear": f"{n} {color_name(oc)} teardrops pointing {'outward' if tear_dir == 45 else 'inward'}", "dot": f"a ring of {n} {color_name(oc)} dots"}[outer])
    # ring
    rc = col()
    rr = S * 0.66
    if rng.random() < 0.5:
        c.circle(cx, cy, rr, fill="none", stroke=rc, sw=rng.choice([3, 4, 6]))
        desc.append(f"a thin {color_name(rc)} ring")
    else:
        c.circle(cx, cy, rr, fill=rc)
        desc.append(f"a {color_name(rc)} disc")
    # spirograph flower layers: k ellipses through the centre give 2k petals
    layers = rng.randint(1, 2)
    k = n // 2
    for li in range(layers):
        fc = col()
        Lr = S * (0.62 - 0.2 * li)
        wr = Lr * rng.uniform(0.22, 0.34)
        off = (step / 2) * (li % 2) + (0 if outer != "petal" else step / 2)
        op = rng.choice([100, 100, 80]) if li == 0 else 100
        for j in range(k):
            c.ell(cx, cy, Lr, wr, fill=A(fc, op), rot=off + j * 180 / k,
                  stroke=A(bgc, 60) if rng.random() < 0.0 else None)
        desc.append(f"{'a' if li == 0 else 'an inner'} {2 * k}-petal {color_name(fc)} flower")
    # dot ring
    if dots:
        dc = col()
        dr = S * 0.27
        for i in range(n):
            th = i * step + step / 2 - 90
            c.circle(cx + dr * math.cos(math.radians(th)), cy + dr * math.sin(math.radians(th)),
                     S * 0.028, fill=dc)
        desc.append(f"a ring of small {color_name(dc)} dots")
    # centre
    cc = col()
    center = rng.choice(["star", "disc", "sun"])
    if center == "star":
        c.shape_c(rng.choice(["star8", "star12"]), cx, cy, S * 0.36, S * 0.36, fill=cc, adj=rng.choice([30, 38]))
        c.circle(cx, cy, S * 0.07, fill=col())
        desc.append(f"a {color_name(cc)} star at the centre")
    elif center == "sun":
        c.circle(cx, cy, S * 0.16, fill=cc)
        c.circle(cx, cy, S * 0.1, fill=bgc)
        c.circle(cx, cy, S * 0.06, fill=col())
        desc.append(f"a {color_name(cc)} bullseye centre")
    else:
        c.circle(cx, cy, S * 0.14, fill=lin(90, lighten(cc, 0.3), cc) if dark else cc,
                 glow=(14, A(cc, 50)) if dark else None)
        desc.append(f"a {'glowing ' if dark else ''}{color_name(cc)} centre")
    subj = rng.choice(["mandala", "geometric mandala", "radial rosette", "symmetrical mandala",
                       "flower mandala", "decorative rosette"])
    rr_ = rng.random()
    if rr_ < 0.15:
        p = rng.choice([f"{mood} mandala", f"mandala on {bgname}", "geometric rosette"])
    else:
        kk = rng.randint(2, len(desc))
        p = (_opener(rng) + _art(f"{mood} {subj}") + _with(rng) + join_list(rng.sample(desc, kk))
             + rng.choice([f" on {bgname}", f", {bgname} background", f" on a {bgname} backdrop", ""]))
        if cx != 480:
            p += rng.choice([", placed off-centre", f", set to the {'left' if cx < 480 else 'right'}"])
    return _finish(rng, p), c.dsl()


# ======================================================================
# 7. Sunburst / rays
# ======================================================================
SUN_SCHEMES = [
    # bg, ray colour, sun colours outer->inner, ground, mood
    ("#f4e3c1", "#ecd3a2", ["#dc2f02", "#f48c06", "#ffba08"], "#9d0208", "retro orange"),
    ("#fde4cf", "#f9d0ad", ["#ee5253", "#ff9f43", "#feca57"], "#5f27cd", "coral and gold"),
    ("#1a1033", "#2a1a52", ["#ff2975", "#ff6ec7", "#ffd319"], "#8c1eff", "synthwave"),
    ("#e9f1f7", "#d3e3f0", ["#1d3557", "#457b9d", "#a8dadc"], "#e63946", "nautical blue"),
    ("#f2e8cf", "#e8d7ad", ["#bc4749", "#e76f51", "#f2a541"], "#386641", "vintage"),
    ("#0b2545", "#163463", ["#f95738", "#ee964b", "#f4d35e"], "#faf0ca", "deep blue and gold"),
    ("#fff1e6", "#fadadd", ["#b5838d", "#e5989b", "#ffcdb2"], "#6d6875", "dusty rose"),
    ("#fefae0", "#f3edc8", ["#bc6c25", "#dda15e", "#f6d186"], "#606c38", "earthy ochre"),
    ("#0d1b2a", "#1b2a3d", ["#e0e1dd", "#f2e9c9", "#fff8e1"], "#415a77", "moonlit"),
]


@register("abstract_sunburst", weight=1.0)
def gen_sunburst(rng):
    b1, b2, suns, ground, mood = rng.choice(SUN_SCHEMES)
    dark = _lum(b1) < 0.3
    c = Canvas()
    c.bg(b1)
    mode = rng.choice(["centre", "rising", "corner", "centre", "rising"])
    if mode == "centre":
        cx, cy = rng.choice([(480, 270), (480, 270), (320, 270), (640, 270)])
    elif mode == "rising":
        cx, cy = 480, rng.choice([400, 430, 460])
    else:
        cx, cy = rng.choice([(0, H), (W, H), (0, 0), (W, 0)])
    n = rng.choice([12, 16, 18, 20, 24])
    step = 360 / n
    R = 1150
    fade = rng.random() < 0.35
    rayc = b2 if not fade else lighten(suns[-1], 0.2)
    off = rng.uniform(0, step)
    for i in range(n):
        a0 = off + i * step
        fill = rad((A(rayc, 55 if dark else 75), 0), (A(rayc, 0), 62)) if fade else rayc
        c.shape("pie", *_pie_box(cx, cy, R), fill=fill, adj=[round(a0) % 360, round(a0 + step / 2) % 360])
    desc = [f"{n} {'fading ' if fade else ''}{color_name(rayc)} rays"]
    sr = rng.choice([150, 170, 190]) if mode != "corner" else rng.choice([230, 270])
    # ring around (behind the sun)
    if rng.random() < 0.4:
        rc = suns[0]
        c.circle(cx, cy, sr + rng.choice([24, 34]), fill="none", stroke=rc, sw=rng.choice([3, 5]))
        desc.append(f"a thin {color_name(rc)} ring")
    k = rng.randint(2, 3)
    sun_cols = suns[-k:] if rng.random() < 0.5 else suns[:k]
    names = []
    for i, col in enumerate(sun_cols):
        r = sr * (1 - i / (k + 0.4))
        glow = (30, A(col, 45)) if i == 0 and dark else None
        c.circle(cx, cy, r, fill=col, glow=glow)
        names.append(color_name(col))
    desc.append(f"a sun of {k} concentric discs in {join_list(_named([(None, x) for x in names]))}")
    # stripes cutting the lower part of a rising sun (retro sunset look)
    if mode == "rising":
        if rng.random() < 0.6:
            y, h = cy - sr * 0.62, 4
            while y + h < cy:
                hw = math.sqrt(max(0, sr * sr - (cy - y) ** 2))
                c.rect(cx - hw, y, 2 * hw, h, fill=b1)
                y += h + rng.choice([12, 14])
                h += rng.choice([3, 4])
            desc.append("horizontal stripes slicing the lower half of the sun")
        c.rect(0, cy, W, H - cy, fill=ground)
        desc.append(f"a {color_name(ground)} horizon band")
    where = {"centre": "radiating from the centre" if cx == 480 else "radiating from an off-centre point",
             "rising": "rising over a flat horizon", "corner": "radiating from a corner"}[mode]
    subj = rng.choice(["sunburst", "sunburst", "radiating sunburst pattern", "sunray background",
                       "sun rays design"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice([f"{mood} sunburst", "retro sun rays", f"{mood} sunray background"])
    else:
        p = (_opener(rng) + _art(f"{mood} {subj}") + f" {where}" + _with(rng)
             + join_list(desc[:1] + rng.sample(desc[1:], rng.randint(1, len(desc) - 1))))
        if rng.random() < 0.5:
            p += f" on a {color_name(b1)} background"
    return _finish(rng, p), c.dsl()


# ======================================================================
# 8. Isometric blocks
# ======================================================================
ISO_SCHEMES = [
    ("#eef1f6", "#d9dfeb", ["#5b6cff", "#ff6b8b", "#ffc145", "#2ec4b6"], "bright"),
    ("#f6efe6", "#eadfce", ["#e07a5f", "#3d405b", "#81b29a", "#f2cc8f"], "earthy"),
    ("#151726", "#1f2236", ["#7f5af0", "#2cb67d", "#ff8906", "#e53170"], "neon"),
    ("#f2f6f5", "#dfe9e6", ["#14746f", "#36b9a0", "#99e2b4", "#f9a03f"], "mint"),
    ("#fdf0f3", "#f5dbe2", ["#ff8fab", "#a2d2ff", "#cdb4db", "#ffd6a5"], "pastel"),
    ("#10172a", "#1b2540", ["#38bdf8", "#818cf8", "#f472b6", "#facc15"], "cyber"),
]


@register("abstract_isometric", weight=1.0)
def gen_isometric(rng):
    bgc, floorc, cols, mood = rng.choice(ISO_SCHEMES)
    dark = _lum(bgc) < 0.3
    c = Canvas()
    c.bg(lin(90, lighten(bgc, 0.06), bgc))
    mode = rng.choice(["city", "city", "stairs", "voxel"])
    blocks = []  # (i, j, h)
    mono = rng.random() < 0.35
    accent = rng.choice(cols)
    base = rng.choice([x for x in cols if x != accent])
    if mode == "city":
        g = rng.choice([3, 3, 4])
        cells = [(i, j) for i in range(g) for j in range(g)]
        rng.shuffle(cells)
        for (i, j) in cells[:rng.randint(5, 8)]:
            blocks.append((i, j, rng.choice([1, 1, 2, 2, 3, 4])))
    elif mode == "stairs":
        g = rng.choice([4, 5])
        for i in range(g):
            blocks.append((i, 0, g - i))
        for j in range(1, min(g, 4)):
            blocks.append((0, j, max(1, g - j - 1)))
    else:
        g = 3
        cells = [(i, j) for i in range(3) for j in range(3)]
        rng.shuffle(cells)
        for (i, j) in cells[:rng.randint(5, 7)]:
            blocks.append((i, j, rng.choice([1, 2, 3]) if i + j < 3 else 1))
    maxh = max(b[2] for b in blocks)
    pad = 0.4
    u = min(400 / (g + 2 * pad + maxh), 640 / (2 * (g + 2 * pad) * 0.866))
    cosu, sinu = u * math.cos(math.radians(30)), u * 0.5
    total_h = (g + 2 * pad) * u + maxh * u
    ox = 480
    oy = 270 - total_h / 2 + maxh * u + pad * sinu * 0

    def pt(i, j, k):
        return (ox + (i - j) * cosu, oy + (i + j) * sinu - k * u)

    floor = rng.random() < 0.75
    if floor:
        fc = floorc if not dark else lighten(bgc, 0.1)
        fl = [pt(-pad, -pad, 0), pt(g + pad, -pad, 0), pt(g + pad, g + pad, 0), pt(-pad, g + pad, 0)]
        c.poly(fl, fill=fc, shadow=(30, 14, A("#000000", 45 if dark else 18)))
    blocks.sort(key=lambda b: (b[0] + b[1], b[0]))
    used = []
    for (i, j, h) in blocks:
        if mono:
            col = accent if (h == maxh and accent not in used) else base
        else:
            col = cols[(i * 3 + j * 2 + h) % len(cols)]
        used.append(col)
        top = [pt(i, j, h), pt(i + 1, j, h), pt(i + 1, j + 1, h), pt(i, j + 1, h)]
        left = [pt(i + 1, j, h), pt(i + 1, j + 1, h), pt(i + 1, j + 1, 0), pt(i + 1, j, 0)]
        right = [pt(i + 1, j + 1, h), pt(i, j + 1, h), pt(i, j + 1, 0), pt(i + 1, j + 1, 0)]
        c.poly(left, fill=darken(col, 0.28))
        c.poly(right, fill=darken(col, 0.1))
        c.poly(top, fill=lighten(col, 0.25))
    names = _named([(x, color_name(x)) for x in dict.fromkeys(used)])
    subj = {"city": rng.choice(["isometric city of blocks", "isometric block towers",
                                "abstract isometric skyline of cubes"]),
            "stairs": rng.choice(["isometric staircase of blocks", "isometric stepped pyramid",
                                  "isometric steps sculpture"]),
            "voxel": rng.choice(["isometric voxel cluster", "isometric cube stack",
                                 "isometric 3D blocks"])}[mode]
    r = rng.random()
    if r < 0.15:
        p = rng.choice(["isometric cubes", f"{mood} isometric blocks", "isometric 3d shapes"])
    else:
        mono_used = mono and len(set(used)) > 1
        cdesc = (f"{color_name(base)} blocks with one {color_name(accent)} accent" if mono_used
                 else f"blocks in {join_list(names[:4])}")
        p = (_opener(rng) + _art(f"{mood} {subj}") + _with(rng) + cdesc
             + rng.choice([", shaded light top and darker sides", ", three-tone shading", ""])
             + (rng.choice([" on a floating floor tile", ", standing on an isometric platform"]) if floor else "")
             + rng.choice([f", {color_name(bgc)} background", ""]))
    return _finish(rng, p), c.dsl()


# ======================================================================
# 9. Circle packing
# ======================================================================
PACK_SCHEMES = [
    ("#f4efe6", "cream", ["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"], "retro", False),
    ("#0f1020", "midnight", ["#ff5d8f", "#ffd166", "#06d6a0", "#118ab2", "#9b5de5"], "vivid", True),
    ("#fdf6ec", "ivory", ["#f4a6a6", "#a3c4f3", "#fde68a", "#b9fbc0", "#cdb4db"], "pastel", False),
    ("#111111", "black", ["#f8f9fa", "#adb5bd", "#6c757d", "#e63946"], "monochrome with a red accent", True),
    ("#eaf4f4", "pale aqua", ["#0b3d3a", "#14746f", "#36b9a0", "#99e2b4", "#f9a03f"], "teal and mint", False),
    ("#1d1a2f", "dark plum", ["#f72585", "#b5179e", "#7209b7", "#4361ee", "#4cc9f0"], "neon gradient", True),
    ("#f6efe6", "off-white", ["#a4503f", "#d98a5f", "#e9c9a6", "#3f2e3e", "#8c9a7b"], "terracotta", False),
]


def _pack(rng, region, n, rmin, rmax, gap=4):
    kind, a, b, cc = region
    circles = []
    for _ in range(n):
        best = None
        for _t in range(400):
            if kind == "disc":
                ang = rng.uniform(0, 2 * math.pi)
                rr = cc * math.sqrt(rng.random())
                x, y = a + rr * math.cos(ang), b + rr * math.sin(ang)
                lim = cc - math.hypot(x - a, y - b) - gap
            else:
                x, y = rng.uniform(0, W), rng.uniform(0, H)
                lim = rmax if kind == "bleed" else min(x, y, W - x, H - y) - gap - 10
            for (px, py, pr) in circles:
                lim = min(lim, math.hypot(x - px, y - py) - pr - gap)
                if lim < rmin:
                    break
            if lim >= rmin and (best is None or lim > best[2]):
                best = (x, y, lim)
        if best is None:
            break
        x, y, lim = best
        circles.append((x, y, min(lim, rmax * rng.uniform(0.85, 1.0))))
    return circles


@register("abstract_circlepack", weight=1.0)
def gen_circlepack(rng):
    bgc, bgname, cols, mood, dark = rng.choice(PACK_SCHEMES)
    c = Canvas()
    c.bg(rad(lighten(bgc, 0.06), bgc) if dark else bgc)
    region_kind = rng.choice(["bleed", "frame", "disc", "disc"])
    if region_kind == "disc":
        R = rng.choice([240, 250])
        cx = rng.choice([480, 480, 330, 630])
        region = ("disc", cx, 270, R)
        if rng.random() < 0.5:
            c.circle(cx, 270, R + 12, fill=mix(bgc, cols[0], 0.12))
    else:
        region = (region_kind, 0, 0, 0)
    style = rng.choice(["flat", "flat", "sphere", "rings"]) if dark else rng.choice(["flat", "flat", "rings"])
    n = rng.randint(30, 38) if style != "sphere" else rng.randint(20, 26)
    rmax = region[3] * rng.uniform(0.3, 0.42) if region_kind == "disc" else rng.choice([100, 120, 140])
    circles = _pack(rng, region, n, rmin=rng.choice([9, 11, 13]), rmax=rmax, gap=rng.choice([3, 4, 6]))
    weights = [3, 2, 2, 1, 1][:len(cols)]
    extra_budget = 10
    for (x, y, r) in circles:
        col = rng.choices(cols, weights=weights[:len(cols)])[0]
        if style == "sphere":
            c.circle(x, y, r, fill=lin(135, lighten(col, 0.35), col, darken(col, 0.35)))
        elif style == "rings" and r > 22 and extra_budget > 0 and rng.random() < 0.45:
            extra_budget -= 1
            c.circle(x, y, r, fill=col)
            inner = rng.choice([x2 for x2 in cols if x2 != col])
            if rng.random() < 0.5:
                c.circle(x, y, r * 0.55, fill=inner)
            else:
                c.circle(x, y, r * 0.62, fill="none", stroke=bgc, sw=max(2, r * 0.08))
        else:
            c.circle(x, y, r, fill=col)
    names = _named([(x, color_name(x)) for x in cols])
    where = {"bleed": "filling the whole slide and bleeding off the edges",
             "frame": "filling the slide", "disc": "packed inside one big circle"}[region_kind]
    look = {"flat": "flat", "sphere": "glossy gradient", "rings": "flat, some with inner rings or dots,"}[style]
    subj = rng.choice(["circle packing", "circle packing composition", "packed circles pattern",
                       "abstract circle packing art", "packed bubbles design"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice([f"{mood} circle packing", "circle packing art", f"packed circles on {bgname}"])
    else:
        p = (_opener(rng) + _art(subj) + f" of {len(circles)} {look} circles {where}"
             + rng.choice([" in ", ", colours: ", ", palette: "]) + join_list(names[:5])
             + rng.choice([f", {bgname} background", f" on {bgname}", ""]))
    return _finish(rng, p), c.dsl()


# ======================================================================
# 10. Memphis pattern
# ======================================================================
MEMPHIS_SCHEMES = [
    ("#fff4e6", "cream", ["#ff6f91", "#ffc75f", "#00c2a8", "#845ec2", "#2c73d2"], "#1a1a1a"),
    ("#ffe5ec", "pale pink", ["#ff4d6d", "#3a86ff", "#ffbe0b", "#06d6a0", "#8338ec"], "#1b1b1b"),
    ("#e0f7f4", "mint", ["#ff6b6b", "#ffd93d", "#6c5ce7", "#ff9ff3", "#1dd1a1"], "#222222"),
    ("#fdf0c8", "butter yellow", ["#ef476f", "#118ab2", "#06d6a0", "#073b4c", "#f78c6b"], "#111111"),
    ("#1d1d2c", "dark navy", ["#ff5d8f", "#ffd166", "#4ee6c9", "#9b8cff", "#ffffff"], "#ffffff"),
    ("#ede7ff", "lavender", ["#ff70a6", "#ff9770", "#ffd670", "#70d6ff", "#6247aa"], "#2a2a2a"),
]


def _squiggle(rng, x, y, L, ang, amp, n, smooth):
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = []
    for i in range(n):
        t = i / (n - 1) - 0.5
        o = amp * (1 if i % 2 else -1)
        px, py = t * L, o
        pts.append((x + px * ca - py * sa, y + px * sa + py * ca))
    if smooth:
        return smooth_path(pts)
    return "M" + P(*pts[0]) + "".join(f" L{P(*q)}" for q in pts[1:])


@register("abstract_memphis", weight=1.0)
def gen_memphis(rng):
    bgc, bgname, cols, ink = rng.choice(MEMPHIS_SCHEMES)
    dark = _lum(bgc) < 0.3
    c = Canvas()
    c.bg(bgc)
    used = set()
    # big background shapes
    for _ in range(rng.randint(1, 2)):
        col = (mix(rng.choice(cols), bgc, 0.55) if dark else
               lighten(rng.choice([x for x in cols if _lum(x) > 0.25] or cols), 0.4))
        kind = rng.choice(["circle", "rrect", "blob"])
        x, y = rng.uniform(150, 810), rng.uniform(120, 420)
        if kind == "circle":
            c.circle(x, y, rng.uniform(110, 170), fill=col)
        elif kind == "rrect":
            c.shape_c("rrect", x, y, rng.uniform(220, 320), rng.uniform(140, 200), fill=col, adj=30,
                      rot=rng.uniform(-20, 20))
        else:
            pts = [(x + math.cos(a) * rr, y + math.sin(a) * rr * 0.75) for a, rr in
                   ((k * math.pi / 3, rng.uniform(110, 170)) for k in range(6))]
            c.path(smooth_path(pts, closed=True), fill=col)
    hard = rng.random() < 0.6 and not dark
    shadow = (0, 7, ink) if hard else None
    n = rng.randint(11, 15)
    pts = _poisson(rng, n, 150, 60, 55, W - 60, H - 55, tries=60)
    stripes_done = False
    kinds = ["squiggle", "squiggle", "zigzag", "confetti", "confetti", "dot", "ring", "tri", "tri",
             "half", "plus", "stripes", "dots3"]
    stroke_kinds = 0
    for (x, y) in pts:
        k = rng.choice(kinds)
        if k == "stripes":
            k = "dot" if stripes_done else k
            stripes_done = True
        if k in ("squiggle", "zigzag"):
            if stroke_kinds >= 4:
                k = "confetti"
            stroke_kinds += 1
        col = rng.choice(cols)
        ang = rng.uniform(-40, 40)
        if k in ("squiggle", "zigzag"):
            d = _squiggle(rng, x, y, rng.uniform(120, 170), ang, rng.uniform(13, 20), rng.randint(5, 6),
                          k == "squiggle")
            c.path(d, fill="none", stroke=col, sw=rng.choice([7, 8, 9]))
            used.add("squiggly lines" if k == "squiggle" else "zigzags")
        elif k == "confetti":
            c.shape_c("rrect", x, y, rng.uniform(60, 80), rng.uniform(18, 22), fill=col, adj=50,
                      rot=rng.uniform(0, 180), shadow=shadow)
            used.add("confetti sticks")
        elif k == "dot":
            c.circle(x, y, rng.uniform(14, 24), fill=col, shadow=shadow)
            used.add("dots")
        elif k == "ring":
            c.circle(x, y, rng.uniform(26, 38), fill="none", stroke=col, sw=rng.choice([7, 9]))
            used.add("rings")
        elif k == "tri":
            s = rng.uniform(60, 90)
            if rng.random() < 0.6:
                c.shape_c("tri", x, y, s, s * 0.9, fill=col, rot=rng.uniform(0, 360), shadow=shadow)
                used.add("triangles")
            else:
                c.shape_c("tri", x, y, s, s * 0.9, fill="none", stroke=ink if rng.random() < 0.5 else col,
                          sw=6, rot=rng.uniform(0, 360))
                used.add("outlined triangles")
        elif k == "half":
            r = rng.uniform(34, 48)
            a = rng.choice([0, 45, 90, 135, 180, 225, 270, 315])
            _pie(c, x, y, r, a, a + 180, fill=col, shadow=shadow)
            used.add("half circles")
        elif k == "plus":
            c.shape_c("plus", x, y, 52, 52, fill=col, adj=34, rot=rng.choice([0, 45]))
            used.add("plus signs")
        elif k == "stripes":
            col2 = ink if rng.random() < 0.5 else bgc
            w = rng.uniform(90, 120)
            c.rect(x - w / 2, y - w / 2, w, w * 0.8,
                   fill=lin(rng.choice([0, 45, 90]), (col, 0), (col, 20), (col2, 20), (col2, 40), (col, 40),
                            (col, 60), (col2, 60), (col2, 80), (col, 80), (col, 100)),
                   rot=rng.uniform(-25, 25), stroke=ink if not dark else None, sw=3)
            used.add("striped blocks")
        else:  # dots3: a short row of dots
            r = rng.uniform(7, 9)
            for i in range(3):
                c.circle(x + (i - 1) * r * 3.2, y, r, fill=ink if rng.random() < 0.6 else col)
            used.add("little rows of dots")
    names = _named([(x, color_name(x)) for x in cols])
    items = sorted(used)
    rng.shuffle(items)
    subj = rng.choice(["Memphis-style pattern", "80s Memphis design pattern", "Memphis design background",
                       "playful Memphis confetti pattern", "retro 80s geometric pattern"])
    r = rng.random()
    if r < 0.15:
        p = rng.choice(["memphis pattern", "80s memphis style background", f"memphis design on {bgname}"])
    else:
        p = (_opener(rng) + _art(subj) + _with(rng) + join_list(items[:rng.randint(3, 5)])
             + rng.choice([" in ", ", colours: ", " in bright "]) + join_list(names[:4])
             + rng.choice([f" on {bgname}", f", {bgname} background"]))
        if hard:
            p += rng.choice([", with hard offset shadows", ", flat shapes with crisp drop shadows"])
    return _finish(rng, p), c.dsl()


# ======================================================================
# 11. Flowing waves / ribbons / lines
# ======================================================================
WAVE_SCHEMES = [
    (["#03045e", "#0077b6", "#00b4d8", "#90e0ef", "#caf0f8"], "ocean blue"),
    (["#2d1b4e", "#6b2d5c", "#c94b4b", "#f0803c", "#ffc56e"], "sunset"),
    (["#10002b", "#3c096c", "#7b2cbf", "#c77dff", "#e0aaff"], "violet"),
    (["#081c15", "#1b4332", "#40916c", "#74c69d", "#d8f3dc"], "forest green"),
    (["#3d1e0f", "#7f2e0f", "#c4501b", "#e89b2d", "#f6d186"], "autumn"),
    (["#0b132b", "#1c2541", "#3a506b", "#5bc0be", "#e0fbfc"], "teal and navy"),
    (["#590d22", "#a4133c", "#ff4d6d", "#ff8fa3", "#ffccd5"], "rose pink"),
    (["#14213d", "#3a3f58", "#8e7dbe", "#f2a7c3", "#fde2e4"], "dusky lilac"),
]


def _ramp(cols, t):
    """Sample a multi-stop colour ramp at t in 0-1."""
    t = min(max(t, 0.0), 1.0) * (len(cols) - 1)
    i = min(int(t), len(cols) - 2)
    return mix(cols[i], cols[i + 1], t - i)


@register("abstract_waves", weight=1.1)
def gen_waves(rng):
    if rng.random() < 0.25:
        h = rng.uniform(0, 360)
        dh = rng.choice([-1, 1]) * rng.uniform(20, 60)
        sat = rng.uniform(0.45, 0.75)
        cols = [hsl(h + dh * t, sat, 0.14 + 0.72 * t) for t in (0, 0.25, 0.5, 0.75, 1.0)]
        mood = join_list(_named([(x, color_name(x)) for x in (cols[1], cols[3])]))
    else:
        cols, mood = rng.choice(WAVE_SCHEMES)
        cols = cols[:]
    mode = rng.choice(["layers", "layers", "ribbons", "lines"])
    c = Canvas()
    extra = ""
    if mode == "layers":
        n = rng.randint(5, 7)
        light_top = rng.random() < 0.75
        seq = cols[::-1] if light_top else cols
        ramp = [_ramp(seq, 0.05 + 0.95 * i / (n - 1)) for i in range(n)]
        c.bg(lin(90, lighten(ramp[0], 0.25), ramp[0]))
        if rng.random() < 0.4:
            sx, sy = rng.uniform(220, 740), rng.uniform(110, 170)
            sc = lighten(cols[-1], 0.5) if light_top else cols[-1]
            c.circle(sx, sy, rng.uniform(55, 80), fill=sc, glow=(24, A(sc, 40)))
            extra = f" and a glowing {color_name(sc)} circle in the sky"
        npts = rng.choice([4, 5])
        depth = rng.random() < 0.6
        for i in range(1, n):
            base = 80 + (H - 70) * i / n
            amp = rng.uniform(22, 50)
            phase = rng.uniform(0, 2 * math.pi)
            fr = rng.uniform(1.8, 2.6)
            pts = [(-20 + (W + 40) * k / (npts - 1), base + amp * math.sin(phase + k * fr))
                   for k in range(npts)]
            d = smooth_path(pts) + f" L{P(W + 20, H + 10)} L{P(-20, H + 10)} Z"
            fill = lin(90, lighten(ramp[i], 0.12), ramp[i]) if depth else ramp[i]
            c.path(d, fill=fill, glow=(18, A(darken(ramp[i - 1], 0.45), 40)) if depth else None)
        desc = (f"{n} layered wave bands shading from {color_name(ramp[0])} at the top to "
                f"{color_name(ramp[-1])} at the bottom" + (", each casting a soft shadow" if depth else "") + extra)
        subj = rng.choice(["layered paper-cut waves", "abstract layered wave art",
                           "stacked flowing wave layers", "minimal layered waves"])
        short = "layered waves"
    elif mode == "ribbons":
        bgc = darken(cols[0], 0.5)
        c.bg(lin(90, bgc, darken(cols[0], 0.15)))
        n = rng.randint(3, 5)
        gap_ = rng.uniform(22, 34)
        y0 = 280 - (n - 1) * gap_ / 2
        tilt = rng.uniform(-0.3, 0.3)
        phase = rng.uniform(0, 2 * math.pi)
        freq = rng.uniform(1.1, 1.6)
        amp = rng.uniform(80, 120)
        cs = cols[1:]
        for i in range(n):
            ca_ = cs[i % len(cs)]
            cb_ = cs[(i + 1) % len(cs)]
            ph = phase + i * rng.uniform(0.25, 0.45)
            th = rng.uniform(26, 52)
            top, bot = [], []
            for k in range(5):
                x = -40 + (W + 80) * k / 4
                yc = y0 + i * gap_ + tilt * (x - 480) + amp * math.sin(ph + freq * k)
                t = th * (0.35 + 0.65 * abs(math.cos(ph * 0.5 + k * 0.7)))
                top.append((x, yc - t))
                bot.append((x, yc + t))
            d = smooth_path(top) + " L" + smooth_path(bot[::-1])[1:] + " Z"
            c.path(d, fill=lin(0, A(ca_, 80), A(cb_, 80)), glow=(12, A(ca_, 30)) if i == n - 1 else None)
        desc = (f"{n} translucent gradient ribbons in {join_list(_named([(x, color_name(x)) for x in cs])[:3])} "
                f"flowing together across a dark {color_name(cols[0]).replace('dark ', '')} background")
        subj = rng.choice(["flowing silk ribbons", "abstract flowing ribbons", "fluid ribbon waves",
                           "elegant wavy ribbons"])
        short = "flowing ribbons"
    else:
        bg_dark = rng.random() < 0.6
        bgc = darken(cols[0], 0.5) if bg_dark else lighten(cols[-1], 0.6)
        c.bg(bgc)
        n = rng.randint(8, 11)
        p1, p2 = rng.uniform(0, 6), rng.uniform(0, 6)
        f1 = rng.uniform(1.2, 2.0)
        ca_, cb_ = (cols[2], cols[-1]) if bg_dark else (cols[0], cols[2])
        for i in range(n):
            t = i / (n - 1)
            col = mix(ca_, cb_, t)
            pts = []
            for k in range(5):
                x = -20 + (W + 40) * k / 4
                y = 100 + 340 * t + 70 * math.sin(p1 + f1 * k + t * 1.2) + 40 * math.sin(p2 + k * 0.8 - t * 2)
                pts.append((x, y))
            c.path(smooth_path(pts), fill="none", stroke=col, sw=3 if i % 3 else 5)
        desc = (f"{n} thin flowing lines fading from {color_name(ca_)} to "
                f"{color_name(cb_)} on a {'dark' if bg_dark else 'light'} background")
        subj = rng.choice(["flowing line art", "abstract wavy line pattern", "minimal flowing contour lines",
                           "elegant wave lines"])
        short = "wavy lines"
    r = rng.random()
    if r < 0.15:
        p = rng.choice([short, f"{mood} {short}"])
    else:
        p = _opener(rng) + _art(f"{mood} {subj}" if rng.random() < 0.5 else subj) + _with(rng) + desc
    return _finish(rng, p), c.dsl()
