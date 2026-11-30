"""Nature close-ups and still life: flowers, bouquets, potted plants, mushrooms,
tropical leaves, butterflies, fruit, coffee/tea, sweets, candles/lamps and hot
air balloons. Flat-vector look with soft shadows and gentle gradients."""
from __future__ import annotations

import math

from .common import (A, Canvas, P, article, darken, lighten, lin, make_prompt, mix, rad,
                     register)

# ------------------------------------------------------------------ palettes
BG_LIGHT = [("cream", "#f4ecdd"), ("soft peach", "#f8dccb"), ("blush pink", "#f3d6d4"),
            ("sage green", "#d3dfcb"), ("pale blue", "#d8e5ef"), ("lavender", "#e2dbef"),
            ("mint", "#d5ede2"), ("butter yellow", "#f7edc4"), ("light grey", "#e7e6e2"),
            ("sand", "#eedcc2")]
BG_DARK = [("navy", "#1d2b45"), ("deep teal", "#17464a"), ("dark green", "#1f3a2e"),
           ("charcoal", "#2a2a2e"), ("plum", "#3a2340"), ("midnight blue", "#151c35"),
           ("burgundy", "#4a1c27")]
BG_BOLD = [("terracotta", "#d0805e"), ("mustard", "#e2b44a"), ("coral", "#ee8c78"),
           ("teal", "#3f8f8b"), ("dusty blue", "#7f9dba"), ("olive", "#8d925e"),
           ("dusty rose", "#cf8f96"), ("sky blue", "#8cc3e3")]

TABLES = [("wooden", "#b9835a"), ("light wood", "#d9b48a"), ("white", "#f1efea"),
          ("marble", "#e9e6e1"), ("dark wood", "#7a4e33"), ("grey", "#b9bcbf"),
          ("pink", "#e9b8b4"), ("sage", "#a9bb9c"), ("blue", "#9fb8cf")]

GREENS = ["#4f8a4b", "#3f7d5c", "#5f9a4e", "#2f6b4f", "#6a9c5a", "#3d7a6a", "#58904a"]


MAX_CHARS = 1950  # ~0.79 tokens/char worst case -> stays under ~1550 Qwen tokens


def reg(name, weight=1.0):
    """register() with a size guard: resample (same rng stream) while the DSL is too long."""
    def deco(fn):
        def wrapped(rng):
            best = None
            for _ in range(8):
                out = fn(rng)
                if len(out[1]) <= MAX_CHARS:
                    return out
                if best is None or len(out[1]) < len(best[1]):
                    best = out
            return best
        wrapped.__name__ = fn.__name__
        register(name, weight)(wrapped)
        return fn
    return deco


def pick(rng, seq):
    return seq[rng.randrange(len(seq))]


SAY_OPEN = ["", "", "", "Draw ", "Make ", "Create ", "Illustrate ", "Design ", "Generate ", "Paint ",
            "PowerPoint art of ", "Slide art: ", "I want ", "Make me "]


def say(rng, core, extras=(), style=None, short=None):
    """Caption for a noun phrase that already carries its article ('a cactus ...')."""
    if short and rng.random() < 0.15:
        return (pick(rng, ["", "", "draw ", "make "]) + short).strip()
    ex = list(extras)
    if ex and rng.random() < 0.4:
        rng.shuffle(ex)
        ex = ex[: rng.randint(0, len(ex))]
    r = rng.random()
    if style and r < 0.3:
        s = f"{pick(rng, ['', '', 'a ', 'A '])}{style} illustration of {core}"
    elif style and r < 0.5:
        s = f"{pick(rng, SAY_OPEN)}{core}, {style} style"
    else:
        s = pick(rng, SAY_OPEN) + core
    if ex:
        s += pick(rng, [", with ", " with ", ". Include ", "; ", ", featuring "]) + join3(ex)
    s = s[0].upper() + s[1:] if rng.random() < 0.85 else s[0].lower() + s[1:]
    if rng.random() < 0.3:
        s += "."
    return s


def pol(cx, cy, r, ang):
    a = math.radians(ang)
    return cx + r * math.cos(a), cy + r * math.sin(a)


def backdrop(c, rng, pool=None, style=None):
    """Background fill. Returns (name, hex, words)."""
    pool = pool or pick(rng, [BG_LIGHT, BG_LIGHT, BG_BOLD, BG_DARK])
    name, h = pick(rng, pool)
    style = style or pick(rng, ["flat", "grad", "grad", "radial"])
    if style == "flat":
        c.bg(h)
        words = f"a flat {name} background"
    elif style == "grad":
        c.bg(lin(90, lighten(h, 0.18), darken(h, 0.06)))
        words = f"a {'soft ' if 'soft' not in name else ''}{name} gradient background"
    else:
        c.bg(rad(lighten(h, 0.22), darken(h, 0.1)))
        words = f"a glowing {name} background"
    return name, h, words


def table(c, rng, y, pick_name=None):
    """Table / shelf surface from y to the bottom. Returns words."""
    name, h = pick_name or pick(rng, TABLES)
    c.rect(-5, y, 970, 550 - y, fill=lin(90, lighten(h, 0.08), darken(h, 0.12)))
    c.rect(-5, y, 970, 5, fill=lighten(h, 0.3))
    return f"a {name} table"


def ground_shadow(c, cx, y, rx, ry=None, alpha=28, col="#000000"):
    c.ell(cx, y, rx, ry or max(4, rx * 0.12), fill=A(col, alpha), soft=max(3, rx * 0.12))


def leaf_d(x, y, ang, L, W, bend=0.0):
    """Pointed leaf: base (x, y), pointing at ang (deg), length L, half-width W."""
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    nx, ny = -uy, ux
    tx, ty = x + ux * L, y + uy * L
    mx, my = x + ux * L * 0.5, y + uy * L * 0.5
    a, b = 2 * W + bend, -2 * W + bend
    return (f"M{P(x, y)} Q{P(mx + nx * a, my + ny * a)} {P(tx, ty)} "
            f"Q{P(mx + nx * b, my + ny * b)} {P(x, y)} Z")


def leaf(c, x, y, ang, L, W, col, bend=0.0, vein=True, grad=True):
    fill = lin(int(ang + 90) % 360, lighten(col, 0.12), darken(col, 0.12)) if grad else col
    c.path(leaf_d(x, y, ang, L, W, bend), fill=fill)
    if vein and L > 50:
        tx, ty = pol(x, y, L * 0.85, ang)
        if abs(bend) > 2:
            mx, my = pol(x, y, L * 0.45, ang)
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
            c.path(f"M{P(x, y)} Q{P(mx + nx * bend * 0.5, my + ny * bend * 0.5)} {P(tx, ty)}",
                   fill="none", stroke=A(lighten(col, 0.35), 70), sw=max(1.5, W * 0.08))
        else:
            c.line(x, y, tx, ty, A(lighten(col, 0.35), 70), max(1.5, W * 0.08))


def petal_e(c, x, y, ang, L, W, fill, **kw):
    """Ellipse leaf/petal whose base sits at (x, y), pointing at ang."""
    px, py = pol(x, y, L / 2, ang)
    c.ell(px, py, L / 2, W, fill=fill, rot=ang, **kw)


def stem(c, x0, y0, x1, y1, col, w, bend=0.0):
    if abs(bend) < 3:
        c.line(x0, y0, x1, y1, col, w)
    else:
        mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2
        c.path(f"M{P(x0, y0)} Q{P(mx, my)} {P(x1, y1)}", fill="none", stroke=col, sw=w)


# ------------------------------------------------------------------ flowers
FLOWER_COLS = {
    "pink": "#f08bb0", "red": "#e0413f", "coral": "#f27a62", "orange": "#f39a33",
    "yellow": "#f7cf3d", "white": "#fbf8f2", "lilac": "#b99be0", "purple": "#8a54c4",
    "magenta": "#d6429a", "peach": "#f8b48e", "blue": "#6f8fe0", "pale pink": "#f7c6d2",
}

FLOWER_KINDS = {
    # kind: (allowed colours, plural noun)
    "daisy": (["white", "white", "pale pink", "yellow", "lilac"], "daisies"),
    "cosmos": (["pink", "magenta", "white", "pale pink", "orange"], "cosmos flowers"),
    "anemone": (["white", "red", "purple", "blue", "pink"], "anemones"),
    "sunflower": (["yellow"], "sunflowers"),
    "poppy": (["red", "orange", "coral", "pink", "white", "yellow"], "poppies"),
    "tulip": (["red", "pink", "yellow", "orange", "purple", "white", "coral", "magenta"], "tulips"),
    "peony": (["pink", "pale pink", "coral", "red", "magenta", "peach"], "roses"),
}


def radial_flower(c, cx, cy, r, col, n, wid, center, spin=0.0, cr=0.27):
    """Petals as rotated ellipses around a centre disc."""
    dk = darken(col, 0.12) if col != "#fbf8f2" else "#e9e2d6"
    for i in range(n):
        a = spin + 360 * i / n
        px, py = pol(cx, cy, r * 0.52, a)
        c.ell(px, py, r * 0.5, r * wid, fill=dk if i % 2 else col, rot=a)
    c.circle(cx, cy, r * cr, fill=rad(lighten(center, 0.25), center, darken(center, 0.25)))


def draw_head(c, rng, kind, cx, cy, r, col):
    """Flower head facing the viewer (tulip: side view, base at cy + r)."""
    if kind == "daisy":
        n = rng.choice([9, 10, 11]) if r > 60 else 8
        radial_flower(c, cx, cy, r, col, n, 0.13, "#f4b41a", rng.uniform(0, 30), 0.24)
    elif kind == "cosmos":
        radial_flower(c, cx, cy, r, col, 8, 0.24, "#f2c230", rng.uniform(0, 45), 0.2)
    elif kind == "anemone":
        radial_flower(c, cx, cy, r, col, rng.choice([5, 6]), 0.36, "#2b2440", rng.uniform(0, 60), 0.26)
        c.circle(cx, cy, r * 0.12, fill="#14101f", glow=(r * 0.1, A("#3a3360", 70)))
    elif kind == "sunflower":
        sp = rng.uniform(0, 30)
        c.shape_c("star12", cx, cy, 2 * r, 2 * r, fill="#e39a14", rot=sp + 15, adj=30)
        c.shape_c("star12", cx, cy, 1.9 * r, 1.9 * r, fill=rad("#ffe27a", "#f7c42a"), rot=sp, adj=30)
        c.circle(cx, cy, r * 0.46, fill=rad("#8a5a2b", "#5a3518", "#3a210d"))
        c.circle(cx, cy, r * 0.3, fill="none", stroke=A("#a87a3c", 60), sw=max(1.5, r * 0.04))
    elif kind == "poppy":
        sp = rng.uniform(0, 90)
        n = rng.choice([4, 5])
        for i in range(n):
            px, py = pol(cx, cy, r * 0.42, sp + 360 * i / n)
            shade = col if i % 2 == 0 else darken(col, 0.1)
            c.circle(px, py, r * 0.58, fill=rad(lighten(shade, 0.15), shade, darken(shade, 0.12)))
        c.circle(cx, cy, r * 0.26, fill=A("#1c1414", 85), soft=r * 0.06)
        c.circle(cx, cy, r * 0.13, fill="#7c8a55", stroke="#1c1414", sw=max(1.5, r * 0.03))
    elif kind == "peony":
        sp = rng.uniform(0, 72)
        dk = darken(col, 0.14)
        for i in range(5):
            px, py = pol(cx, cy, r * 0.5, sp + 72 * i)
            c.circle(px, py, r * 0.5, fill=dk)
        for k, (dx, dy, rr) in enumerate([(-0.06, 0.05, 0.72), (0.07, 0.0, 0.5), (-0.03, -0.03, 0.3)]):
            sh = col if k % 2 == 0 else lighten(col, 0.12)
            c.circle(cx + dx * r, cy + dy * r, rr * r, fill=sh, shadow=(r * 0.08, r * 0.03, A(darken(col, 0.6), 40)))
    elif kind == "tulip":
        draw_tulip(c, cx, cy, r, col)


def draw_tulip(c, cx, cy, r, col):
    """Tulip cup centred on (cx, cy), roughly 1.3r tall: back petal + crown front."""
    dk, lt = darken(col, 0.2), lighten(col, 0.15)
    c.shape_c("tear", cx, cy - r * 0.2, r * 0.75, r * 0.75, fill=dk, rot=-45, adj=130)
    x = lambda f: cx + f * r  # noqa: E731
    y = lambda f: cy + f * r  # noqa: E731
    c.path(f"M{P(x(-.62), y(-.55))} L{P(x(-.27), y(-.18))} L{P(x(0), y(-.6))} L{P(x(.27), y(-.18))} "
           f"L{P(x(.62), y(-.55))} C{P(x(.7), y(.6))} {P(x(-.7), y(.6))} {P(x(-.62), y(-.55))} Z",
           fill=lin(0, lt, col, dk))


@reg("life_flowers", weight=1.2)
def gen_flowers(rng):
    c = Canvas()
    kind = pick(rng, list(FLOWER_KINDS))
    cols, plural = FLOWER_KINDS[kind]
    mode = pick(rng, ["field", "single", "heads"] if kind != "tulip" else ["field", "single"])
    multi = rng.random() < 0.4 and kind not in ("sunflower",)
    colnames = rng.sample(cols, min(len(cols), 2 if multi else 1))
    green = pick(rng, GREENS)
    details = []
    cw = " and ".join(colnames) + " " if kind != "sunflower" else rng.choice(["", "bright yellow "])
    cw1 = colnames[0] + " " if kind != "sunflower" else cw
    if mode == "heads":
        bgname, bgh, bgwords = backdrop(c, rng, pick(rng, [BG_LIGHT, BG_BOLD, BG_DARK]), "flat")
        n = 3 if kind in ("daisy", "sunflower") else rng.randint(3, 4) if kind in ("cosmos", "anemone") else rng.randint(3, 5)
        spots = []
        for _ in range(80):
            if len(spots) >= n:
                break
            r = rng.uniform(60, 115)
            x, y = rng.uniform(80, 880), rng.uniform(70, 470)
            if all(math.hypot(x - a, y - b) > (r + rr) * 1.05 for a, b, rr in spots):
                spots.append((x, y, r))
        nleaf = rng.randint(1, 3)
        for (x, y, r) in spots[:nleaf]:
            leaf(c, x, y, rng.uniform(0, 360), r * 1.6, r * 0.35, green, bend=rng.uniform(-10, 10), vein=False)
        for i, (x, y, r) in enumerate(spots):
            col = FLOWER_COLS[colnames[i % len(colnames)]]
            draw_head(c, rng, kind, x, y, r, col)
        subj = pick(rng, [f"pattern of {cw}{plural} seen from above", f"top view of {cw}{plural}",
                          f"scatter of {cw}{plural} with a few green leaves", f"overhead arrangement of {cw}{plural}"])
        details.append(bgwords)
        short = f"{cw}{plural} from above".strip()
    else:
        bgname, bgh, bgwords = backdrop(c, rng, pick(rng, [BG_LIGHT, BG_LIGHT, BG_BOLD]),
                                        pick(rng, ["grad", "radial", "flat"]))
        details.append(bgwords)
        if mode == "single":
            n = 1
            colnames = colnames[:1]
            xs = [rng.choice([480, rng.uniform(300, 660)])]
        else:
            n = {"tulip": rng.randint(3, 5), "sunflower": rng.randint(2, 4), "peony": rng.randint(2, 4)}.get(kind, rng.randint(2, 3))
            span = rng.uniform(300, 620) if n < 4 else rng.uniform(520, 740)
            x0 = 480 - span / 2
            xs = [x0 + span * (i + 0.5) / n + rng.uniform(-25, 25) for i in range(n)]
        hill = mode == "field" and rng.random() < 0.6
        heads = []
        for i, x in enumerate(xs):
            if n == 1:
                r = rng.uniform(95, 130) if kind != "tulip" else rng.uniform(120, 145)
                y = rng.uniform(170, 210)
            else:
                r = rng.uniform(60, 85) if kind != "tulip" else rng.uniform(75, 95)
                y = rng.uniform(140, 280)
            heads.append((x + rng.uniform(-30, 30), y, r, x))
        for (hx, hy, r, bx) in heads:
            w = max(5, r * 0.09)
            bend = rng.uniform(-30, 30)
            stem(c, bx, 560, hx, hy + (r * 0.3 if kind == "tulip" else 0), green, w, bend)
            nl = 2 if (kind in ("tulip", "sunflower") and n <= 2) or n == 1 else 1
            s0 = rng.randint(0, 1)
            for j in range(nl):
                side = (-1) ** (j + s0)
                ly = rng.uniform(hy + r * 1.6, 520)
                if kind == "tulip":
                    leaf(c, bx + side * 4, 545, -90 + side * rng.uniform(10, 25), rng.uniform(170, 260),
                         r * 0.32, green, bend=side * rng.uniform(5, 25), vein=False)
                else:
                    tt = (ly - hy) / max(1, 560 - hy)
                    sx = hx + (bx - hx) * tt
                    leaf(c, sx, ly, -90 + side * rng.uniform(40, 70), r * rng.uniform(0.9, 1.4),
                         r * 0.28, green, bend=side * 8, vein=n == 1)
        if hill:
            gcol = mix(green, bgh, 0.35)
            c.path(f"M-10 {rng.randint(470, 500)} Q480 {rng.randint(400, 440)} 970 {rng.randint(470, 500)} L970 545 L-10 545 Z",
                   fill=lin(90, gcol, darken(gcol, 0.2)))
            details.append("a green hill")
        for i, (hx, hy, r, bx) in enumerate(heads):
            col = FLOWER_COLS[colnames[i % len(colnames)]]
            draw_head(c, rng, kind, hx, hy, r, col)
        single = {"cosmos": "cosmos flower", "peony": "rose"}.get(kind, kind)
        if n == 1:
            subj = f"single {cw1}{single} on a stem"
            short = f"{cw1}{single}".strip()
        else:
            grp = {2: "pair", 3: "trio"}.get(n, "row")
            subj = pick(rng, [f"{grp} of {cw}{plural}", f"{grp} of {cw}{plural} on long stems"])
            short = f"{cw}{plural} on {bgname}".strip()
        details.append("green stems and leaves")
    if rng.random() < 0.35 and mode != "heads":
        for _ in range(rng.randint(3, 6)):
            c.circle(rng.uniform(40, 920), rng.uniform(30, 300), rng.uniform(4, 12),
                     fill=A("#ffffff", rng.randint(30, 60)))
        details.append("floating light specks")
    style = pick(rng, ["flat vector", "minimal", "modern flat", "botanical flat", None])
    return make_prompt(rng, subj, details, style, short), c.dsl()


# ------------------------------------------------------------------ shared scene bits
def wall_and_table(c, rng, ty=None, dark_ok=True):
    """Wall background + table top. Returns (wall_name, wall_hex, table_words, table_y)."""
    pool = pick(rng, [BG_LIGHT, BG_LIGHT, BG_BOLD] + ([BG_DARK] if dark_ok else []))
    name, h = pick(rng, pool)
    if rng.random() < 0.5:
        c.bg(lin(90, lighten(h, 0.1), darken(h, 0.05)))
    else:
        c.bg(h)
    ty = ty or rng.randint(390, 440)
    tname = pick(rng, TABLES)
    while abs(sum(to3(tname[1])) - sum(to3(h))) < 40:
        tname = pick(rng, TABLES)
    tw = table(c, rng, ty, tname)
    return name, h, tw, ty


def to3(hx):
    hx = hx.lstrip("#")
    return [int(hx[i:i + 2], 16) for i in (0, 2, 4)]


VASE_COLS = [("white", "#f3f1ec"), ("terracotta", "#c8704f"), ("cobalt blue", "#3456a3"),
             ("mustard", "#d9a43b"), ("sage green", "#9db38f"), ("black", "#2b2b2e"),
             ("pink", "#e9a3b1"), ("teal", "#2f8a86"), ("navy", "#25385e"), ("lilac", "#b7a4d6")]

BOUQUET_SETS = [["pink", "pale pink", "white"], ["coral", "peach", "yellow"],
                ["purple", "lilac", "white"], ["red", "pink", "white"],
                ["yellow", "orange", "white"], ["blue", "white", "pale pink"],
                ["magenta", "pink", "peach"], ["red", "orange", "yellow"]]


def draw_vase(c, rng, cx, by, kind, col, glass=False):
    """Vase standing on y=by. Returns (mouth_x, mouth_y, mouth_half_width, words)."""
    dk, lt = darken(col, 0.2), lighten(col, 0.25)
    body = lin(0, lt, col, (dk, 100)) if not glass else A(lighten(col, 0.4), 45)
    ground_shadow(c, cx, by, rng.uniform(80, 110), 10)
    if kind == "round":
        r = rng.uniform(70, 95)
        nw, nh = r * 0.42, r * 0.55
        c.rect(cx - nw, by - 2 * r * 0.95 - nh, 2 * nw, nh + 20, fill=body)
        c.circle(cx, by - r * 0.95, r, fill=body)
        c.shape_c("rrect", cx, by - 2 * r * 0.95 - nh, 2 * nw + 14, 14, fill=dk if not glass else A(col, 60), adj=50)
        top = by - 2 * r * 0.95 - nh
        words = "round"
        band_y, band_w = by - r * 0.95, r
    elif kind == "cylinder":
        w, h = rng.uniform(90, 130), rng.uniform(150, 200)
        c.shape("can", cx - w / 2, by - h, w, h, fill=body, adj=14)
        top = by - h + w * 0.07
        nw = w / 2 - 6
        words = "cylindrical"
        band_y, band_w = by - h * 0.45, w / 2
    elif kind == "tapered":
        wt, h = rng.uniform(140, 180), rng.uniform(150, 200)
        c.shape("trap", cx - wt / 2, by - h, wt, h, fill=body, flip="v", adj=22)
        c.shape_c("rrect", cx, by - h, wt + 10, 14, fill=dk if not glass else A(col, 60), adj=50)
        top = by - h
        nw = wt / 2 - 10
        words = "tapered"
        band_y, band_w = by - h * 0.5, wt * 0.4
    else:  # jug / bottle
        w, h = rng.uniform(110, 150), rng.uniform(120, 160)
        nw, nh = w * 0.22, h * 0.55
        c.rect(cx - nw, by - h - nh + 10, 2 * nw, nh, fill=body)
        c.shape("rrect", cx - w / 2, by - h, w, h, fill=body, adj=45)
        c.shape_c("rrect", cx, by - h - nh + 10, 2 * nw + 12, 12, fill=dk if not glass else A(col, 60), adj=50)
        top = by - h - nh + 10
        words = "bottle-shaped"
        band_y, band_w = by - h * 0.5, w / 2
    deco = ""
    if not glass:
        r = rng.random()
        if r < 0.3:
            c.rect(cx - band_w + 2, band_y - 8, 2 * band_w - 4, 16, fill=A(lt, 80))
            deco = " with a pale stripe"
        elif r < 0.5:
            for i in (-1, 0, 1):
                c.circle(cx + i * band_w * 0.5, band_y, 7, fill=A(lt, 85))
            deco = " with dots"
    if glass:
        c.rect(cx - nw * 0.6, top + 12, 5, 60, fill=A("#ffffff", 50))
    return cx, top, nw, words + deco


def draw_bloom(c, rng, x, y, r, col, kind):
    if kind == "pom":
        c.circle(x, y, r, fill=rad(col, darken(col, 0.18)))
        c.circle(x - r * 0.06, y + r * 0.04, r * 0.55, fill=lighten(col, 0.12), shadow=(r * 0.15, r * 0.05, A(darken(col, 0.6), 45)))
    elif kind == "daisy":
        radial_flower(c, x, y, r * 1.1, col, 6, 0.24, "#f2b724", rng.uniform(0, 50), 0.26)
    elif kind == "star":
        c.shape_c("star8", x, y, 2.2 * r, 2.2 * r, fill=darken(col, 0.08), rot=rng.uniform(0, 45), adj=32)
        c.circle(x, y, r * 0.35, fill=rad("#fff1a8", "#f0b429"))
    elif kind == "tulip":
        draw_tulip(c, x, y, r * 1.35, col)
    elif kind == "bell":
        c.shape_c("arch", x, y, r * 1.6, r * 1.5, fill=lin(0, col, darken(col, 0.15)), rot=270)
        c.shape_c("wave", x, y + r * 0.75, r * 1.7, r * 0.5, fill=darken(col, 0.1), adj=[20, 0])


@reg("life_bouquet", weight=1.0)
def gen_bouquet(rng):
    c = Canvas()
    wname, wh, twords, ty = wall_and_table(c, rng, dark_ok=True)
    cx = rng.choice([480, rng.uniform(330, 630)])
    by = ty + rng.uniform(40, 80)
    vname, vcol = pick(rng, VASE_COLS)
    glass = rng.random() < 0.2
    if glass:
        vname, vcol = "glass", "#b9d9e6"
    vkind = pick(rng, ["round", "cylinder", "tapered", "bottle"])
    cols = pick(rng, BOUQUET_SETS)
    kinds = rng.sample(["pom", "star", "tulip", "pom", "daisy"], rng.randint(2, 3))
    if "daisy" in kinds and rng.random() < 0.5:
        kinds.remove("daisy")
    green = pick(rng, GREENS)
    tmp = Canvas()
    _, mouth_y, nw, vwords = draw_vase(tmp, rng, cx, by, vkind, vcol, glass)
    n = rng.randint(4, 5)
    ax, ay = cx, mouth_y - rng.uniform(10, 40)
    spread = rng.uniform(120, 160)
    blooms = []
    for i in range(n):
        a = -165 + 150 * (i + 0.5) / n + rng.uniform(-8, 8)
        d = rng.uniform(0.55, 1.0) * spread * (1.25 if abs(a + 90) < 35 else 1)
        bx, bym = pol(ax, ay, d, a)
        bym = max(bym, 75)
        k = kinds[i % len(kinds)]
        r = rng.uniform(40, 56) if k != "daisy" else rng.uniform(34, 42)
        blooms.append((bx, bym, r, cols[i % len(cols)], k))
    if rng.random() < 0.7:
        k = kinds[0]
        blooms.append((ax + rng.uniform(-20, 20), ay - spread * 0.35, rng.uniform(36, 48), cols[0], k))
    nl = rng.randint(2, 3)
    for j in range(nl):
        a = -90 + (j - (nl - 1) / 2) * rng.uniform(45, 60) + rng.uniform(-10, 10)
        leaf(c, cx + rng.uniform(-nw, nw) * 0.5, mouth_y + 8, a, spread * rng.uniform(1.0, 1.35),
             rng.uniform(18, 28), green if j % 2 else darken(green, 0.12), bend=rng.uniform(-15, 15), vein=False)
    for (bx, bym, r, col, k) in blooms:
        if math.hypot(bx - cx, bym - mouth_y) > spread * 0.9:
            stem(c, cx + (bx - cx) * 0.1, mouth_y + 20, bx, bym, darken(green, 0.05), 4, bend=(bx - cx) * 0.12)
    c.lines += tmp.lines
    for (bx, bym, r, col, k) in sorted(blooms, key=lambda b: (b[1], -abs(b[0] - cx))):
        draw_bloom(c, rng, bx, bym, r, FLOWER_COLS[col], k)
    names = {"pom": "roses", "daisy": "daisies", "star": "star-shaped blooms", "tulip": "tulips"}
    fl = sorted({names[k] for k in kinds})
    colw = join3(sorted(set(b[3] for b in blooms)))
    vshape, _, vdeco = vwords.partition(" ")
    vdesc = f"{vshape} {vname} vase{' ' + vdeco if vdeco else ''}" if not glass else f"clear glass {vshape} vase"
    subj = pick(rng, [f"bouquet of {colw} flowers in a {vdesc}", f"vase of {colw} flowers",
                      f"{vdesc} filled with {colw} flowers"])
    details = [f"{' and '.join(fl)}", "green leaves", f"{twords} against a {wname} wall"]
    short = pick(rng, [f"{colw} bouquet in a {vname} vase", f"{colw} flowers in a vase", f"{vname} vase of {colw} flowers"])
    style = pick(rng, ["flat vector", "modern flat", "minimalist", "still life", None])
    return make_prompt(rng, subj, details, style, short), c.dsl()


def join3(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


# ------------------------------------------------------------------ potted plants
POT_COLS = [("terracotta", "#c66f4b"), ("white", "#f2f0eb"), ("pink", "#eaa7b2"),
            ("mustard", "#dca640"), ("sage", "#a8bb98"), ("blue", "#5f86c2"),
            ("black", "#2e2e33"), ("lilac", "#b9a6d8"), ("cream", "#efe3c8"), ("teal", "#3c8f8a")]


def draw_pot(c, rng, cx, by, w, h, col, style):
    """Flower pot standing on by. Returns top y (soil line)."""
    dk, lt = darken(col, 0.18), lighten(col, 0.18)
    ground_shadow(c, cx, by, w * 0.6, 7)
    if style == "round":
        c.shape("chord", cx - w / 2, by - h * 2 + 6, w, h * 2, fill=lin(0, lt, col, (dk, 100)), adj=[0, 180])
        c.shape_c("rrect", cx, by - h + 3, w + 8, 12, fill=dk, adj=50)
        return by - h
    c.shape("trap", cx - w / 2, by - h, w, h, fill=lin(0, lt, col, (dk, 100)), flip="v", adj=14)
    if style == "rim":
        c.rect(cx - w / 2 - 6, by - h - 4, w + 12, h * 0.24, fill=lin(0, lighten(col, 0.08), dk))
    elif style == "band":
        c.rect(cx - w * 0.45, by - h * 0.55, w * 0.9, h * 0.14, fill=A(lt if col != "#f2f0eb" else "#c7c2b8", 85))
    return by - h


def cactus(c, rng, cx, top, size, col):
    """Saguaro-style cactus with arms. size ~ body height."""
    bw = size * 0.3
    lt, dk = lighten(col, 0.15), darken(col, 0.15)
    fill = lin(0, lt, col, dk)
    arms = rng.sample([-1, 1], rng.randint(1, 2))
    for sd in arms:
        ay = top - size * rng.uniform(0.35, 0.6)
        ah = size * rng.uniform(0.3, 0.45)
        ax = cx + sd * bw * 1.15
        c.shape("rrect", min(cx, ax) - (bw * 0.35 if sd < 0 else 0), ay - bw * 0.35, abs(ax - cx) + bw * 0.35, bw * 0.7, fill=col, adj=50)
        c.shape("rrect", ax - bw * 0.35, ay - ah, bw * 0.7, ah + bw * 0.35, fill=fill, adj=50)
    c.shape("rrect", cx - bw / 2, top - size, bw, size + 10, fill=fill, adj=50)
    c.line(cx, top - size + bw * 0.4, cx, top - 4, A(dk, 60), max(2, bw * 0.06))
    return top - size


def barrel(c, rng, cx, top, size, col):
    r = size * 0.5
    c.ell(cx, top - r * 0.8, r, r * 0.95, fill=rad(lighten(col, 0.2), col, darken(col, 0.12)))
    for f in (-0.55, 0, 0.55):
        c.ell(cx + f * r * 0.6, top - r * 0.8, r * (0.45 - abs(f) * 0.25), r * 0.92, fill="none",
              stroke=A(darken(col, 0.25), 55), sw=2)
    return top - r * 1.75


def succulent(c, rng, cx, top, size, col):
    n = rng.choice([5, 7])
    for layer, (L, shade) in enumerate([(size, darken(col, 0.12)), (size * 0.7, col), (size * 0.45, lighten(col, 0.15))]):
        k = n if layer == 0 else n - 2 if layer == 1 else 1
        for i in range(k):
            a = -170 + 160 * (i + 0.5) / k
            petal_e(c, cx, top + 6, a, L * (0.75 if abs(a + 90) > 60 else 1), L * 0.16, shade)
        if layer == 1 and size < 70:
            break
    return top - size


def snake(c, rng, cx, top, size, col):
    n = rng.randint(4, 5)
    for i in range(n):
        a = -90 + (i - (n - 1) / 2) * rng.uniform(8, 14)
        L = size * rng.uniform(0.75, 1.05)
        shade = col if i % 2 else darken(col, 0.15)
        c.path(leaf_d(cx + (i - (n - 1) / 2) * 7, top + 6, a, L, size * 0.075, bend=rng.uniform(-6, 6)),
               fill=lin(0, shade, lighten(shade, 0.25)))
    return top - size


def leafy(c, rng, cx, top, size, col):
    n = rng.randint(5, 7)
    for i in range(n):
        a = -165 + 150 * (i + 0.5) / n + rng.uniform(-6, 6)
        L = size * (rng.uniform(0.85, 1.05) if abs(a + 90) < 40 else rng.uniform(0.6, 0.8))
        sd = 1 if a > -90 else -1
        leaf(c, cx + sd * 4, top + 6, a, L, L * 0.17, col if i % 2 else darken(col, 0.12),
             bend=sd * rng.uniform(4, 14), vein=False, grad=False)
    return top - size


def pilea(c, rng, cx, top, size, col):
    n = rng.randint(5, 6)
    pts = []
    for i in range(n):
        a = -160 + 140 * (i + 0.5) / n + rng.uniform(-8, 8)
        L = size * (rng.uniform(0.75, 0.95) if abs(a + 90) < 35 else rng.uniform(0.5, 0.7))
        pts.append(pol(cx, top + 4, L, a) + (rng.uniform(0.17, 0.22) * size,))
    for (x, y, r) in pts:
        stem(c, cx, top + 4, x, y, darken(col, 0.25), 3)
    for i, (x, y, r) in enumerate(pts):
        c.circle(x, y, r, fill=rad(lighten(col, 0.2), col if i % 2 else darken(col, 0.1)))
    return top - size


def trailing(c, rng, cx, top, size, col, potw):
    for sd in (-1, 1):
        x0 = cx + sd * potw * 0.42
        drop = min(size * rng.uniform(0.7, 1.0), 530 - top)
        pts = [(x0, top + 2), (x0 + sd * size * 0.2, top + drop * 0.45), (x0 + sd * size * 0.1, top + drop)]
        c.path(f"M{P(*pts[0])} Q{P(x0 + sd * size * 0.35, top + drop * 0.5)} {P(*pts[2])}", fill="none",
               stroke=darken(col, 0.2), sw=3)
        for j, (px, py) in enumerate(pts[1:]):
            c.shape_c("heart", px + sd * 8, py, size * 0.22, size * 0.22, fill=col if j % 2 else lighten(col, 0.12),
                      rot=sd * 20 + 180)
    for i in range(3):
        a = -135 + 45 * i
        bx, by = pol(cx, top + 2, size * 0.28, a)
        c.shape_c("heart", bx, by, size * 0.34, size * 0.34, fill=col if i % 2 else darken(col, 0.1), rot=a + 270)
    return top - size * 0.45


PLANTS = {
    "cactus": (cactus, "a cactus", ["#5e9b5a", "#4f8f6b", "#6fa565", "#3f7f62"]),
    "barrel": (barrel, "a round barrel cactus", ["#6aa564", "#58936d", "#7aad6a"]),
    "succulent": (succulent, "a succulent rosette", ["#7fb59a", "#88b28a", "#9bbfa7", "#b2a6cc"]),
    "snake": (snake, "a snake plant", ["#3e7b4f", "#4c8a58", "#2f6b48"]),
    "leafy": (leafy, "a leafy houseplant", ["#4f8a4b", "#3f7d5c", "#5f9a4e"]),
    "pilea": (pilea, "a round-leaved pilea", ["#5f9a4e", "#6aa64f", "#4f8a4b"]),
    "trailing": (trailing, "a trailing pothos", ["#5b9a4d", "#6aa64f", "#4e8f55"]),
}


@reg("life_plants", weight=1.1)
def gen_plants(rng):
    c = Canvas()
    shelf = rng.random() < 0.5
    pool = pick(rng, [BG_LIGHT, BG_LIGHT, BG_BOLD, BG_DARK])
    wname, wh = pick(rng, pool)
    c.bg(lin(90, lighten(wh, 0.12), darken(wh, 0.04)) if rng.random() < 0.6 else wh)
    n = rng.choices([1, 2, 3, 4], [3, 4, 3, 1])[0]
    if shelf:
        sy = rng.randint(400, 440)
        base = sy + 3
        scol = pick(rng, [("wooden", "#b9835a"), ("white", "#f4f2ee"), ("light wood", "#d9b48a"), ("dark wood", "#6e4630")])
        c.rect(60, sy, 840, 20, fill=lin(90, lighten(scol[1], 0.1), darken(scol[1], 0.1)),
               shadow=(18, 10, A("#000000", 30)))
        surf = f"a {scol[0]} shelf"
    else:
        ty = rng.randint(400, 450)
        surf = table(c, rng, ty)
        base = ty + 25
    xs = None
    if rng.random() < 0.4 and n == 1:
        # round mirror accent on the wall
        if n == 1:
            px = rng.choice([340, 620])
            xs = [px]
            fx = 960 - px + rng.uniform(-40, 40)
        else:
            fx = 480
        c.circle(fx, 170, 80, fill=A("#ffffff", 35), stroke=A(darken(wh, 0.25), 60), sw=6)
        extra = ["a round mirror on the wall"]
    else:
        extra = []
    kinds = rng.sample(list(PLANTS), n) if rng.random() < 0.75 else [pick(rng, list(PLANTS)) for _ in range(n)]
    span = {1: 0, 2: 300, 3: 500, 4: 660}[n]
    if xs is None:
        xs = [480 - span / 2 + span * i / max(1, n - 1) + rng.uniform(-20, 20) for i in range(n)] if n > 1 else [rng.choice([480, rng.uniform(380, 580)])]
    descs = []
    scale = {1: 1.5, 2: 1.2, 3: 1.0, 4: 0.85}[n]
    for k, x in zip(kinds, xs):
        fn, noun, greens = PLANTS[k]
        pname, pcol = pick(rng, POT_COLS)
        w = rng.uniform(90, 120) * scale
        h = w * rng.uniform(0.75, 0.95)
        style = pick(rng, ["plain", "rim", "band", "round"])
        size = rng.uniform(120, 170) * scale if k in ("cactus", "snake", "leafy", "pilea", "trailing") else rng.uniform(80, 110) * scale
        size = min(size, base - h - 40)
        gcol = pick(rng, greens)
        # plant first, then pot over its base
        tmp = Canvas()
        top = draw_pot(tmp, rng, x, base, w, h, pcol, style)
        if k == "trailing":
            fn(c, rng, x, top + 4, size, gcol, w)
        else:
            fn(c, rng, x, top + 4, size, gcol)
        c.lines += tmp.lines
        if k in ("cactus", "barrel") and rng.random() < 0.5:
            fy = top + 4 - (size if k == "cactus" else size * 0.85)
            fx = x
            c.shape_c("star6", fx, fy, 26 * scale, 26 * scale, fill=pick(rng, ["#f27a9a", "#f5b13d", "#ee6c5a"]), adj=30)
            c.circle(fx, fy, 5 * scale, fill="#fff1a8")
            noun += " with a little flower"
        descs.append(f"{noun} in a {pname} pot")
    if n == 1:
        core = descs[0]
    else:
        core = pick(rng, [join3(descs), f"{['', '', 'two', 'three', 'four'][n]} potted plants: {join3(descs)}"])
    core += f" on {surf}"
    extras = [f"{article(wname)} {wname} wall"] + extra
    short = pick(rng, ["potted plants on a shelf" if shelf else "potted plants on a table",
                       f"{['', 'a', 'two', 'three', 'four'][n]} houseplant{'s' if n > 1 else ''} in pots",
                       descs[0] if n == 1 else f"{n} potted plants"])
    style = pick(rng, ["flat vector", "cozy flat", "minimal", "modern flat", None])
    return say(rng, core, extras, style, short), c.dsl()


# ------------------------------------------------------------------ mushrooms
SHROOMS = [  # name, cap colour, spot colour or None, stem colour
    ("red", "#d8392f", "#fff6e8", "#f3e6d0"),
    ("red", "#c9302c", "#fff6e8", "#efe2cb"),
    ("brown", "#8a5a3b", None, "#efe3cf"),
    ("tan", "#c79a6b", None, "#f4ead8"),
    ("orange", "#e57a35", "#ffe7c7", "#f6e8d3"),
    ("purple", "#8f63b8", "#efe1ff", "#efe7f4"),
    ("pink", "#e98aa5", "#fff0f4", "#f8eee8"),
    ("blue", "#4c7fd0", "#e3f0ff", "#eef2f6"),
]


def mushroom(c, rng, x, by, h, capw, cap, spot, stemc, glow=None, shape="dome"):
    """Mushroom standing on by. h = stem height, capw = cap half width."""
    sw = capw * rng.uniform(0.26, 0.34)
    tilt = rng.uniform(-7, 7)
    cy = by - h
    c.path(f"M{P(x - sw, by)} Q{P(x - sw * 0.45, by - h * 0.5)} {P(x - sw * 0.6, cy)} L{P(x + sw * 0.6, cy)} "
           f"Q{P(x + sw * 0.45, by - h * 0.5)} {P(x + sw, by)} Z", fill=lin(0, stemc, darken(stemc, 0.15)))
    ch = capw * (0.85 if shape == "dome" else 0.55 if shape == "flat" else 1.1)
    c.ell(x, cy + 2, capw * 0.9, capw * 0.14, fill=darken(stemc, 0.22), rot=tilt)
    kw = {"glow": glow} if glow else {}
    fill = rad(lighten(cap, 0.2), cap, darken(cap, 0.15)) if not glow else lin(90, lighten(cap, 0.3), cap)
    if shape == "cone":
        w = capw
        c.path(f"M{P(x - w, cy)} C{P(x - w * 0.55, cy - ch * 0.45)} {P(x - w * 0.25, cy - ch)} {P(x, cy - ch)} "
               f"C{P(x + w * 0.25, cy - ch)} {P(x + w * 0.55, cy - ch * 0.45)} {P(x + w, cy)} "
               f"Q{P(x, cy + w * 0.18)} {P(x - w, cy)} Z", fill=fill, rot=tilt, **kw)
    else:
        c.shape("chord", x - capw, cy - ch, 2 * capw, 2 * ch, adj=[180, 0], rot=tilt, fill=fill, **kw)
    if spot:
        ns = rng.randint(3, 4) if capw > 60 else 2
        for i in range(ns):
            a = -160 + 140 * (i + rng.uniform(0.25, 0.75)) / ns
            rr = rng.uniform(0.4, 0.7)
            if shape == "cone":
                rr = rng.uniform(0.25, 0.4)
                a = -150 + 120 * (i + rng.uniform(0.25, 0.75)) / ns
            sx, sy = pol(x, cy, ch * rr, a)
            sx = x + (sx - x) * capw / ch * (0.8 if shape == "cone" else 1)
            c.ell(sx, sy, capw * rng.uniform(0.08, 0.12), capw * rng.uniform(0.06, 0.09), fill=A(spot, 92))
    return cy - ch


@reg("life_mushrooms", weight=1.0)
def gen_mushrooms(rng):
    c = Canvas()
    night = rng.random() < 0.3
    details = []
    soil = False
    if night:
        sky = pick(rng, [("deep blue", "#121a3a", "#2b3f73"), ("purple", "#1d1236", "#4a2f6e"), ("teal", "#0d2a2e", "#1f5459")])
        c.bg(lin(90, sky[1], sky[2]))
        ground = pick(rng, ["#1d3a2c", "#24402f", "#2c2a40"])
        bgw = f"a dark {sky[0]} night sky"
    else:
        name, h = pick(rng, BG_LIGHT + BG_BOLD)
        c.bg(lin(90, lighten(h, 0.15), h) if rng.random() < 0.7 else h)
        ground = pick(rng, ["#6c9a52", "#5d8a4a", "#7aa35a", "#8a6a4a", "#5b7f4f"])
        if ground == "#8a6a4a":
            soil = True
        bgw = f"{article(name)} {name} background"
    gy = rng.randint(410, 460)
    if night:
        c.circle(rng.choice([150, 800]), rng.randint(90, 140), rng.randint(35, 50), fill="#fff4d6",
                 glow=(30, A("#fff4d6", 35)))
        details.append("a glowing moon")
    c.path(f"M-10 {gy + rng.randint(-10, 10)} Q{rng.randint(250, 700)} {gy - rng.randint(30, 60)} 970 {gy + rng.randint(-10, 10)} L970 545 L-10 545 Z",
           fill=lin(90, ground, darken(ground, 0.25)))
    kind = pick(rng, SHROOMS)
    mixed = rng.random() < 0.25
    n = rng.choices([1, 2, 3, 4], [2, 3, 4, 2])[0]
    cx = rng.uniform(380, 580)
    items = []
    sides = {-1: 0, 1: 0}
    for i in range(n):
        big = i == 0
        hh = rng.uniform(145, 200) if big else rng.uniform(65, 120)
        if n == 1:
            hh *= 1.25
        capw = hh * rng.uniform(0.7, 0.9)
        if big:
            x = cx
            bigw = capw
        else:
            sd = rng.choice([-1, 1]) if sides[-1] == sides[1] else (-1 if sides[-1] < sides[1] else 1)
            x = cx + sd * (bigw + capw * (0.5 + 1.6 * sides[sd]) + rng.uniform(0, 40))
            sides[sd] += 1
        items.append((x, hh, capw, pick(rng, SHROOMS) if mixed else kind))
    shape = pick(rng, ["dome", "dome", "flat", "cone"])
    glow = None
    gcol = None
    if night and rng.random() < 0.7:
        gname, gcol = pick(rng, [("aqua", "#7ef0e0"), ("blue", "#9fd7ff"), ("violet", "#c59bff"), ("golden", "#ffe27a")])
        glow = (18, A(gcol, 55))
    # back to front: smaller (further) first
    for (x, hh, capw, k) in sorted(items, key=lambda t: t[1]):
        by = gy + 20 + (hh < 100) * -8 + rng.uniform(0, 12)
        ground_shadow(c, x, by, capw * 0.6, 7, alpha=30)
        capc = gcol if glow else k[1]
        mushroom(c, rng, x, by, hh, capw, capc, k[2] if not glow else ("#ffffff" if k[2] else None), k[3], glow, shape)
    # grass tufts near the stems
    gc = lighten(ground, 0.22) if not night else lighten(ground, 0.12)
    for (x, hh, capw, k) in rng.sample(items, min(len(items), rng.randint(1, 3))):
        gx = x + rng.choice([-1, 1]) * capw * rng.uniform(0.3, 0.6)
        gb = gy + 45 + rng.uniform(0, 15)
        for a in (-112, -90, -68):
            c.path(leaf_d(gx, gb, a + rng.uniform(-6, 6), rng.uniform(35, 60), 5), fill=gc)
    if night:
        for _ in range(rng.randint(4, 7)):
            c.circle(rng.uniform(40, 920), rng.uniform(120, gy), rng.uniform(2.5, 4.5), fill="#fff7a8",
                     glow=(8, A("#ffe86a", 60)))
        details.append("fireflies")
    if glow:
        details.insert(0, f"softly glowing {gname} caps")
    names = sorted({k[0] for (_, _, _, k) in items})
    spotted = all(k[2] for (_, _, _, k) in items)
    shp = {"dome": "round", "flat": "flat", "cone": "pointed"}[shape]
    if glow:
        cdesc = f"{shp}-capped"
    else:
        cdesc = f"{join3(names)} {shp}-capped" + (" spotted" if spotted else "")
    noun = "mushroom" if n == 1 else f"{['', '', 'two', 'three', 'four', 'five'][n]} mushrooms"
    core = f"{article(cdesc) if n == 1 else ''} {cdesc} {noun}".strip() if n == 1 else f"{noun}, {cdesc}"
    core = (f"{'a ' if n == 1 else ''}{cdesc} {noun}" if n == 1 else f"{noun.split(' ')[0]} {cdesc} mushrooms")
    if n == 1:
        core = f"{article(cdesc)} {cdesc} mushroom"
    if night:
        core += " at night"
    elif soil:
        core += pick(rng, [" on brown earth", " growing from brown soil"])
    else:
        core += pick(rng, [" on a grassy hill", " growing on green ground", " in the grass"])
    extras = [bgw, "small grass tufts"] + details
    style = pick(rng, ["flat vector", "storybook", "cute flat", "minimal", None])
    short = f"{'magical glowing ' if glow else join3(names) + ' '}mushrooms{' at night' if night else ''}"
    return say(rng, core, extras, style, short), c.dsl()


# ------------------------------------------------------------------ tropical leaves
def frame_pt(bx, by, ang, u, v):
    """Local (u along ang, v perpendicular) -> canvas point."""
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return bx + u * ca - v * sa, by + u * sa + v * ca


def monstera(c, bx, by, ang, L, col, bgc, petiole=0.0, rng=None):
    if petiole:
        px, py = frame_pt(bx, by, ang, -petiole, 0)
        c.line(px, py, bx, by, darken(col, 0.1), max(4, L * 0.035))
    W = 0.72 * L
    f = lambda u, v: P(*frame_pt(bx, by, ang, u * L, v * W))  # noqa: E731
    c.path(f"M{f(0.1, 0)} C{f(-0.12, 0.62)} {f(0.72, 0.78)} {f(1, 0)} C{f(0.72, -0.78)} {f(-0.12, -0.62)} {f(0.1, 0)} Z",
           fill=lin(int(ang) % 360, darken(col, 0.08), lighten(col, 0.1)))
    # half-width profile of the right-hand cubic, sampled
    prof = []
    for j in range(41):
        t = j / 40
        cu = (1 - t) ** 3 * 0.1 + 3 * (1 - t) ** 2 * t * -0.12 + 3 * (1 - t) * t * t * 0.72 + t ** 3
        cv = 3 * (1 - t) ** 2 * t * 0.62 + 3 * (1 - t) * t * t * 0.78
        prof.append((cu, cv))
    def edge(u):
        return max((v for (pu, v) in prof if abs(pu - u) < 0.04), default=0.3)
    for side in (-1, 1):
        k = rng.randint(2, 3) if rng else 3
        for i in range(k):
            u = 0.28 + 0.5 * (i + 0.5) / k
            u1 = u + 0.1
            x0, y0 = frame_pt(bx, by, ang, u * L, side * 0.16 * W)
            x1, y1 = frame_pt(bx, by, ang, u1 * L, side * (edge(u1) * W + 3))
            c.line(x0, y0, x1, y1, bgc, max(4, L * 0.04))
    x1, y1 = frame_pt(bx, by, ang, 0.92 * L, 0)
    c.line(bx, by, x1, y1, A(lighten(col, 0.35), 80), max(2, L * 0.015))


def frond(c, rng, bx, by, ang, L, col):
    """Palm frond: curved rachis with leaflets."""
    bend = rng.choice([-1, 1]) * L * 0.15
    mx, my = frame_pt(bx, by, ang, L * 0.5, bend)
    ex, ey = frame_pt(bx, by, ang, L, bend * 0.3)
    c.path(f"M{P(bx, by)} Q{P(mx, my)} {P(ex, ey)}", fill="none", stroke=darken(col, 0.15), sw=max(3, L * 0.012))
    n = rng.randint(4, 5)
    for i in range(n):
        t = 0.25 + 0.7 * i / n
        # point on quadratic
        qx = (1 - t) ** 2 * bx + 2 * (1 - t) * t * mx + t * t * ex
        qy = (1 - t) ** 2 * by + 2 * (1 - t) * t * my + t * t * ey
        ll = L * (0.42 - 0.25 * t)
        for sd in (-1, 1):
            petal_e(c, qx, qy, ang + sd * 50, ll, ll * 0.13, col if (i + (sd > 0)) % 2 else darken(col, 0.1))


LEAF_SCHEMES = [
    ("cream", "#f3ecdf", ["#2f6b4f", "#3f8a5c", "#6aa84f", "#1f5545"]),
    ("blush pink", "#f4d9d3", ["#2f6b4f", "#4f8a4b", "#7aa35a", "#1f5545"]),
    ("terracotta", "#d98a67", ["#1f5545", "#2f6b4f", "#58904a", "#e9d6b8"]),
    ("navy", "#16233d", ["#2f7d5c", "#4fa36b", "#8cc27a", "#1f5d55"]),
    ("mustard", "#e5b54d", ["#1f5545", "#2f6b4f", "#3f8a5c", "#6aa84f"]),
    ("deep green", "#13302a", ["#2f7d5c", "#4f9a6b", "#7ab87a", "#a8d08d"]),
    ("off-white", "#f7f5f0", ["#1f4f45", "#3d7a6a", "#8cb87a", "#c5d9a8"]),
    ("lilac", "#ddd2ec", ["#2f6b4f", "#3f8a5c", "#4a7d6a", "#8aa86a"]),
    ("sky blue", "#bfe0ef", ["#1f5545", "#2f6b4f", "#58904a", "#88b04b"]),
]


@reg("life_leaves", weight=1.0)
def gen_leaves(rng):
    c = Canvas()
    bgname, bgc, greens = pick(rng, LEAF_SCHEMES)
    c.bg(bgc)
    layout = pick(rng, ["corners", "sides", "bottom", "single"])
    details = []
    if rng.random() < 0.4 and layout in ("corners", "sides"):
        acc, accn = pick(rng, [("#f7c873", "golden"), ("#f2a7a0", "pink"), ("#ffffff", "white"), ("#e8705a", "coral")])
        c.circle(480 + rng.uniform(-60, 60), 270 + rng.uniform(-30, 20), rng.uniform(90, 140), fill=A(acc, 90))
        details.append(f"a {accn} circle in the middle")
    if layout == "corners":
        anchors = rng.sample([(-20, -20), (980, -20), (-20, 560), (980, 560)], rng.randint(2, 3))
    elif layout == "sides":
        anchors = [(-30, rng.uniform(150, 390)), (990, rng.uniform(150, 390))]
    elif layout == "bottom":
        anchors = [(rng.uniform(200, 760), 580)]
    else:
        anchors = [(rng.choice([rng.uniform(100, 300), rng.uniform(660, 860)]), 580)]
    kinds_used = set()
    plan = []
    budget = 30
    for (ax, ay) in anchors:
        toward = math.degrees(math.atan2(270 - ay, 480 - ax))
        n = {"corners": rng.randint(2, 3), "sides": rng.randint(2, 3), "bottom": rng.randint(4, 5), "single": 1}[layout]
        spread = 70 if layout != "bottom" else 110
        for i in range(n):
            a = toward + (i - (n - 1) / 2) * spread / max(1, n - 1) + rng.uniform(-8, 8) if n > 1 else toward + rng.uniform(-15, 15)
            col = greens[(i + len(plan)) % len(greens)]
            kind = pick(rng, ["monstera", "monstera", "frond", "leaf", "leaf"])
            if layout == "single":
                kind = pick(rng, ["monstera", "frond"])
            cost = {"monstera": 8, "frond": 11, "leaf": 2}[kind]
            if cost > budget:
                kind, cost = "leaf", 2
            budget -= cost
            plan.append((kind, ax, ay, a, col))
    # monsteras at the back so their cut-outs show the background
    plan.sort(key=lambda t: t[0] != "monstera")
    for kind, ax, ay, a, col in plan:
        if kind == "monstera":
            L = rng.uniform(220, 300) if layout != "single" else rng.uniform(330, 380)
            pet = rng.uniform(60, 120)
            bx, by = frame_pt(ax, ay, a, pet, 0)
            monstera(c, bx, by, a, L, col, bgc, pet, rng)
            kinds_used.add("monstera leaves")
        elif kind == "frond":
            L = rng.uniform(300, 420) if layout != "single" else 480
            frond(c, rng, ax, ay, a, L, col)
            kinds_used.add("palm fronds")
        else:
            L = rng.uniform(220, 330)
            leaf(c, ax, ay, a, L, L * rng.uniform(0.14, 0.2), col, bend=rng.uniform(-30, 30))
            kinds_used.add("long pointed leaves")
    if rng.random() < 0.3:
        for _ in range(rng.randint(3, 6)):
            c.circle(rng.uniform(250, 710), rng.uniform(100, 440), rng.uniform(3, 7), fill=A(greens[-1], 70))
        details.append("small scattered dots")
    where = {"corners": "framing the corners", "sides": "reaching in from both sides",
             "bottom": "growing up from the bottom", "single": "rising from the bottom edge"}[layout]
    kinds = join3(sorted(kinds_used))
    core = pick(rng, [f"tropical {kinds} {where}", f"lush green {kinds} {where}"])
    if layout == "single":
        core = f"a single {'monstera leaf' if 'monstera leaves' in kinds_used else 'palm frond'} {where}"
    core += f" on {article(bgname)} {bgname} background" if rng.random() < 0.7 else ""
    if " background" not in core:
        details.append(f"a flat {bgname} background")
    if layout != "single" and rng.random() < 0.4:
        details.append("empty space in the centre")
    style = pick(rng, ["flat vector", "modern botanical", "minimal", "boho", None])
    return say(rng, core, details, style, f"tropical leaves on {bgname}"), c.dsl()


# ------------------------------------------------------------------ butterflies
BUTTERFLIES = [  # name, wing colour, inner colour, edge colour, spot colour
    ("orange monarch", "#f08a24", "#f7b04a", "#1d1a1a", "#ffffff"),
    ("blue morpho", "#2f7de1", "#7cc6ff", "#13213f", "#bfe6ff"),
    ("pink", "#ef7fa8", "#ffc2d6", "#7a2c4f", "#ffffff"),
    ("yellow", "#f5c842", "#fff0a0", "#3b2f1a", "#ffffff"),
    ("purple", "#8d5ad1", "#c9a6f5", "#2c1b47", "#f3e8ff"),
    ("teal", "#20a39e", "#8ee3d6", "#0f3b3a", "#e6fffb"),
    ("red", "#d9443a", "#f59a7a", "#2a1212", "#ffe7d6"),
]


def butterfly(c, rng, cx, cy, s, sty, tilt=0.0, detail=2):
    """Butterfly centred on its body at (cx, cy), wingspan ~ 2.5 s.
    detail: 2 full, 1 outlined wings + antennae, 0 wings + body only."""
    name, wc, ic, ec, sc = sty
    T = lambda x, y: frame_pt(cx, cy, tilt, x, y)  # noqa: E731
    sw = max(2, s * 0.04)
    for sd in (-1, 1):
        x, y = T(sd * 0.45 * s, 0.45 * s)
        c.shape_c("tear", x, y, 0.75 * s, 0.8 * s, fill=rad(ic, wc) if detail else wc, rot=tilt,
                  flip="h" if sd > 0 else None, stroke=ec if detail else None, sw=sw, adj=105)
        x, y = T(sd * 0.7 * s, -0.4 * s)
        c.shape_c("tear", x, y, 1.15 * s, 1.0 * s, fill=rad(ic, wc) if detail else lighten(wc, 0.1),
                  rot=tilt - sd * 8, flip=None if sd > 0 else "h", stroke=ec if detail else None, sw=sw, adj=100)
        if detail == 2:
            x, y = T(sd * 0.62 * s, -0.3 * s)
            c.shape_c("tear", x, y, 0.55 * s, 0.48 * s, fill=A(ic, 85), rot=tilt - sd * 8,
                      flip=None if sd > 0 else "h", adj=100)
            for (px, py, rr) in [(1.05, -0.72, 0.065), (0.84, -0.83, 0.05), (0.55, 0.62, 0.06)]:
                x, y = T(sd * px * s, py * s)
                c.circle(x, y, rr * s, fill=sc)
    bx, by = T(0, 0.05 * s)
    c.ell(bx, by, 0.09 * s, 0.5 * s, fill=lin(0, lighten(ec, 0.25), ec) if detail else ec, rot=tilt)
    if detail:
        hx, hy = T(0, -0.48 * s)
        c.circle(hx, hy, 0.1 * s, fill=ec)
        for sd in (-1, 1):
            ax, ay = T(sd * 0.35 * s, -1.0 * s)
            mx, my = T(sd * 0.05 * s, -0.85 * s)
            c.path(f"M{P(hx, hy)} Q{P(mx, my)} {P(ax, ay)}", fill="none", stroke=ec, sw=max(1.5, s * 0.025))
            if detail == 2:
                c.circle(ax, ay, max(2.5, 0.045 * s), fill=ec)


@reg("life_butterfly", weight=1.0)
def gen_butterfly(rng):
    c = Canvas()
    bgname, bgh, bgwords = backdrop(c, rng, pick(rng, [BG_LIGHT, BG_LIGHT, BG_BOLD, BG_DARK]))
    sty = pick(rng, BUTTERFLIES)
    mode = pick(rng, ["hero", "hero", "flower", "flock"])
    fname = cols = ""
    details = [bgwords]
    if mode == "hero":
        s = rng.uniform(125, 155)
        cx, cy = rng.choice([480, rng.uniform(380, 580)]), rng.uniform(270, 300)
        tilt = rng.choice([0, 0, rng.uniform(-20, 20)])
        if rng.random() < 0.4:
            c.circle(cx, cy, s * 1.6, fill=A("#ffffff", 30 if bgh not in dict(BG_DARK).values() else 12))
            details.append("a pale halo behind it")
        butterfly(c, rng, cx, cy, s, sty, tilt)
        extra = []
        if rng.random() < 0.5:
            sty2 = pick(rng, BUTTERFLIES)
            for _ in range(rng.randint(1, 2)):
                x = rng.choice([rng.uniform(90, 220), rng.uniform(740, 870)])
                butterfly(c, rng, x, rng.uniform(90, 450), rng.uniform(28, 40), sty2, rng.uniform(-30, 30), detail=0)
            extra.append(f"tiny {sty2[0].split(' ')[0]} butterflies fluttering nearby")
        details += extra
        core = f"{article(sty[0])} {sty[0]} butterfly with spread wings"
    elif mode == "flower":
        kind = pick(rng, ["daisy", "cosmos", "anemone", "poppy", "sunflower"])
        fcol = pick(rng, FLOWER_KINDS[kind][0])
        fx = rng.uniform(380, 580)
        fy = rng.uniform(330, 380)
        green = pick(rng, GREENS)
        stem(c, fx, 560, fx, fy, green, 7)
        leaf(c, fx, rng.uniform(450, 500), rng.choice([-140, -40]), 110, 26, green, bend=10)
        draw_head(c, rng, kind, fx, fy, rng.uniform(85, 105), FLOWER_COLS[fcol])
        s = rng.uniform(75, 95)
        butterfly(c, rng, fx + rng.uniform(-30, 30), fy - s * 1.2, s, sty, rng.uniform(-15, 15))
        fname = "sunflower" if kind == "sunflower" else f"{fcol} {('cosmos flower' if kind == 'cosmos' else kind)}"
        core = f"{article(sty[0])} {sty[0]} butterfly landing on {article(fname)} {fname}"
        details.append("a green stem")
    else:
        n = rng.randint(3, 4)
        pts = []
        for _ in range(80):
            if len(pts) >= n:
                break
            s = rng.uniform(50, 85)
            x, y = rng.uniform(110, 850), rng.uniform(100, 440)
            if all(math.hypot(x - a, y - b) > (s + ss) * 1.25 for a, b, ss in pts):
                pts.append((x, y, s))
        styles = rng.sample(BUTTERFLIES, min(3, len(pts))) if rng.random() < 0.6 else [sty]
        for i, (x, y, s) in enumerate(pts):
            butterfly(c, rng, x, y, s, styles[i % len(styles)], rng.uniform(-30, 30), detail=1 if len(pts) <= 3 else 0)
        cols = join3(sorted({st[0].split(" ")[-1] if st[0] != "orange monarch" else "monarch" for st in styles}))
        core = f"{['', 'one', 'two', 'three', 'four'][len(pts)]} {cols} butterflies fluttering"
        core = core.replace("monarch butterflies", "monarch butterflies")
    style = pick(rng, ["flat vector", "modern flat", "minimal", "whimsical flat", None])
    short = {"hero": f"{sty[0]} butterfly", "flower": f"butterfly on a {fname if mode == 'flower' else ''}",
             "flock": f"{cols if mode == 'flock' else ''} butterflies"}[mode]
    return say(rng, core, details, style, short), c.dsl()


# ------------------------------------------------------------------ fruit
FRUIT_COL = {"apple": ["#d63b34", "#8cc63f", "#e8483f"], "orange": ["#f39226"], "lemon": ["#f6d33c"],
             "pear": ["#b5cc4a", "#d7c24a"], "banana": ["#f5d04a"], "cherries": ["#b5192e"],
             "plum": ["#6b2d6f"], "peach": ["#f6a37a"]}


def fruit(c, rng, kind, x, by, r, col=None):
    """Side-view fruit resting on y=by. Returns a word for the caption."""
    col = col or pick(rng, FRUIT_COL[kind])
    lt, dk = lighten(col, 0.25), darken(col, 0.2)
    body = rad(lt, col, dk)
    if kind in ("apple", "orange", "plum", "peach"):
        cy = by - r * 0.95
        c.ell(x, cy, r, r * 0.95, fill=body)
        if kind == "apple":
            c.line(x, cy - r * 0.8, x + r * 0.1, cy - r * 1.25, "#6b4428", max(3, r * 0.08))
            leaf(c, x + r * 0.08, cy - r * 1.05, -30, r * 0.7, r * 0.18, "#4f8a4b", vein=False, grad=False)
        elif kind == "orange":
            c.shape_c("star5", x, cy - r * 0.85, r * 0.3, r * 0.22, fill="#5f8a3a", adj=30)
        elif kind == "peach":
            c.path(f"M{P(x, cy - r * 0.9)} Q{P(x - r * 0.35, cy)} {P(x - r * 0.1, cy + r * 0.8)}", fill="none",
                   stroke=A(dk, 50), sw=max(2, r * 0.05))
        c.ell(x - r * 0.4, cy - r * 0.35, r * 0.2, r * 0.13, fill=A("#ffffff", 45), rot=-40)
        names = {"#d63b34": "red apple", "#e8483f": "red apple", "#8cc63f": "green apple"}
        return names.get(col, kind)
    if kind == "lemon":
        cy = by - r * 0.8
        c.ell(x - r * 1.18, cy, r * 0.18, r * 0.14, fill=col)
        c.ell(x + r * 1.18, cy, r * 0.18, r * 0.14, fill=col)
        c.ell(x, cy, r * 1.2, r * 0.82, fill=body)
        c.ell(x - r * 0.45, cy - r * 0.35, r * 0.28, r * 0.12, fill=A("#ffffff", 45), rot=-15)
        return "lemon"
    if kind == "pear":
        cy = by - r * 0.95
        f = lambda u, v: P(x + u * r, cy + v * r)  # noqa: E731
        c.path(f"M{f(0, -1.3)} C{f(.34, -1.3)} {f(.36, -.6)} {f(.7, -.15)} C{f(1.05, .35)} {f(.8, .95)} {f(0, .95)} "
               f"C{f(-.8, .95)} {f(-1.05, .35)} {f(-.7, -.15)} C{f(-.36, -.6)} {f(-.34, -1.3)} {f(0, -1.3)} Z",
               fill=rad(lt, col, dk))
        c.line(x, cy - r * 1.25, x + r * 0.15, cy - r * 1.6, "#6b4428", max(3, r * 0.08))
        c.ell(x - r * 0.42, cy + r * 0.1, r * 0.13, r * 0.28, fill=A("#ffffff", 40))
        return "pear"
    if kind == "banana":
        c.shape_c("moon", x, by - r * 0.75, r * 1.1, r * 2.8, fill=lin(90, lt, col, dk), rot=-90, adj=55)
        c.circle(x - r * 1.35, by - r * 0.72, r * 0.1, fill="#5a4022")
        return "banana"
    if kind == "cherries":
        tops = (x + r * 0.2, by - r * 3.2)
        for dx in (-0.75, 0.75):
            cx = x + dx * r
            c.path(f"M{P(cx, by - r * 1.6)} Q{P(cx + dx * r * 0.2, by - r * 2.6)} {P(*tops)}", fill="none",
                   stroke="#5d7a32", sw=max(2.5, r * 0.1))
        leaf(c, tops[0], tops[1], -20, r * 1.4, r * 0.35, "#4f8a4b", vein=False, grad=False)
        for dx in (-0.75, 0.75):
            cx = x + dx * r
            c.circle(cx, by - r * 0.85, r * 0.85, fill=rad("#e0475a", col, darken(col, 0.3)))
            c.circle(cx - r * 0.3, by - r * 1.15, r * 0.16, fill=A("#ffffff", 55))
        return "cherries"
    return kind


def watermelon_slice(c, x, y, R, rot=0):
    """Wedge with apex at (x, y) pointing up, arc below."""
    for f, col in ((1, "#3d8a3f"), (0.93, "#e9f2d0"), (0.86, "#ef4b57")):
        c.shape("pie", x - R * f, y - R * f, 2 * R * f, 2 * R * f, fill=col, adj=[50, 130], rot=rot)
    for i, (u, v) in enumerate([(0.45, -0.12), (0.5, 0.15), (0.68, -0.25), (0.7, 0.05), (0.66, 0.32)]):
        px, py = frame_pt(x, y, 90 + rot, u * R, v * R)
        c.ell(px, py, R * 0.035, R * 0.055, fill="#2b1d1d", rot=rot)


def orange_half(c, x, y, r, col):
    c.circle(x, y, r, fill=col)
    c.circle(x, y, r * 0.9, fill=lighten(col, 0.7))
    c.circle(x, y, r * 0.82, fill=rad(lighten(col, 0.35), lighten(col, 0.1)))
    for k in range(4):
        a = 45 * k
        x0, y0 = pol(x, y, r * 0.82, a)
        x1, y1 = pol(x, y, r * 0.82, a + 180)
        c.line(x0, y0, x1, y1, lighten(col, 0.7), max(2, r * 0.05))
    c.circle(x, y, r * 0.1, fill=lighten(col, 0.7))


@reg("life_fruit", weight=1.2)
def gen_fruit(rng):
    c = Canvas()
    mode = pick(rng, ["bowl", "row", "row", "flatlay", "watermelon"])
    if mode == "flatlay":
        bgname, bgh, bgw = backdrop(c, rng, pick(rng, [BG_LIGHT, BG_BOLD]), "flat")
        citrus = pick(rng, [("orange", "#f39226"), ("lemon", "#f2cf35"), ("grapefruit", "#f07a5a"), ("lime", "#8cc63f")])
        n = rng.randint(3, 5)
        pts = []
        for _ in range(80):
            if len(pts) >= n:
                break
            r = rng.uniform(60, 105)
            x, y = rng.uniform(90, 870), rng.uniform(80, 460)
            if all(math.hypot(x - a, y - b) > (r + rr) * 1.05 for a, b, rr in pts):
                pts.append((x, y, r))
        for i, (x, y, r) in enumerate(pts):
            if i % 3 == 2:
                c.circle(x, y + 6, r, fill=A("#000000", 15), soft=8)
                c.circle(x, y, r, fill=rad(lighten(citrus[1], 0.25), citrus[1], darken(citrus[1], 0.12)))
                leaf(c, x + r * 0.5, y - r * 0.7, -40, r * 0.8, r * 0.2, "#4f8a4b", vein=False, grad=False)
            else:
                orange_half(c, x, y, r, citrus[1])
        core = f"sliced {citrus[0]}s seen from above" if rng.random() < 0.5 else f"a flat lay of {citrus[0]} halves and whole {citrus[0]}s"
        return say(rng, core, [bgw, "juicy segments"], pick(rng, ["flat vector", "minimal", "summer flat", None]),
                   f"{citrus[0]} slices on {bgname}"), c.dsl()
    wname, wh, twords, ty = wall_and_table(c, rng, ty=rng.randint(320, 370), dark_ok=True)
    extras = [f"{twords} against {article(wname)} {wname} wall"]
    if mode == "watermelon":
        n = rng.randint(1, 3)
        R = rng.uniform(250, 300) if n == 1 else rng.uniform(180, 220)
        span = 0 if n == 1 else R * 1.35 * (n - 1)
        for i in range(n):
            x = 480 - span / 2 + (span * i / max(1, n - 1))
            base = ty + rng.uniform(80, 110)
            ground_shadow(c, x, base, R * 0.6, 9)
            watermelon_slice(c, x, base - R, R)
        core = f"{['', 'a', 'two', 'three'][n]} watermelon slice{'s' if n > 1 else ''} standing on {twords}"
        return say(rng, core, extras[1:] + [f"{article(wname)} {wname} wall", "black seeds"],
                   pick(rng, ["flat vector", "summery flat", "minimal", None]), "watermelon slices"), c.dsl()
    words = []
    if mode == "bowl":
        bx = rng.uniform(400, 560)
        bw = rng.uniform(190, 240)
        bh = bw * rng.uniform(0.5, 0.62)
        bby = ty + rng.uniform(90, 130)
        rim = bby - bh
        bname, bcol = pick(rng, VASE_COLS)
        ground_shadow(c, bx, bby, bw * 0.8, 12)
        kinds = rng.sample(["apple", "orange", "lemon", "pear", "plum", "peach"], rng.randint(2, 3))
        # back row then front row of fruit peeking above the rim
        slots = [(-0.55, 0.0), (0.0, -0.25), (0.55, 0.0), (-0.28, 0.2), (0.3, 0.22)]
        for i, (fx, fy) in enumerate(slots[: rng.randint(4, 5)]):
            k = kinds[i % len(kinds)]
            r = bw * rng.uniform(0.25, 0.3)
            words.append(fruit(c, rng, k, bx + fx * bw, rim + fy * bw * 0.4 + r * 0.6, r))
        c.shape("chord", bx - bw, rim - bh, 2 * bw, 2 * bh, fill=lin(0, lighten(bcol, 0.2), bcol, darken(bcol, 0.2)), adj=[0, 180])
        c.ell(bx, rim, bw, bw * 0.06, fill=darken(bcol, 0.15))
        if rng.random() < 0.5:
            c.rect(bx - bw * 0.72, rim + bh * 0.35, bw * 1.44, bh * 0.12, fill=A(lighten(bcol, 0.4), 80))
        main = f"{article(bname)} {bname} fruit bowl"
    else:
        n = rng.randint(2, 4)
        kinds = [pick(rng, ["apple", "orange", "lemon", "pear", "banana", "cherries", "peach"]) for _ in range(n)]
        n = min(n, 3) if rng.random() < 0.6 else n
        span = rng.uniform(440, 640) if n > 2 else rng.uniform(260, 360)
        span = min(span, 600 if n > 3 else 560)
        base = ty + rng.uniform(80, 120)
        for i, k in enumerate(kinds):
            x = 480 - span / 2 + span * i / (n - 1) + rng.uniform(-15, 15)
            r = rng.uniform(70, 92) if k != "cherries" else rng.uniform(30, 36)
            if k == "banana":
                r = rng.uniform(60, 70)
            ground_shadow(c, x, base, r * (1.1 if k != "cherries" else 2.2), 9)
            words.append(fruit(c, rng, k, x, base, r))
        main = None
    uniq = []
    for w in words:
        if w not in uniq:
            uniq.append(w)
    plural = [w if w == "cherries" else w + ("es" if w.endswith("ch") else "s") for w in uniq]
    if main:
        core = f"{main} filled with {join3(plural)} on {twords}"
        extras = [f"{article(wname)} {wname} wall", "soft shadows"]
    else:
        items = [f"{article(w)} {w}" if words.count(w) == 1 else f"{words.count(w)} {plural[uniq.index(w)]}"
                 for w in uniq]
        items = [i.replace("a cherries", "a pair of cherries").replace("2 cherries", "two pairs of cherries") for i in items]
        short_items = join3(items)
        core = f"still life of {join3(items)} on {twords}"
        core = article(core) + " " + core
        extras = [f"{article(wname)} {wname} wall", "soft shadows"]
    style = pick(rng, ["flat vector", "modern flat", "minimal", "kitchen", None])
    short = f"fruit still life with {short_items}" if not main else f"fruit bowl with {join3(plural)}"
    return say(rng, core, extras, style, short), c.dsl()


# ------------------------------------------------------------------ coffee & tea
CUP_COLS = [("white", "#f4f2ee"), ("mint", "#9fd8c4"), ("pink", "#f0a8b8"), ("mustard", "#e2ad3e"),
            ("terracotta", "#cf7652"), ("navy", "#2c3f66"), ("sky blue", "#8ec5e8"), ("black", "#2e2e33"),
            ("lilac", "#bba7de"), ("red", "#d9473f"), ("sage", "#a7bb98")]


def steam(c, x, top, h, n=3, col="#ffffff", alpha=55, w=6):
    for i in range(n):
        sx = x + (i - (n - 1) / 2) * w * 4.2
        amp = w * 2.2 * (1 if i % 2 else -1)
        c.path(f"M{P(sx, top)} Q{P(sx + amp, top - h * 0.25)} {P(sx, top - h * 0.5)} "
               f"Q{P(sx - amp, top - h * 0.75)} {P(sx, top - h)}", fill="none", stroke=A(col, alpha), sw=w)


def mug(c, rng, x, by, w, h, col, drink="#5a3420", art=False):
    """Mug standing on by, body width w height h."""
    dk, lt = darken(col, 0.15), lighten(col, 0.15)
    ground_shadow(c, x, by, w * 0.65, 8)
    hs = h * 0.6
    c.shape_c("donut", x + w / 2, by - h * 0.52, hs, hs, fill=dk, adj=22)
    c.shape("rrect", x - w / 2, by - h, w, h, fill=lin(0, lt, col, dk), adj=14)
    c.ell(x, by - h, w / 2, w * 0.1, fill=darken(col, 0.08))
    c.ell(x, by - h + 2, w / 2 - 6, w * 0.08, fill=rad(lighten(drink, 0.15), drink))
    if art:
        c.shape_c("heart", x, by - h + 2, w * 0.18, w * 0.1, fill="#f3e2c7")
    return by - h


def teacup(c, rng, x, by, w, col, drink="#b56a2c"):
    """Teacup on a saucer. w = cup half-width."""
    dk, lt = darken(col, 0.15), lighten(col, 0.15)
    ground_shadow(c, x, by + 4, w * 1.5, 10)
    c.ell(x, by - 4, w * 1.55, w * 0.22, fill=lin(90, lt, dk))
    c.ell(x, by - 8, w * 1.0, w * 0.12, fill=A(darken(col, 0.25), 50))
    h = w * 0.95
    top = by - 8 - h
    c.shape_c("donut", x + w * 0.95, top + h * 0.38, w * 0.5, w * 0.45, fill=dk, adj=20)
    c.shape("chord", x - w, top - h, 2 * w, 2 * h, fill=lin(0, lt, col, dk), adj=[0, 180])
    c.ell(x, top, w, w * 0.16, fill=darken(col, 0.06))
    c.ell(x, top + 2, w - 6, w * 0.12, fill=rad(lighten(drink, 0.2), drink))
    return top


def teapot(c, rng, x, by, r, col):
    dk, lt = darken(col, 0.18), lighten(col, 0.2)
    ground_shadow(c, x, by, r * 1.2, 10)
    cy = by - r * 0.9
    c.path(f"M{P(x + r * 0.75, cy + r * 0.1)} Q{P(x + r * 1.25, cy + r * 0.05)} {P(x + r * 1.55, cy - r * 0.6)} "
           f"L{P(x + r * 1.42, cy - r * 0.66)} Q{P(x + r * 1.2, cy - r * 0.25)} {P(x + r * 0.7, cy - r * 0.3)} Z", fill=col)
    c.shape_c("donut", x - r * 0.95, cy - r * 0.05, r * 0.8, r * 0.75, fill=dk, adj=16)
    c.shape_c("rrect", x, by - r * 0.06, r * 1.1, r * 0.14, fill=dk, adj=50)
    c.ell(x, cy, r, r * 0.88, fill=rad(lt, col, dk))
    c.shape("chord", x - r * 0.5, cy - r * 0.88 - r * 0.3, r, r * 0.6, fill=dk, adj=[180, 0])
    c.circle(x, cy - r * 1.22, r * 0.11, fill=dk)
    c.ell(x - r * 0.4, cy - r * 0.35, r * 0.18, r * 0.1, fill=A("#ffffff", 45), rot=-35)
    if rng.random() < 0.5:
        c.ell(x, cy + r * 0.1, r * 0.98, r * 0.12, fill=A(lighten(col, 0.5), 70))
        return " with a pale stripe"
    return ""


def wall_frame(c, rng, x, y, wh):
    """Small framed picture on the wall (abstract landscape). Returns caption words."""
    w, h = rng.uniform(110, 150), rng.uniform(80, 120)
    if rng.random() < 0.4:
        h = w * 1.25
    fc = pick(rng, ["#f7f4ee", "#3a2e28", "#c9a46a", "#2b2b2e"])
    c.rect(x - w / 2, y - h / 2, w, h, fill=fc, shadow=(10, 5, A("#000000", 25)))
    ic = lighten(wh, 0.45) if sum(to3(wh)) < 450 else lighten(wh, 0.3)
    c.rect(x - w / 2 + 9, y - h / 2 + 9, w - 18, h - 18, fill=ic)
    kind = rng.random()
    acc = pick(rng, ["#e9a23b", "#e07a5f", "#81b29a", "#3d5a80", "#f2cc8f"])
    if kind < 0.5:
        c.circle(x + w * 0.12, y - h * 0.12, min(w, h) * 0.18, fill=acc)
        c.path(f"M{P(x - w / 2 + 9, y + h * 0.25)} Q{P(x, y - h * 0.05)} {P(x + w / 2 - 9, y + h * 0.2)} "
               f"L{P(x + w / 2 - 9, y + h / 2 - 9)} L{P(x - w / 2 + 9, y + h / 2 - 9)} Z", fill=darken(acc, 0.1) if kind < 0.25 else "#81a27a")
        return "a framed sun-and-hills print on the wall"
    c.shape("chord", x - w * 0.28, y - h * 0.2, w * 0.56, h * 0.6, fill=acc, adj=[180, 0])
    c.rect(x - w * 0.28, y + h * 0.1, w * 0.56, 6, fill=darken(acc, 0.3))
    return "a framed abstract print on the wall"


def cookie(c, x, y, r):
    c.circle(x, y, r, fill=rad("#e3b277", "#c98d4f"))
    for (u, v) in ((-0.35, -0.2), (0.3, -0.35), (0.1, 0.3), (-0.2, 0.4), (0.45, 0.15)):
        c.circle(x + u * r, y + v * r * 0.5, r * 0.1, fill="#4a2c1a")


@reg("life_coffee", weight=1.0)
def gen_coffee(rng):
    c = Canvas()
    mode = pick(rng, ["mug", "mug", "cup", "teapot", "pair"])
    wname, wh, twords, ty = wall_and_table(c, rng, ty=rng.randint(330, 380), dark_ok=True)
    extras = [f"{article(wname)} {wname} wall"]
    steamc = "#ffffff" if sum(to3(wh)) < 600 else darken(wh, 0.25)
    sides = []
    if mode == "mug":
        cname, col = pick(rng, CUP_COLS)
        x = rng.choice([480, rng.uniform(380, 580)])
        w, h = rng.uniform(150, 180), rng.uniform(160, 190)
        by = ty + rng.uniform(80, 110)
        art = rng.random() < 0.4
        top = mug(c, rng, x, by, w, h, col, art=art)
        steam(c, x, top - 20, rng.uniform(90, 130), rng.choice([2, 3]), steamc, w=7)
        drink = "a latte with heart latte art" if art else "hot coffee"
        core = f"{article(cname)} {cname} mug of {drink} with rising steam on {twords}"
        short = f"{cname} coffee mug with steam"
    elif mode == "cup":
        cname, col = pick(rng, CUP_COLS)
        x = rng.choice([480, rng.uniform(380, 580)])
        w = rng.uniform(80, 98)
        by = ty + rng.uniform(90, 120)
        drink = pick(rng, [("tea", "#b56a2c"), ("coffee", "#5a3420"), ("green tea", "#9aa63c")])
        top = teacup(c, rng, x, by, w, col, drink[1])
        steam(c, x, top - 20, rng.uniform(90, 130), rng.choice([2, 3]), steamc, w=6)
        core = f"{article(cname)} {cname} cup of {drink[0]} on a saucer with steam, on {twords}"
        short = f"cup of {drink[0]}"
    elif mode == "teapot":
        cname, col = pick(rng, CUP_COLS)
        x = rng.uniform(330, 430)
        r = rng.uniform(105, 125)
        by = ty + rng.uniform(85, 110)
        stripe = teapot(c, rng, x, by, r, col)
        steam(c, x + r * 1.52, by - r * 1.65, rng.uniform(60, 90), 1, steamc, w=6)
        c2name, col2 = (cname, col) if rng.random() < 0.6 else pick(rng, CUP_COLS)
        teacup(c, rng, x + r * 2.5, by + 12, r * 0.48, col2, "#b56a2c")
        core = f"{article(cname)} {cname} teapot{stripe} and a matching teacup on {twords}" if c2name == cname else \
            f"{article(cname)} {cname} teapot{stripe} next to {article(c2name)} {c2name} teacup on {twords}"
        extras.append("a wisp of steam from the spout")
        short = f"{cname} teapot and teacup" if c2name == cname else f"{cname} teapot and {c2name} teacup"
    else:
        (n1, c1), (n2, c2) = rng.sample(CUP_COLS, 2)
        by = ty + rng.uniform(85, 110)
        for x, col in ((rng.uniform(300, 350), c1), (rng.uniform(610, 660), c2)):
            top = mug(c, rng, x, by, 130, 145, col, art=False)
            steam(c, x, top - 18, 90, 2, steamc, w=6)
        core = f"two coffee mugs, one {n1} and one {n2}, steaming on {twords}"
        short = "two mugs of coffee"
    if rng.random() < 0.35:
        fx = rng.choice([170, 790]) if mode in ("pair",) else 780 if mode == "teapot" else (170 if x > 480 else 790)
        extras.append(wall_frame(c, rng, fx, rng.uniform(140, 190), wh))
    if rng.random() < 0.45 and mode != "pair":
        side = pick(rng, ["cookies", "macarons", "book"])
        sx = pick(rng, [150, 810]) if mode != "teapot" else 140
        sy = ty + rng.uniform(95, 125)
        if side == "cookies":
            ground_shadow(c, sx, sy + 6, 85, 8)
            c.ell(sx, sy, 95, 20, fill=lin(90, "#ffffff", "#dcdad5"))
            cookie(c, sx - 25, sy - 12, 38)
            cookie(c, sx + 30, sy - 22, 36)
            sides.append("a plate of chocolate chip cookies")
        elif side == "macarons":
            mc = pick(rng, [("pink", "#f2a7bd"), ("mint", "#a8e0c8"), ("lavender", "#c8b6ea"), ("yellow", "#f5d97a")])
            for k in range(2):
                mx, my = sx + (k - 0.5) * 80, sy - 10
                ground_shadow(c, mx, my + 22, 36, 5)
                c.ell(mx, my + 10, 38, 14, fill=darken(mc[1], 0.05))
                c.rect(mx - 33, my - 3, 66, 10, fill="#fbf3e6")
                c.ell(mx, my - 8, 38, 16, fill=rad(lighten(mc[1], 0.2), mc[1]))
            sides.append(f"two {mc[0]} macarons")
        else:
            bcols = rng.sample(["#c8553d", "#2c3f66", "#e2ad3e", "#3f8f8b", "#f4f2ee", "#8f63b8"], 3)
            for k, bc in enumerate(bcols):
                bw2 = 150 - k * 12 + rng.uniform(-6, 6)
                c.shape("rrect", sx - bw2 / 2 + rng.uniform(-8, 8), sy - 24 * (k + 1) + 10, bw2, 24, fill=bc, adj=12,
                        shadow=(6, 3, A("#000000", 25)) if k == 0 else None)
            sides.append("a small stack of books")
    style = pick(rng, ["cozy flat", "flat vector", "minimal", "hygge", None])
    return say(rng, core, sides + extras, style, short), c.dsl()


# ------------------------------------------------------------------ sweets
SCOOPS = [("strawberry", "#f4a1b5"), ("mint", "#a8e6cf"), ("vanilla", "#fbefc8"), ("chocolate", "#7b4a2e"),
          ("blueberry", "#a9b8f0"), ("mango", "#ffc857"), ("pistachio", "#c5dc8f"), ("lavender", "#cdb4ec")]
SPRINKLES = ["#ff6b8b", "#ffd23f", "#3bceac", "#5e60ce", "#ffffff", "#f78c40"]


def sprinkles(c, rng, cx, cy, rx, ry, n):
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        d = math.sqrt(rng.random())
        c.shape_c("rrect", cx + math.cos(a) * rx * d, cy + math.sin(a) * ry * d, 18, 6, fill=pick(rng, SPRINKLES),
                  rot=rng.uniform(0, 180), adj=50)


def ice_cream(c, rng, x, by, s, flavours, cherry):
    """Cone with scoops; cone tip at by."""
    h = s * 1.5
    top = by - h
    c.shape("tri", x - s * 0.5, top, s, h, fill=lin(0, "#ecbb73", "#c98b45"), flip="v")
    for x0 in (x - s * 0.3, x, x + s * 0.3):
        for k in (-1, 1):
            # line from the top edge parallel to one side until it meets the other side
            u = (s / 2 - k * (x0 - x)) / s
            if 0.08 < u < 0.95:
                c.line(x0, top + 2, x0 + k * s / 2 * u, top + h * u, A("#a8702f", 75), 2.5)
    yy = top
    for i, (fname, fc) in enumerate(flavours):
        r = s * (0.56 - 0.06 * i)
        cy = yy - r * 0.55
        c.circle(x, cy, r, fill=rad(lighten(fc, 0.2), fc, darken(fc, 0.12)))
        if i == 0:
            c.ell(x, yy, r * 1.02, r * 0.2, fill=darken(fc, 0.05))
            for dx, dl in ((-0.55, 0.32), (0.1, 0.45), (0.6, 0.25)):
                c.shape_c("rrect", x + dx * r, yy + r * dl / 2, r * 0.2, r * dl + r * 0.1, fill=darken(fc, 0.05), adj=50)
        c.ell(x - r * 0.4, cy - r * 0.4, r * 0.22, r * 0.12, fill=A("#ffffff", 55), rot=-30)
        yy = cy - r * 0.55
    if cherry:
        c.path(f"M{P(x + 2, yy - 20)} Q{P(x + 8, yy - 40)} {P(x + 20, yy - 48)}", fill="none", stroke="#5d7a32", sw=3)
        c.circle(x, yy - 12, s * 0.13, fill=rad("#ff5a6e", "#c8102e"))
    return yy


def cupcake(c, rng, x, by, s, liner, frost, top):
    """Cupcake: liner (trapezoid) + swirl frosting."""
    h = s * 0.75
    c.shape("trap", x - s * 0.5, by - h, s, h, fill=lin(0, lighten(liner, 0.15), darken(liner, 0.12)), flip="v", adj=14)
    for k in (-1, 0, 1):
        c.line(x + k * s * 0.22, by - h + 6, x + k * s * 0.18, by - 4, A(darken(liner, 0.25), 70), 3)
    ft = by - h
    for i, (w, hh) in enumerate([(0.62, 0.3), (0.48, 0.28), (0.32, 0.26)]):
        c.ell(x, ft - i * s * 0.2, s * w, s * hh, fill=rad(lighten(frost, 0.25), frost) if i == 2 else (frost if i % 2 == 0 else darken(frost, 0.06)))
    tip = ft - 2 * s * 0.2 - s * 0.26
    if top == "cherry":
        c.circle(x, tip - s * 0.06, s * 0.12, fill=rad("#ff5a6e", "#c8102e"))
    elif top == "sprinkles":
        sprinkles(c, rng, x, ft - s * 0.2, s * 0.45, s * 0.25, 7)
    elif top == "candle":
        c.rect(x - 5, tip - s * 0.4, 10, s * 0.42, fill=lin(0, "#ffffff", "#f4a1b5"))
        c.shape_c("tear", x, tip - s * 0.48, 16, 16, fill="#ffcf4a", rot=-45, adj=120, glow=(10, A("#ffb43b", 60)))
    return tip


def cake(c, rng, x, by, w, tiers, body, frost, candles):
    y = by
    ground_shadow(c, x, by + 6, w * 0.75, 10)
    c.ell(x, by + 4, w * 0.68, w * 0.07, fill=lin(90, "#ffffff", "#d9d6d0"))
    for t in range(tiers):
        tw = w * (1 - 0.25 * t)
        th = w * (0.36 if tiers == 1 else 0.28)
        c.shape("rrect", x - tw / 2, y - th, tw, th, fill=lin(0, lighten(body, 0.12), body, darken(body, 0.1)), adj=8)
        c.shape("wave", x - tw / 2 - 2, y - th - 4, tw + 4, th * 0.42, fill=frost, adj=[18, 0])
        c.rect(x - tw / 2 - 2, y - th - 6, tw + 4, th * 0.2, fill=frost)
        y -= th
    tw = w * (1 - 0.25 * (tiers - 1))
    for i in range(candles):
        cx = x - tw * 0.32 + tw * 0.64 * (i + 0.5) / candles
        ch = w * 0.2
        c.rect(cx - 7, y - 6 - ch, 14, ch, fill=lin(0, "#ffffff", pick(rng, ["#7ec8e3", "#f4a1b5", "#ffd166", "#b8e0a2"])))
        c.shape_c("tear", cx, y - 6 - ch - 15, 20, 20, fill=rad("#fff3b0", "#ffb43b"), rot=-45, adj=120,
                  glow=(14, A("#ffb43b", 55)))
    return y


@reg("life_sweets", weight=1.1)
def gen_sweets(rng):
    c = Canvas()
    mode = pick(rng, ["icecream", "icecream", "cupcake", "cake"])
    dark = rng.random() < 0.2
    bgname, bgh, bgw = backdrop(c, rng, BG_DARK if dark else pick(rng, [BG_LIGHT, BG_BOLD]),
                                pick(rng, ["flat", "grad", "radial"]))
    details = [bgw]
    if rng.random() < 0.3 and mode != "cake":
        for _ in range(rng.randint(5, 8)):
            c.circle(rng.uniform(30, 930), rng.uniform(30, 510), rng.uniform(5, 12), fill=A("#ffffff", rng.randint(25, 45)))
        details.append("soft confetti dots")
    if mode == "icecream":
        n = rng.choices([1, 2, 3], [4, 3, 2])[0]
        s = {1: 150, 2: 140, 3: 120}[n] * rng.uniform(0.9, 1.05)
        xs = [480] if n == 1 else [480 - 150 * (n - 1) + 300 * i + rng.uniform(-15, 15) for i in range(n)]
        if n == 2:
            xs = [480 - 140, 480 + 140]
        descs = []
        for x in xs:
            k = rng.choices([1, 2, 3], [3, 4, 2])[0] if n < 3 else rng.choice([1, 2])
            fl = rng.sample(SCOOPS, k)
            cherry = rng.random() < 0.5
            by = 500 if n == 1 else rng.uniform(480, 505)
            ice_cream(c, rng, x, by, s, fl, cherry)
            names = [f[0] for f in fl]
            descs.append(f"{['', 'one', 'two', 'three'][k]} scoop{'s' if k > 1 else ''} of {join3(names)}"
                         + (" topped with a cherry" if cherry else ""))
        if n == 1:
            core = f"an ice cream cone with {descs[0]}"
        else:
            core = f"{['', '', 'two', 'three'][n]} ice cream cones: " + "; ".join(descs)
        short = f"{descs[0].split(' of ')[1].split(' topped')[0]} ice cream cone" if n == 1 else "ice cream cones"
    elif mode == "cupcake":
        n = rng.choices([1, 2, 3], [3, 3, 3])[0]
        s = {1: 200, 2: 160, 3: 135}[n]
        xs = [480] if n == 1 else [480 + (i - (n - 1) / 2) * s * 1.45 for i in range(n)]
        lname, liner = pick(rng, [("pink", "#f28fab"), ("mint", "#6fcfb0"), ("yellow", "#f6c445"), ("blue", "#6aa9e0"),
                                  ("red", "#e05555"), ("lilac", "#a98bdc")])
        tops = []
        frosts = []
        base = 440 if n > 1 else 455
        if rng.random() < 0.6:
            c.rect(-5, base - 10, 970, 560 - base, fill=lin(90, lighten(bgh, 0.25), lighten(bgh, 0.1)))
            details.append("a pale tabletop")
        for x in xs:
            fname, frost = pick(rng, SCOOPS)
            top = pick(rng, ["cherry", "sprinkles", "plain", "candle"])
            ground_shadow(c, x, base + 2, s * 0.5, 8)
            cupcake(c, rng, x, base, s, liner, frost, top)
            tops.append(top)
            frosts.append(fname)
        tw = {"cherry": "a cherry", "sprinkles": "rainbow sprinkles", "plain": "", "candle": "a lit candle"}
        tl = [tw[t] for t in sorted(set(tops)) if tw[t]]
        core = (f"{'a cupcake' if n == 1 else ['', '', 'two', 'three'][n] + ' cupcakes'} with {join3(sorted(set(frosts)))} "
                f"frosting in {lname} liners" + (f", topped with {join3(tl)}" if tl else ""))
        short = "cupcake" if n == 1 else "cupcakes"
    else:
        tiers = rng.choice([1, 2, 2, 3])
        bname, body = pick(rng, [("pink", "#f4a1b5"), ("chocolate", "#7b4a2e"), ("vanilla", "#f6e2b3"), ("mint", "#a8e6cf"),
                                 ("lavender", "#cdb4ec"), ("lemon", "#ffe07a")])
        fname, frost = pick(rng, [("white", "#fffaf2"), ("pink", "#ffc2d1"), ("chocolate", "#5a3420"), ("cream", "#fff1d6")])
        while fname == bname or (fname == "white" and bname == "vanilla"):
            fname, frost = pick(rng, [("white", "#fffaf2"), ("pink", "#ffc2d1"), ("chocolate", "#5a3420"), ("cream", "#fff1d6")])
        w = rng.uniform(300, 360) if tiers == 1 else rng.uniform(280, 330)
        candles = rng.randint(3, 6) if tiers < 3 else rng.randint(1, 3)
        if dark:
            c.circle(480, 300, 260, fill=A("#ffc46b", 12), soft=60)
        tname, tcol = pick(rng, TABLES)
        c.rect(-5, 430, 970, 120, fill=lin(90, lighten(tcol, 0.05), darken(tcol, 0.12)))
        cake(c, rng, 480, 470, w, tiers, body, frost, candles)
        if rng.random() < 0.5:
            for k in range(rng.randint(2, 3)):
                bx = rng.choice([110, 850]) + rng.uniform(-30, 30)
                by = rng.uniform(90, 230) + k * 30
                bc = pick(rng, ["#ff6b8b", "#ffd23f", "#3bceac", "#5e60ce", "#f78c40"])
                c.line(bx, by + 50, bx + rng.uniform(-10, 10), by + 160, A("#ffffff", 60), 2)
                c.ell(bx, by, 34, 42, fill=rad(lighten(bc, 0.3), bc))
            details.append("party balloons")
        core = (f"a {['', 'single-tier', 'two-tier', 'three-tier'][tiers]} {bname} birthday cake with {fname} frosting "
                f"and {candles} lit candle{'s' if candles > 1 else ''} on {article(tname)} {tname} table")
        short = "birthday cake with candles"
    style = pick(rng, ["cute flat", "flat vector", "playful", "pastel flat", None])
    return say(rng, core, details, style, short), c.dsl()


# ------------------------------------------------------------------ warm light: candles, lamps, lanterns
def flame(c, x, y, s, col="#ffb43b", halo=True):
    """Flame whose base sits at (x, y), height ~ 1.6 s."""
    if halo:
        c.circle(x, y - s * 0.6, s * 2.2, fill=A(col, 18), soft=s * 1.2)
    c.shape_c("tear", x, y - s * 0.55, s, s, fill=rad("#fff6c8", "#ffd45a", col), rot=-45, adj=150,
              glow=(s * 0.8, A(col, 55)))
    c.shape_c("tear", x, y - s * 0.4, s * 0.45, s * 0.45, fill="#fffdf0", rot=-45, adj=130)


@reg("life_glow", weight=1.0)
def gen_glow(rng):
    c = Canvas()
    mode = pick(rng, ["candles", "candles", "lamp", "lanterns"])
    bgname, bgh = pick(rng, BG_DARK)
    details = []
    if mode == "candles":
        c.bg(lin(90, lighten(bgh, 0.08), darken(bgh, 0.2)))
        ty = rng.randint(360, 400)
        tname, tcol = pick(rng, [("dark wood", "#5c3b28"), ("wooden", "#8a5a3b"), ("stone", "#6b6b70"), ("slate", "#3c4250")])
        c.rect(-5, ty, 970, 550 - ty, fill=lin(90, tcol, darken(tcol, 0.35)))
        n = rng.randint(2, 5)
        wax_name, wax = pick(rng, [("ivory", "#f4ead2"), ("cream", "#f1e2c2"), ("white", "#f7f5f0"), ("blush pink", "#f2c4c4"),
                                   ("sage green", "#b8c9a8"), ("honey", "#e8b960"), ("dusty blue", "#a9bfd6")])
        c.circle(480, ty - 60, 330, fill=A("#ffb347", 14), soft=120)
        span = {2: 220, 3: 360, 4: 460, 5: 560}[n]
        xs = [480 - span / 2 + span * i / (n - 1) + rng.uniform(-15, 15) for i in range(n)]
        hs = [rng.uniform(80, 230) for _ in range(n)]
        base = ty + rng.uniform(40, 70)
        tray = rng.random() < 0.4
        if tray:
            c.ell(480, base + 6, span / 2 + 90, 22, fill=lin(90, "#d8b56a", "#9c7a35"))
            details.append("a brass tray")
        for x, h in zip(xs, hs):
            w = rng.uniform(55, 80)
            ground_shadow(c, x + 10, base, w * 0.8, 8, alpha=40)
            c.rect(x - w / 2, base - h, w, h, fill=lin(0, lighten(wax, 0.15), wax, darken(wax, 0.35)))
            c.ell(x, base - h, w / 2, w * 0.1, fill=lighten(wax, 0.3))
            if rng.random() < 0.6:
                c.shape_c("rrect", x - w * 0.22, base - h + 14, 9, rng.uniform(20, 40), fill=lighten(wax, 0.2), adj=50)
            c.line(x, base - h, x, base - h - 10, "#3a2a20", 3)
            flame(c, x, base - h - 6, rng.uniform(18, 24), halo=n <= 3)
        core = f"{['', '', 'two', 'three', 'four', 'five'][n]} lit {wax_name} pillar candles of different heights on {article(tname)} {tname} table"
        details += [f"a {'dark ' if bgname in ('charcoal', 'plum', 'burgundy') else ''}{bgname} background", "a warm glow"]
        short = "glowing candles in the dark"
    elif mode == "lamp":
        c.bg(lin(90, lighten(bgh, 0.05), darken(bgh, 0.15)))
        ty = rng.randint(380, 420)
        tname, tcol = pick(rng, [("wooden", "#9a6a45"), ("dark wood", "#5c3b28"), ("white", "#d9d6d0"), ("grey", "#7d8088")])
        c.rect(-5, ty, 970, 550 - ty, fill=lin(90, tcol, darken(tcol, 0.3)))
        lname, lcol = pick(rng, [("yellow", "#f2c14e"), ("red", "#d9473f"), ("teal", "#2f9c95"), ("white", "#eeeeee"),
                                 ("black", "#2a2a2e"), ("mint", "#9fd8c4"), ("coral", "#ef7d62")])
        sd = rng.choice([-1, 1])
        bx = 480 - sd * rng.uniform(80, 150)
        by = ty + 60
        jx, jy = bx - sd * rng.uniform(20, 50), by - rng.uniform(160, 190)
        hx, hy = jx + sd * rng.uniform(150, 190), jy - rng.uniform(40, 80)
        tx, ty2 = hx + sd * rng.uniform(40, 90), by + 10
        ang = math.degrees(math.atan2(ty2 - hy, tx - hx))
        L = 95
        n1, n2 = frame_pt(hx, hy, ang, -10, -22), frame_pt(hx, hy, ang, -10, 22)
        w1, w2 = frame_pt(hx, hy, ang, L, -66), frame_pt(hx, hy, ang, L, 66)
        mx, my = frame_pt(hx, hy, ang, L - 4, 0)
        # beam from the shade mouth to the desk
        spread = (by + 25 - my) * 0.55
        wl, wr = sorted([w1, w2])
        c.poly([wl, wr, (tx + spread, by + 25), (tx - spread, by + 25)],
               fill=lin(90, A("#ffe7a3", 50), A("#ffe7a3", 5)))
        c.ell(tx, by + 20, spread * 1.05, 26, fill=A("#ffe7a3", 35), soft=14)
        ground_shadow(c, bx, by, 80, 9, alpha=40)
        armc = darken(lcol, 0.15)
        c.shape_c("rrect", bx, by - 10, 150, 24, fill=lin(0, lighten(lcol, 0.15), darken(lcol, 0.2)), adj=50)
        c.line(bx, by - 18, jx, jy, armc, 11)
        c.line(jx, jy, hx, hy, armc, 11)
        c.circle(jx, jy, 12, fill=darken(lcol, 0.3))
        c.circle(bx, by - 20, 11, fill=darken(lcol, 0.3))
        c.circle(mx, my, 24, fill="#fff6d0", glow=(30, A("#ffd36b", 65)))
        c.poly([n1, n2, w2, w1], fill=lin(0, lighten(lcol, 0.2), lcol, darken(lcol, 0.2)))
        c.circle(hx, hy, 15, fill=darken(lcol, 0.3))
        extra = pick(rng, ["book", "mug", "plant", None])
        ox = tx + sd * 230 if 120 < tx + sd * 230 < 840 else bx - sd * 230
        if extra == "book":
            for k, bc in enumerate(rng.sample(["#c8553d", "#2c3f66", "#e2ad3e", "#3f8f8b", "#f4f2ee"], 2)):
                c.shape("rrect", ox - 85 + k * 8, by - 26 * (k + 1), 170 - k * 16, 26, fill=bc, adj=10)
            details.append("a stack of books in the lamplight")
        elif extra == "mug":
            mug(c, rng, ox, by, 80, 90, pick(rng, CUP_COLS)[1])
            steam(c, ox, by - 110, 60, 2, "#ffffff", 40, 4)
            details.append("a steaming mug")
        elif extra == "plant":
            top = draw_pot(c, rng, ox, by, 80, 70, pick(rng, POT_COLS)[1], "plain")
            leafy(c, rng, ox, top + 4, 110, pick(rng, GREENS))
            # pot drawn first so re-draw is not needed; leaves sit on top
            details.append("a small potted plant")
        core = f"{article(lname)} {lname} desk lamp casting a warm cone of light onto {article(tname)} {tname} desk"
        details.append(f"a {'dark ' if bgname in ('charcoal', 'plum', 'burgundy') else ''}{bgname} wall")
        short = "desk lamp glowing at night"
    else:
        c.bg(lin(90, darken(bgh, 0.2), lighten(bgh, 0.08)))
        for _ in range(rng.randint(8, 14)):
            c.circle(rng.uniform(10, 950), rng.uniform(10, 300), rng.uniform(1.5, 3), fill=A("#ffffff", rng.randint(50, 90)))
        lname, lcol = pick(rng, [("red", "#e2533f"), ("orange", "#f39233"), ("golden", "#f2c14e"), ("pink", "#ef7fa0")])
        mixed = rng.random() < 0.4
        n = rng.randint(3, 5)
        y0 = rng.uniform(40, 80)
        c.path(f"M-10 {y0:.0f} Q480 {y0 + rng.uniform(90, 140):.0f} 970 {y0:.0f}", fill="none", stroke=A("#1a1a1a", 70), sw=3)
        names = set()
        for i in range(n):
            t = (i + 0.5) / n
            x = -10 + 980 * t
            wy = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (y0 + 115) + t * t * y0
            drop = rng.uniform(60, 190)
            r = rng.uniform(55, 80)
            nm, col = pick(rng, [("red", "#e2533f"), ("orange", "#f39233"), ("golden", "#f2c14e"), ("pink", "#ef7fa0")]) if mixed else (lname, lcol)
            names.add(nm)
            cy = wy + drop + r
            c.line(x, wy, x, cy - r, A("#1a1a1a", 80), 2)
            c.circle(x, cy, r * 1.6, fill=A(col, 16), soft=r * 0.8)
            c.shape_c("rrect", x, cy - r * 0.85, r * 0.7, r * 0.2, fill="#2a2420", adj=30)
            c.ell(x, cy, r * 0.95, r * 0.8, fill=rad("#fff1b8", lighten(col, 0.1), col), glow=(r * 0.4, A(col, 45)))
            for f in (0.35, 0.7):
                c.ell(x, cy, r * 0.95 * f, r * 0.8, fill="none", stroke=A(darken(col, 0.25), 45), sw=2)
            c.shape_c("rrect", x, cy + r * 0.83, r * 0.6, r * 0.18, fill="#2a2420", adj=30)
        core = f"{['', '', '', 'three', 'four', 'five'][n]} glowing {join3(sorted(names))} paper lanterns hanging from a string"
        details += [f"a {bgname} night sky", "tiny stars"]
        short = "paper lanterns at night"
    style = pick(rng, ["cozy flat", "flat vector", "moody", "warm minimal", None])
    return say(rng, core, details, style, short), c.dsl()


# ------------------------------------------------------------------ hot air balloons
BALLOON_SETS = [
    ("red and yellow", ["#e2483d", "#f6c343"]), ("blue and white", ["#3b6fd1", "#f4f4f2"]),
    ("rainbow", ["#e2483d", "#f39233", "#f6c343", "#5bb55b", "#3b8ed1", "#7d55c7"]),
    ("teal and coral", ["#2a9d8f", "#ef7d62"]), ("pink and purple", ["#ef7fa0", "#8d5ad1"]),
    ("orange and cream", ["#f08a24", "#f6ecd8"]), ("navy and gold", ["#24385e", "#f0b93b"]),
    ("green and yellow", ["#4f9a4b", "#f6d65a"]), ("red and white", ["#d9473f", "#f7f3ee"]),
]


def hot_air_balloon(c, rng, x, y, r, cols, detail=True):
    """Balloon envelope centred at (x, y) with radius r; basket below."""
    by = y + r * 1.55
    if detail:
        for sd in (-1, 1):
            c.line(x + sd * r * 0.42, y + r * 1.0, x + sd * r * 0.2, by, "#5a4632", max(1.5, r * 0.02))
        c.shape_c("rrect", x, by + r * 0.13, r * 0.42, r * 0.28, fill=lin(0, "#b98a57", "#7d5634"), adj=20)
    else:
        c.line(x, y + r * 0.9, x, by, "#5a4632", 1.5)
        c.shape_c("rect", x, by + r * 0.08, r * 0.3, r * 0.2, fill="#8a6440")
    # envelope: teardrop pointing down, with vertical gores as nested ellipses
    c.shape_c("tear", x, y + r * 0.15, r * 2.05, r * 2.05, fill=cols[0], rot=135, adj=55)
    k = 3 if detail else 2
    for i in range(1, k + 1):
        f = 1 - i / (k + 0.6)
        c.ell(x, y, r * f, r * 0.98, fill=cols[i % len(cols)] if len(cols) > 2 else (cols[i % 2]))
    c.ell(x, y, r, r, fill=rad(A("#ffffff", 0), A("#ffffff", 0), A("#000000", 22)) if detail else "none")
    if detail:
        c.ell(x - r * 0.45, y - r * 0.45, r * 0.16, r * 0.26, fill=A("#ffffff", 40), rot=35)


@reg("life_balloons", weight=1.0)
def gen_balloons(rng):
    c = Canvas()
    sky = pick(rng, [("pale blue", "#bfe3f5", "#eaf6fb"), ("sunrise", "#f7b79a", "#fde8c9"),
                     ("sunset", "#e8798a", "#f8c58c"), ("lavender", "#b9b2e6", "#f2d7e8"),
                     ("mint", "#a8dcd1", "#eaf7ef"), ("deep blue", "#3f6fb5", "#9cc7ea")])
    c.bg(lin(90, sky[1], sky[2]))
    details = [f"a {sky[0]} sky"]
    if sky[0] in ("sunrise", "sunset"):
        c.circle(rng.uniform(150, 810), rng.uniform(330, 400), rng.uniform(60, 90), fill="#fff1c9",
                 glow=(30, A("#ffe3a3", 50)))
        details.append("a soft low sun")
    for _ in range(rng.randint(1, 3)):
        cw = rng.uniform(140, 240)
        c.shape_c("cloud", rng.uniform(80, 880), rng.uniform(60, 330), cw, cw * 0.45, fill=A("#ffffff", rng.randint(70, 90)))
    details.append("fluffy clouds")
    if rng.random() < 0.65:
        g1 = pick(rng, ["#9cc58b", "#86b77a", "#b2c98a", "#8aa6c4", "#c9a5c9"])
        c.path(f"M-10 {rng.randint(430, 470)} Q{rng.randint(200, 400)} {rng.randint(360, 410)} {rng.randint(560, 700)} {rng.randint(450, 480)} "
               f"T970 {rng.randint(420, 460)} L970 545 L-10 545 Z".replace("T", "L"),
               fill=lin(90, g1, darken(g1, 0.15)))
        g2 = darken(g1, 0.12)
        c.path(f"M-10 {rng.randint(490, 510)} Q480 {rng.randint(430, 460)} 970 {rng.randint(490, 515)} L970 545 L-10 545 Z",
               fill=g2)
        details.append("rolling hills below")
    n = rng.choices([1, 2, 3, 4], [2, 3, 4, 2])[0]
    sets = [pick(rng, BALLOON_SETS) for _ in range(n)] if rng.random() < 0.7 else [pick(rng, BALLOON_SETS)] * n
    placed = []
    for i in range(n):
        for _ in range(60):
            r = (rng.uniform(85, 110) if i == 0 else rng.uniform(35, 70)) * (1.2 if n == 1 else 1)
            x = rng.uniform(r + 30, 930 - r)
            y = rng.uniform(r + 25, 400 - r * 1.6)
            if all(math.hypot(x - a, y - b) > (r + rr) * 1.15 for a, b, rr in placed):
                placed.append((x, y, r))
                break
    order = sorted(range(len(placed)), key=lambda i: placed[i][2])
    for i in order:
        x, y, r = placed[i]
        hot_air_balloon(c, rng, x, y, r, sets[i][1], detail=r > 50)
    names = [sets[i][0] for i in range(len(placed))]
    uniq = sorted(set(names))
    m = len(placed)
    if m == 1:
        core = f"{article(names[0])} {names[0]} striped hot air balloon floating"
    else:
        if len(uniq) == 1:
            core = f"{['', '', 'two', 'three', 'four'][m]} {uniq[0]} striped hot air balloons drifting at different distances"
        else:
            core = (f"{['', '', 'two', 'three', 'four'][m]} striped hot air balloons, "
                    f"{join3(['one ' + nm for nm in names])}, drifting at different distances")
    style = pick(rng, ["flat vector", "dreamy flat", "minimal", "storybook", None])
    return say(rng, core, details, style, "hot air balloons in the sky" if m > 1 else "hot air balloon"), c.dsl()
