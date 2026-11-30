"""Shared toolkit for the procedural art generators.

Every generator is a function ``gen(rng) -> (prompt, dsl_text)`` registered with
``@register(name, weight)``. ``rng`` is a ``random.Random``. Build the art with a
``Canvas`` (painter's order: first call = furthest back) and write the prompt
with the caption helpers so phrasing varies between samples.
"""
from __future__ import annotations

import colorsys
import math
from contextlib import contextmanager
import random

REGISTRY = {}


def register(name, weight=1.0):
    def deco(fn):
        REGISTRY[name] = (fn, weight)
        return fn
    return deco


# ------------------------------------------------------------------ colours
def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def to_rgb(c):
    c = c.lstrip("#")[:6]
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(rgb):
    return "#" + "".join(f"{int(round(clamp(v) * 255)):02x}" for v in rgb)


def mix(a, b, t):
    ra, rb = to_rgb(a), to_rgb(b)
    return to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def lighten(c, t):
    return mix(c, "#ffffff", t)


def darken(c, t):
    return mix(c, "#000000", t)


def hsl(h, s, l):
    """h in degrees, s/l in 0-1."""
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, clamp(l), clamp(s))
    return to_hex((r, g, b))


def shift_hue(c, deg, ds=0.0, dl=0.0):
    r, g, b = to_rgb(c)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return hsl(h * 360 + deg, s + ds, l + dl)


def A(c, opacity):
    """Colour with opacity (0-100)."""
    opacity = int(round(clamp(opacity, 0, 100)))
    return c if opacity >= 100 else f"{c}@{opacity}"


def lin(angle, *stops):
    """Linear gradient. angle: 0 = left->right, 90 = top->bottom.
    stops: colours, or (colour, pos) tuples with pos 0-100."""
    return f"lin({int(round(angle))}," + ",".join(_stop(s) for s in stops) + ")"


def rad(*stops):
    """Radial gradient, first stop = centre."""
    return "rad(" + ",".join(_stop(s) for s in stops) + ")"


def _stop(s):
    if isinstance(s, tuple):
        return f"{s[0]}:{int(round(s[1]))}"
    return s


# Curated palettes: name -> (colours dark->light-ish, words usable in prompts)
PALETTES = {
    "sunset": (["#2d1b4e", "#6b2d5c", "#c94b4b", "#f0803c", "#ffc56e"], ["sunset", "warm"]),
    "dusk": (["#0f1c3f", "#3b2f63", "#8e4a7f", "#e07a8f", "#f9c6a8"], ["dusky", "purple and pink"]),
    "ocean": (["#03256c", "#2541b2", "#1768ac", "#06bee1", "#b8f3ff"], ["ocean blue", "cool"]),
    "forest": (["#1b2f23", "#2d4a34", "#4f7942", "#90b77d", "#e3efd3"], ["forest green", "earthy"]),
    "desert": (["#5c3a21", "#a0522d", "#d2884b", "#efb366", "#f8e3b5"], ["desert", "sandy"]),
    "pastel": (["#a0c4ff", "#bdb2ff", "#ffc6ff", "#ffadad", "#fdffb6"], ["pastel", "soft"]),
    "neon": (["#0d0221", "#261447", "#ff3864", "#2de2e6", "#f6019d"], ["neon", "synthwave"]),
    "candy": (["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93"], ["bright", "playful"]),
    "autumn": (["#3d1e0f", "#7f2e0f", "#c4501b", "#e89b2d", "#f6d186"], ["autumn", "golden"]),
    "winter": (["#1b2a41", "#324a5f", "#7d9cb8", "#ccd8e4", "#f4f8fb"], ["wintry", "icy"]),
    "mono_blue": (["#0a1128", "#001f54", "#034078", "#1282a2", "#fefcfb"], ["monochrome blue", "navy"]),
    "retro": (["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"], ["retro", "70s"]),
    "vapor": (["#2b1055", "#7597de", "#d16ba5", "#86a8e7", "#5ffbf1"], ["vaporwave", "dreamy"]),
    "noir": (["#0b0b0b", "#1f1f1f", "#3a3a3a", "#9a9a9a", "#f2f2f2"], ["black and white", "monochrome"]),
    "earth": (["#283618", "#606c38", "#fefae0", "#dda15e", "#bc6c25"], ["earthy", "olive and ochre"]),
    "berry": (["#2b0f3a", "#5a189a", "#9d4edd", "#e0aaff", "#ff8fab"], ["purple", "berry"]),
    "mint": (["#0b3d3a", "#14746f", "#36b9a0", "#99e2b4", "#e7fff4"], ["mint", "teal"]),
    "fire": (["#370617", "#9d0208", "#dc2f02", "#f48c06", "#ffba08"], ["fiery", "red and orange"]),
    "bauhaus": (["#1d1d1b", "#e63946", "#f1c40f", "#1d4e89", "#f4efe6"], ["primary colours", "bold"]),
    "terracotta": (["#3f2e3e", "#a4503f", "#d98a5f", "#e9c9a6", "#f6efe6"], ["terracotta", "muted"]),
}


def palette(rng, name=None):
    name = name or rng.choice(list(PALETTES))
    cols, words = PALETTES[name]
    return name, list(cols), rng.choice(words)


def harmonious(rng, n=5, base=None):
    """Random analogous/complementary palette, dark -> light."""
    h = rng.uniform(0, 360) if base is None else base
    mode = rng.choice(["analog", "comp", "triad"])
    hues = {"analog": [h + d for d in (-30, -15, 0, 15, 30)],
            "comp": [h, h + 10, h + 180, h + 190, h + 5],
            "triad": [h, h + 120, h + 240, h + 20, h + 140]}[mode]
    out = []
    for i in range(n):
        out.append(hsl(hues[i % 5], rng.uniform(0.45, 0.85), 0.18 + 0.64 * i / max(1, n - 1)))
    return out


COLOR_NAMES = [
    ("red", 0), ("orange", 28), ("golden", 45), ("yellow", 55), ("lime", 85), ("green", 120),
    ("teal", 170), ("cyan", 188), ("sky blue", 205), ("blue", 225), ("indigo", 250),
    ("purple", 275), ("magenta", 305), ("pink", 330), ("red", 360),
]


def color_name(c):
    """Rough English name for a hex colour (for captions)."""
    r, g, b = to_rgb(c)
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l > 0.9:
        return "white"
    if l < 0.12:
        return "black"
    if s < 0.15:
        return "grey" if 0.25 < l < 0.75 else ("dark grey" if l <= 0.25 else "light grey")
    hd = h * 360
    name = min(COLOR_NAMES, key=lambda x: abs(x[1] - hd))[0]
    if 15 < hd < 45 and l < 0.35:
        return "brown"
    if l > 0.75 and name not in ("yellow",):
        return "pale " + name
    if l < 0.3:
        return "dark " + name
    return name


# ------------------------------------------------------------------ canvas
_PREC = [1.0]  # rounding step for emitted numbers (0.5 inside local-frame groups)


def _n(v):
    st = _PREC[0]
    if st == 1.0:
        return str(int(round(v)))
    r = round(v / st) * st
    return str(int(r)) if r == int(r) else f"{r:g}"


class Canvas:
    """Accumulates DSL lines. Coordinates are rounded to integers."""
    W, H = 960, 540

    def __init__(self):
        self.lines = []
        self.group = None      # owner (a Rig) of the currently open group ... end block
        self._in_rig = False

    # attrs ---------------------------------------------------------------
    @staticmethod
    def _attrs(fill=None, stroke=None, sw=None, rot=None, flip=None, adj=None,
               glow=None, soft=None, shadow=None):
        out = []
        if fill is not None:
            out.append(f"fill={fill}")
        if stroke is not None:
            out.append(f"stroke={stroke},{sw if sw is not None else 2:g}")
        if rot:
            r = round(rot) % 360
            if r:
                out.append(f"rot={r}")
        if flip:
            out.append(f"flip={flip}")
        if adj is not None:
            adj = adj if isinstance(adj, (list, tuple)) else [adj]
            out.append("adj=" + ",".join(_n(a) for a in adj))
        if glow is not None:
            out.append(f"glow={_n(glow[0])},{glow[1]}")
        if soft is not None:
            out.append(f"soft={_n(soft)}")
        if shadow is not None:
            out.append(f"shadow={_n(shadow[0])},{_n(shadow[1])},{shadow[2]}")
        return (" " + " ".join(out)) if out else ""

    def add(self, s):
        if self.group is not None and not self._in_rig:
            self.close_group()
        self.lines.append(s)
        return self

    def open_group(self, owner, header):
        """Start (or continue) a local-frame group owned by `owner`."""
        if self.group is not owner:
            if self.group is not None:
                self.close_group()
            self.lines.append(header)
            self.group = owner

    @contextmanager
    def frame(self, x, y, s, m=False):
        """Draw the body in a local frame (origin at x, y; unit = 1/s points) as one group."""
        owner = object()
        sc = f"{s:.2f}".rstrip("0").rstrip(".")
        self.open_group(owner, f"group {_n(x)} {_n(y)} {sc}" + (" flip=h" if m else ""))
        old, self._in_rig = _PREC[0], True
        _PREC[0] = 0.5
        try:
            yield
        finally:
            self._in_rig, _PREC[0] = False, old
            self.close_group()

    def close_group(self):
        if self.group is not None:
            self.lines.append("end")
            self.group = None

    # shapes --------------------------------------------------------------
    def bg(self, fill):
        return self.add(f"bg {fill}")

    def rect(self, x, y, w, h, **kw):
        return self.add(f"rect {_n(x)} {_n(y)} {_n(w)} {_n(h)}" + self._attrs(**kw))

    def ell(self, cx, cy, rx, ry=None, **kw):
        ry = rx if ry is None else ry
        return self.add(f"ell {_n(cx)} {_n(cy)} {_n(rx)} {_n(ry)}" + self._attrs(**kw))

    def circle(self, cx, cy, r, **kw):
        return self.ell(cx, cy, r, r, **kw)

    def poly(self, pts, **kw):
        return self.add("poly " + " ".join(f"{_n(x)},{_n(y)}" for x, y in pts) + self._attrs(**kw))

    def path(self, d, **kw):
        return self.add(f"path {d}" + self._attrs(**kw))

    def line(self, x1, y1, x2, y2, color="#ffffff", width=2, **kw):
        return self.add(f"line {_n(x1)} {_n(y1)} {_n(x2)} {_n(y2)}" + self._attrs(stroke=color, sw=width, **kw))

    def shape(self, preset, x, y, w, h, **kw):
        """PowerPoint preset in box (x, y, w, h). See dsl.PRESETS for names."""
        return self.add(f"{preset} {_n(x)} {_n(y)} {_n(w)} {_n(h)}" + self._attrs(**kw))

    def shape_c(self, preset, cx, cy, w, h, **kw):
        """Preset centred on (cx, cy)."""
        return self.shape(preset, cx - w / 2, cy - h / 2, w, h, **kw)

    def text(self, x, y, w, h, s, size=32, color="#ffffff", font=None, bold=False, align="c"):
        t = f'text {_n(x)} {_n(y)} {_n(w)} {_n(h)} "{s}" size={_n(size)} color={color}'
        if font:
            t += f" font={font.replace(' ', '_')}"
        if bold:
            t += " bold"
        if align != "c":
            t += f" align={align}"
        return self.add(t)

    def dsl(self):
        return "\n".join(self.lines + (["end"] if self.group is not None else []))

    def __len__(self):
        return len(self.lines)


# ------------------------------------------------------------------ geometry
def P(x, y):
    return f"{_n(x)} {_n(y)}"


def smooth_path(pts, closed=False, tension=1.0):
    """Catmull-Rom spline through pts -> DSL path string (cubic beziers)."""
    n = len(pts)
    if n < 2:
        raise ValueError("need >= 2 points")
    d = f"M{P(*pts[0])}"
    rng_ = range(n if closed else n - 1)
    for i in rng_:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6 * tension, p1[1] + (p2[1] - p0[1]) / 6 * tension)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6 * tension, p2[1] - (p3[1] - p1[1]) / 6 * tension)
        d += f" C{P(*c1)} {P(*c2)} {P(*p2)}"
    if closed:
        d += " Z"
    return d


def ridge_points(rng, base_y, amp, n=7, x0=-10, x1=970, jag=0.5):
    """Mountain/hill silhouette top edge, left -> right."""
    pts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n + (rng.uniform(-0.3, 0.3) * (x1 - x0) / n if 0 < i < n else 0)
        y = base_y - amp * (rng.uniform(1 - jag, 1.0) if i % 2 else rng.uniform(0, 0.5))
        pts.append((x, y))
    return pts


def hill_path(rng, base_y, amp, n=4, bottom=545, x0=-10, x1=970):
    """Smooth rolling hill filled to the bottom of the canvas."""
    pts = [(x0 + (x1 - x0) * i / n, base_y - amp * rng.uniform(0.2, 1.0)) for i in range(n + 1)]
    d = smooth_path(pts)
    return d + f" L{P(x1, bottom)} L{P(x0, bottom)} Z"


def wave_path(y, amp, wavelength, phase=0.0, x0=-10, x1=970, bottom=545):
    """Sine-ish wave band filled to the bottom."""
    pts = []
    x = x0
    while x <= x1 + wavelength / 2:
        pts.append((x, y + amp * math.sin(phase + 2 * math.pi * (x - x0) / wavelength)))
        x += wavelength / 4
    return smooth_path(pts) + f" L{P(pts[-1][0], bottom)} L{P(x0, bottom)} Z"


def star_points(cx, cy, r_out, r_in, n=5, rot=-90):
    pts = []
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + 180 * i / n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def reg_poly(cx, cy, r, n, rot=-90):
    return [(cx + r * math.cos(math.radians(rot + 360 * i / n)),
             cy + r * math.sin(math.radians(rot + 360 * i / n))) for i in range(n)]


# ------------------------------------------------------------------ captions
OPENERS = [
    "", "", "", "", "Make ", "Draw ", "Create ", "Design ", "PowerPoint art of ", "Generate ",
    "Make me ", "I want ", "Slide art: ", "Paint ", "Illustrate ",
]


def article(word):
    return "an" if word[:1].lower() in "aeiou" else "a"


def join_list(items):
    items = [i for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def make_prompt(rng, subject, details=(), style=None, short=None):
    """Compose a varied prompt.

    subject: noun phrase without article, e.g. "mountain lake at sunset"
    details: list of 'with ...' phrases, e.g. ["pine trees", "a full moon"]
    style:   optional style phrase, e.g. "flat vector", "low-poly", "neon"
    short:   optional very short alternative, e.g. "synthwave sunset"
    """
    r = rng.random()
    if short and r < 0.15:
        p = short
        return (rng.choice(["", "", "make ", "draw "]) + p).strip()
    det = list(details)
    rng.shuffle(det)
    k = len(det) if r > 0.55 else rng.randint(0, len(det))
    det = det[:k]
    subj = subject
    if style and rng.random() < 0.75:
        subj = f"{style} {subject}" if rng.random() < 0.6 else f"{subject}, {style} style"
    opener = rng.choice(OPENERS)
    s = f"{article(subj)} {subj}" if opener or rng.random() < 0.7 else subj
    if det:
        s += rng.choice([" with ", " featuring ", ", with ", " that has "]) + join_list(det)
    p = opener + s
    p = p[0].upper() + p[1:] if rng.random() < 0.8 else p.lower()
    if rng.random() < 0.3:
        p += "."
    return p
