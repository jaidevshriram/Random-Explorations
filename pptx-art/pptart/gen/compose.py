"""Compositional scenes: teach the model to COMBINE concepts that the single-family
generators never put together.

A scene = backdrop (time of day x sky extras x terrain x optional colour scheme)
+ 1-3 subjects (animals from animals.py, objects from landscape / seasonal /
space / still-life modules) placed on the ground, on a perch, on the water or in
the sky. Subjects are chosen first, then a terrain / time of day that makes sense
for them, then companions that fit the same backdrop and the remaining token
budget. The prompt names every subject and the backdrop features that were drawn.

Generators: compose_scene, compose_night_sky, compose_weather, compose_palette.
"""
from __future__ import annotations

import math
import re

from . import animals as AN
from . import landscape as LS
from .animals import Rig
from .city_sea_seasonal import pumpkin as cs_pumpkin
from .common import (A, Canvas, P, article, clamp, darken, hsl, join_list,
                     lighten, lin, mix, register, smooth_path, to_rgb)
from .space_retro import Rig as SRig, draw_rocket
from .still_life import hot_air_balloon

import colorsys

W, H = 960, 540
MAX_CHARS = 1950      # hard cap (~1550 Qwen tokens at worst ~0.8 tok/char)
TARGET_CHARS = 1800   # subjects are added only while the scene stays near this

# ------------------------------------------------------------------ colour helpers
TOD_TINT = {"day": None, "dawn": ("#b8a0d0", 0.25), "sunset": ("#8a3a5a", 0.32),
            "dusk": ("#241f4a", 0.55), "night": ("#0e1940", 0.64), "storm": ("#3a414f", 0.45)}
SNOW_COLS = {"day": ("#f7faff", "#d4e1f2"), "dawn": ("#fbeef2", "#d9d0e8"), "sunset": ("#ffe4dc", "#e5bfc8"),
             "dusk": ("#c4c0e6", "#938dc2"), "night": ("#b9c6ea", "#8597cc"), "storm": ("#d5dbe3", "#a6b0c0")}
NIGHTISH = ("night", "dusk")


def tint(col, tod):
    t = TOD_TINT[tod]
    return mix(col, t[0], t[1]) if t else col


def _ramp(stops, t):
    t = clamp(t)
    if t < 0.5:
        return mix(stops[0], stops[1], t * 2)
    return mix(stops[1], stops[2], (t - 0.5) * 2)


def _light(c):
    r, g, b = to_rgb(c)
    return colorsys.rgb_to_hls(r, g, b)[1]


# name -> (ramp dark/mid/light or None for pastel, prompt phrases)
SCHEMES = {
    "pink and teal": (["#0b3a40", "#2a9d8f", "#ffc2d1"],
                      ["in pink and teal", "in a pink and teal palette", "with a pink and teal colour scheme"]),
    "purple and gold": (["#22113b", "#7b3fa0", "#ffd36b"],
                        ["in purple and gold", "in a purple and gold palette", "with purple and gold colours"]),
    "navy and orange": (["#0d1b3a", "#3a4f8a", "#ffa94d"],
                        ["in navy and orange", "with a navy and orange colour scheme"]),
    "monochrome blue": (["#061230", "#2f62b5", "#e3eeff"],
                        ["in monochrome blue", "in shades of blue", "with a monochrome blue backdrop"]),
    "shades of green": (["#0b2615", "#3f8f55", "#e6f7da"],
                        ["in shades of green", "in monochrome green", "with an all-green colour scheme"]),
    "monochrome purple": (["#1a0d33", "#7a4fc0", "#f0e6ff"],
                          ["in shades of purple", "in monochrome purple", "with a violet colour scheme"]),
    "sepia": (["#2b1a0e", "#9a6b3f", "#f6e7cf"],
              ["in warm sepia tones", "in vintage sepia", "with a sepia-toned background"]),
    "mint and coral": (["#0f3b3a", "#3fb39b", "#ffc1ae"],
                       ["in mint and coral", "with a mint and coral palette"]),
    "pastel": (None, ["in pastel colours", "in soft pastel tones", "with a pastel colour palette", "pastel"]),
}


def scheme_fn(name):
    stops = SCHEMES[name][0]
    if stops is None:
        def f(c):
            r, g, b = to_rgb(c)
            h, l, s = colorsys.rgb_to_hls(r, g, b)
            return hsl(h * 360, min(s, 0.75) * 0.8, 0.62 + 0.36 * l)
        return f
    return lambda c: _ramp(stops, (_light(c) - 0.04) / 0.9)


HEX_RE = re.compile(r"#([0-9a-fA-F]{6})")


def recolor(lines, a, b, fn):
    for i in range(a, b):
        lines[i] = HEX_RE.sub(lambda m: fn(m.group(0)), lines[i])


# ------------------------------------------------------------------ small drawers (lean)
def dots(c, pts, col, w):
    """Many round dots in one freeform (round caps)."""
    if pts:
        c.path(" ".join(f"M{P(x, y)} L{P(x + 1, y)}" for x, y in pts), fill="none", stroke=col, sw=w)


def star_sky(c, rng, n, ymax, avoid=(), sparkle=True):
    pts = []
    for _ in range(n):
        for _t in range(8):
            x, y = rng.uniform(15, 945), rng.uniform(12, ymax)
            if all(math.hypot(x - ax, y - ay) > ar for ax, ay, ar in avoid):
                break
        pts.append((x, y))
    dots(c, pts, A("#ffffff", 85), 3)
    for _ in range(rng.randint(1, 2) if sparkle else 0):
        x, y = rng.uniform(40, 920), rng.uniform(20, ymax * 0.8)
        s = rng.uniform(11, 17)
        c.shape_c("star4", x, y, s, s, fill="#fffbe8", adj=14, glow=(5, A("#ffffff", 50)))


def aurora(c, rng, y0):
    """Two curtain ribbons: bright lower edge fading upward."""
    pal = rng.choice([("#3ef2a0", "#33c3ff", "green"), ("#7cff8a", "#c86bff", "green and violet"),
                      ("#2de2e6", "#a26bff", "teal and violet"), ("#5effc1", "#ff7ad9", "green and pink")])
    for i in range(2):
        col = pal[i]
        yb = y0 + i * rng.uniform(25, 55)
        th = rng.uniform(70, 110)
        xs = [-20, 300, 640, 980] if i == 0 else [-20, 250, 560, 980]
        bot = [(x, yb + rng.uniform(-45, 45)) for x in xs]
        mids = [((bot[k][0] + bot[k + 1][0]) / 2, (bot[k][1] + bot[k + 1][1]) / 2 + rng.choice([-1, 1]) * 40)
                for k in range(3)]
        d = f"M{P(*bot[0])}"
        for k in range(3):
            d += f" Q{P(*mids[k])} {P(*bot[k + 1])}"
        d += f" L{P(bot[3][0], bot[3][1] - th)}"
        for k in (2, 1, 0):
            d += f" Q{P(mids[k][0], mids[k][1] - th * 1.2)} {P(bot[k][0], bot[k][1] - th)}"
        c.path(d + " Z", fill=lin(90, A(col, 0), A(col, 55), A(lighten(col, 0.3), 80)), soft=10)
    return pal[2]


def shooting_star(c, rng, x, y):
    ang = rng.uniform(15, 35) * rng.choice([1, -1])
    Ln = rng.uniform(110, 170)
    k = 1 if ang > 0 else -1
    a = math.radians(abs(ang))
    tx, ty = x - k * Ln * math.cos(a), y - Ln * math.sin(a)
    nx, ny = -math.sin(a) * 2.5, math.cos(a) * 2.5
    c.poly([(tx, ty), (x + nx * k, y - ny), (x - nx * k, y + ny)],
           fill=lin(abs(ang) if k > 0 else 180 - abs(ang), A("#ffffff", 0), A("#ffffff", 90)))
    c.shape_c("star4", x, y, 16, 16, fill="#ffffff", adj=18, glow=(6, A("#cfe3ff", 70)))


RAINBOW = ["#ff595e", "#ff924c", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93"]


def rainbow(c, rng, cx, base, R):
    band = R * 0.065
    for i, col in enumerate(RAINBOW):
        r = R - i * band
        c.shape("blkarc", cx - r, base - r, 2 * r, 2 * r, adj=[180, 0, (band + 1) / (2 * r) * 100],
                fill=A(col, 85))


def snow_flakes(c, rng, n, ymax=530):
    big = [(rng.uniform(8, 952), rng.uniform(8, ymax)) for _ in range(n // 2)]
    small = [(rng.uniform(8, 952), rng.uniform(8, ymax)) for _ in range(n - n // 2)]
    dots(c, big, A("#ffffff", 90), 8)
    dots(c, small, A("#ffffff", 75), 5)


def rain(c, rng, n):
    segs = []
    for _ in range(n):
        x, y = rng.uniform(0, 980), rng.uniform(0, 520)
        segs.append(f"M{P(x, y)} L{P(x - 7, y + 22)}")
    c.path(" ".join(segs), fill="none", stroke=A("#d6e6ff", 55), sw=2)


def bolt(c, rng, x, y, h):
    c.shape("bolt", x, y, h * 0.45, h, fill="#fff3a0", glow=(14, A("#fff3a0", 60)), rot=rng.randint(-10, 10))


def snowy_pine(c, x, gy, h, col, snow, trunk=True):
    w = h * 0.5
    if trunk:
        c.rect(x - h * 0.035, gy - h * 0.14, h * 0.07, h * 0.16, fill=darken(col, 0.35))
    c.shape("tri", x - w / 2, gy - h * 0.62, w, h * 0.5, fill=col)
    c.shape("tri", x - w * 0.36, gy - h, w * 0.72, h * 0.52, fill=lighten(col, 0.06))
    if snow:
        c.shape("tri", x - w * 0.19, gy - h, w * 0.38, h * 0.27, fill=snow)


def blob_tree(c, x, gy, h, col):
    c.rect(x - h * 0.04, gy - h * 0.45, h * 0.08, h * 0.47, fill=darken(col, 0.45))
    c.ell(x, gy - h * 0.66, h * 0.27, h * 0.34, fill=col)


def stump(c, x, gy, w, h, bark):
    c.rect(x - w / 2, gy - h, w, h, fill=lin(0, lighten(bark, 0.1), darken(bark, 0.2)))
    c.ell(x, gy - h, w / 2, w * 0.17, fill=lin(0, "#e8c79a", "#c9a06e"))


def log_perch(c, x, gy, w, h, bark):
    c.shape("rrect", x - w / 2, gy - h, w, h, fill=lin(90, lighten(bark, 0.12), darken(bark, 0.2)), adj=50)
    c.ell(x + w / 2 - h * 0.3, gy - h / 2, h * 0.3, h / 2, fill="#d9b78a")


# ------------------------------------------------------------------ the scene
class Scene:
    def __init__(self, rng):
        self.c = Canvas()
        self.rng = rng
        self.features = []      # backdrop features drawn (phrases)
        self.sky_feats = []     # sky phrases (moon, aurora, ...)
        self.weather = []       # weather phrases
        self.water = None       # (top, bottom) band for boats / whales
        self.stage_top = 440
        self.ground_kind = "grass"
        self.body = None        # (x, y, r) of sun / moon
        self.snowy = False
        self.autumn = False
        self.stage_idx = None
        self.lean = False
        self.fn = None

    @property
    def night(self):
        return self.tod in NIGHTISH

    def t(self, col):
        return tint(col, self.tod)

    def ground_cols(self):
        if self.ground_kind == "snow":
            return SNOW_COLS[self.tod]
        base = {"grass": "#78b85a", "sand": "#e8c690", "desert": "#e2a65c", "forest": "#5f9a4e",
                "park": "#6fae55", "rock": "#7c8a7a"}[self.ground_kind]
        if self.ground_kind == "grass" and self.autumn:
            base = "#c49a45"
        if self.tod in NIGHTISH:  # moonlit ground: keep it a little lighter than the sky
            g = mix(base, "#2a3a78", 0.6 if self.tod == "night" else 0.5)
            return lighten(g, 0.06), darken(g, 0.2)
        g = self.t(base)
        return lighten(g, 0.06), darken(g, 0.14)

    STAGE_RX, STAGE_RY = 1150, 420

    def stage(self, top):
        """Foreground ground the subjects stand on: one huge, gently domed ellipse."""
        self.stage_top = top
        self.stage_cx = self.rng.uniform(330, 630)
        self.stage_idx = len(self.c.lines)
        a, b = self.ground_cols()
        self.c.ell(self.stage_cx, top + self.STAGE_RY, self.STAGE_RX, self.STAGE_RY, fill=lin(90, a, (b, 40)))

    def ground_y(self, x):
        """Top edge of the stage at x."""
        dx = (x - self.stage_cx) / self.STAGE_RX
        return self.stage_top + self.STAGE_RY * (1 - math.sqrt(max(0.0, 1 - dx * dx)))

    def hills(self, near, n, base, t0=0.45):
        """Rolling hill layers drawn as two big overlapping ellipses each, far -> near."""
        rng = self.rng
        for i in range(n):
            t = (i + 1) / n
            col = mix(self.horizon, near, t0 + (1 - t0) * t)
            y = base + i * rng.uniform(40, 60)
            for cx in (rng.uniform(-60, 380), rng.uniform(580, 1020)):
                ry = rng.uniform(110, 170)
                self.c.ell(cx, y + rng.uniform(-35, 15) + ry, rng.uniform(380, 560), ry, fill=col)


# ------------------------------------------------------------------ sky
SUN_WORDS = {"day": ["a bright sun", "a shining sun"], "dawn": ["the rising sun", "a soft morning sun"],
             "sunset": ["the setting sun", "a big glowing sun"]}


def draw_sky(sc, ex):
    c, rng, tod = sc.c, sc.rng, sc.tod
    stops, sc.horizon = LS.sky(c, rng, tod, rng.uniform(-10, 10))
    side = rng.choice([-1, 1])
    sc.body_side = side
    bx = 480 + side * rng.uniform(250, 370)
    if "stars" in ex:
        star_sky(c, rng, (rng.randint(4, 6) if sc.lean else rng.randint(5, 8)) if tod == "night" else 4,
                 300 if tod == "night" else 200, sparkle=not sc.lean)
        sc.sky_feats.append(rng.choice(["a starry sky", "twinkling stars", "stars"]))
    if "aurora" in ex:
        nm = aurora(c, rng, rng.uniform(150, 200))
        sc.sky_feats.append(rng.choice(["the northern lights", f"{nm} northern lights", "an aurora",
                                        f"a {nm} aurora", "the aurora borealis"]))
    if "shooting" in ex:
        n = rng.choice([1, 1, 2])
        for k in range(n):
            shooting_star(c, rng, 480 - side * rng.uniform(80, 380), rng.uniform(50, 160))
        sc.sky_feats.append("a shooting star" if n == 1 else "shooting stars")
    if "moon" in ex:
        by = rng.uniform(80, 130)
        r = rng.uniform(32, 46)
        sc.sky_feats.append(AN.moon(c, rng, bx, by, r))
        sc.body = (bx, by, r)
    if "sun" in ex:
        by = rng.uniform(80, 130) if tod == "day" else rng.uniform(220, 280)
        r = rng.uniform(36, 52)
        LS.celestial(c, rng, tod, bx, by, r)
        sc.body = (bx, by, r)
        sc.sky_feats.append(rng.choice(SUN_WORDS[tod]))
    if "rainbow" in ex:
        rainbow(c, rng, rng.uniform(360, 600), sc.horizon_y + 40, rng.uniform(250, 320))
        sc.sky_feats.append(rng.choice(["a rainbow", "a bright rainbow", "a rainbow arching across the sky"]))
    if "clouds" in ex or tod == "storm":
        n = rng.randint(3, 4) if tod == "storm" else rng.randint(1, 2)
        LS.clouds(c, rng, tod, n, 190)
        if tod == "storm":
            sc.sky_feats.append(rng.choice(["dark storm clouds", "heavy clouds"]))
        elif "rain" in ex:
            sc.sky_feats.append(rng.choice(["rain clouds", "grey rain clouds"]))
        elif "clouds" in ex:
            sc.sky_feats.append(rng.choice(["fluffy clouds", "drifting clouds", "a few clouds"]))
    if "lightning" in ex:     # drawn after the terrain (see build) so mountains cannot hide it
        sc.bolt_x = 480 - side * rng.uniform(100, 350)
        sc.weather.append(rng.choice(["lightning", "a lightning bolt", "flashes of lightning"]))


# ------------------------------------------------------------------ terrains
TERRAIN_WORDS = {
    "mountains": ["in the mountains", "in a mountain valley", "in front of the mountains"],
    "hills": ["on rolling hills", "in the hills", "on a grassy hillside"],
    "snowy_woods": ["in snowy woods", "in a snowy forest", "in a winter forest", "among snowy pine trees"],
    "forest": ["in a pine forest", "at the edge of a forest", "in the woods"],
    "beach": ["on a sandy beach", "on the beach by the sea", "on the seashore", "at the seaside"],
    "sea": ["at sea", "on the open ocean", "on the sea"],
    "lake": ["by a mountain lake", "on the shore of a calm lake", "by a lake"],
    "desert": ["in the desert", "among desert dunes", "in a sandy desert"],
    "meadow": ["in a flower meadow", "in a meadow full of wildflowers", "among wildflowers"],
    "city": ["in front of a city skyline", "in a city park", "with a city skyline behind"],
}


def terrain_words(sc):
    rng, t = sc.rng, sc.terrain
    if sc.snowy and t in ("mountains", "hills", "city", "lake"):
        return {"mountains": rng.choice(["in the snowy mountains", "in a snowy mountain valley"]),
                "hills": rng.choice(["on snowy hills", "on a snow-covered hillside"]),
                "city": rng.choice(["in a snowy city park", "in front of a snowy city skyline"]),
                "lake": rng.choice(["by a frozen mountain lake", "by a snowy mountain lake"])}[t]
    if sc.autumn and t in ("forest", "hills"):
        return {"forest": rng.choice(["in an autumn forest", "in the woods in autumn"]),
                "hills": rng.choice(["on autumn hills", "in the hills in autumn"])}[t]
    return rng.choice(TERRAIN_WORDS[t])


def mountains(sc, n, base, near, caps):
    """Lean mountain range: n ridge layers, snow caps on the two highest far peaks only."""
    c, rng = sc.c, sc.rng
    for i in range(n):
        t = (i + 1) / n
        col = mix(sc.horizon, near, 0.3 + 0.7 * t)
        y = base + i * rng.uniform(40, 60)
        amp = rng.uniform(130, 200) * (1 - 0.35 * t)
        k = rng.randint(4, 6)
        pts = [(-10, y - amp * rng.uniform(0, 0.4))]
        for j in range(1, k + 1):
            x = -10 + 980 * j / k
            pts.append((x - 980 / k / 2 + rng.uniform(-25, 25), y - amp * rng.uniform(0.6, 1.0)))
            pts.append((x, y - amp * rng.uniform(0.05, 0.4)))
        c.poly(pts + [(970, 545), (-10, 545)], fill=lin(90, lighten(col, 0.08), col))
        if caps and i == 0:
            peaks = sorted(pts[1::2], key=lambda p: p[1])[:2]
            for px, py in peaks:
                d = (y - py) * 0.28
                c.poly([(px, py), (px + d * 0.75, py + d), (px + d * 0.2, py + d * 0.8), (px - d * 0.25, py + d),
                        (px - d * 0.75, py + d)], fill=A("#f4f8ff", 92))


def t_mountains(sc, lake=False):
    rng = sc.rng
    rock = sc.t(rng.choice(["#46607a", "#4f5d78", "#40604f", "#5a5470"]))
    caps = sc.snowy or rng.random() < 0.45
    n = 2 if not lake else rng.randint(1, 2)
    mountains(sc, n, rng.uniform(270, 300), rock, caps)
    if caps:
        sc.features.append("snow-capped peaks")
    if lake:
        return
    sc.ground_kind = "snow" if sc.snowy else "grass"
    sc.stage(rng.uniform(415, 440))


def t_hills(sc):
    c, rng = sc.c, sc.rng
    if sc.snowy:
        near = SNOW_COLS[sc.tod][1]
        sc.ground_kind = "snow"
    else:
        near = sc.t("#c0782f" if sc.autumn else "#4f9a4a")
    sc.hills(near, 2, rng.uniform(320, 350))
    sc.stage(rng.uniform(420, 445))
    if sc.autumn and not sc.lean:
        cols = ["#e07a3f", "#c9572e", "#f2b04a"]
        x = rng.choice([rng.uniform(30, 90), rng.uniform(870, 930)])
        blob_tree(c, x, sc.ground_y(x) + 40, rng.uniform(150, 200), sc.t(rng.choice(cols)))
        sc.features.append("an orange autumn tree")


def t_snowy_woods(sc):
    c, rng = sc.c, sc.rng
    s0, s1 = SNOW_COLS[sc.tod]
    sc.hills(s1, 1, 345, t0=0.6)
    top = rng.uniform(420, 440)
    pc = sc.t("#2f5d50") if not sc.night else "#1d3550"
    xs = sorted(rng.sample([40, 140, 240, 720, 820, 920], 2 if sc.lean else 3))
    for x in xs:
        snowy_pine(c, x + rng.uniform(-25, 25), top + 40, rng.uniform(140, 210), pc, s0, trunk=False)
    sc.features.append(rng.choice(["snowy pine trees", "snow-covered pines"]))
    sc.ground_kind = "snow"
    sc.stage(top)


def t_forest(sc):
    c, rng = sc.c, sc.rng
    top = rng.uniform(420, 440)
    if sc.autumn:
        far = mix(sc.horizon, sc.t("#b5562a"), 0.55)
        pts, x = [(-10, top + 20)], -10
        d = f"M{P(-10, top + 20)} L{P(-10, top - 60)}"
        while x < 960:
            nx = x + rng.uniform(70, 110)
            d += f" Q{P((x + nx) / 2, top - rng.uniform(110, 150))} {P(nx, top - rng.uniform(50, 80))}"
            x = nx
        c.path(d + f" L{P(x, top + 20)} Z", fill=far)
        cols = ["#e07a3f", "#c9572e", "#f2b04a", "#d9822b"]
        for x in sorted(rng.sample([40, 150, 810, 920], 2)):
            blob_tree(c, x + rng.uniform(-20, 20), top + 50, rng.uniform(160, 220), sc.t(rng.choice(cols)))
        sc.features.append(rng.choice(["orange autumn trees", "autumn trees"]))
        sc.ground_kind = "grass"
    else:
        far = mix(sc.horizon, sc.t("#24503a") if not sc.night else "#13243f", 0.6)
        pts, x = [(-10, top + 20)], -10
        while x < 970:
            pts.append((x + rng.uniform(18, 28), top - rng.uniform(80, 130)))
            x += rng.uniform(56, 76)
            pts.append((x, top - rng.uniform(25, 45)))
        pts.append((970, top + 20))
        c.poly(pts, fill=far)
        pc = sc.t("#2f6b45") if not sc.night else "#1a3a3f"
        for x in sorted(rng.sample([40, 150, 810, 920], 2)):
            snowy_pine(c, x + rng.uniform(-20, 20), top + 50, rng.uniform(170, 230), pc, None)
        sc.features.append(rng.choice(["tall pine trees", "pine trees"]))
        sc.ground_kind = "forest"
    sc.stage(top)


def _water_glint(sc, y0, y1):
    c, rng = sc.c, sc.rng
    if sc.body:
        bx = sc.body[0]
        col = "#fff3c4" if not sc.night else "#f4f1d0"
        for k in range(3):
            w = rng.uniform(50, 110) * (1 - 0.2 * k)
            c.rect(bx - w / 2 + rng.uniform(-10, 10), y0 + 10 + k * (y1 - y0) * 0.22, w, 3, fill=A(col, 55 - 12 * k))
    segs = []
    for _ in range(3):
        x, y = rng.uniform(20, 860), rng.uniform(y0 + 20, y1 - 10)
        segs.append(f"M{P(x, y)} L{P(x + rng.uniform(30, 80), y)}")
    c.path(" ".join(segs), fill="none", stroke=A("#ffffff", 30), sw=2)


def _sea_col(sc):
    return sc.t("#2d7fb8") if not sc.night else "#1a2f66"


def t_beach(sc):
    c, rng = sc.c, sc.rng
    hz = sc.horizon_y
    sea = _sea_col(sc)
    sc.sea_grad = (mix(sc.horizon, sea, 0.6), darken(sea, 0.15), hz)
    c.rect(-10, hz, 980, 560 - hz, fill=lin(90, *sc.sea_grad[:2]))
    top = rng.uniform(425, 450)
    _water_glint(sc, hz, top)
    sc.water = (hz + 30, top - 10)
    sc.ground_kind = "sand"
    sc.stage(top)
    if not sc.lean and rng.random() < 0.35:
        sc.palm_x = rng.choice([rng.uniform(20, 90), rng.uniform(870, 940)])
    sc.features.append(rng.choice(["gentle waves", "the sea", "the ocean"]))


def t_sea(sc):
    c, rng = sc.c, sc.rng
    hz = sc.horizon_y
    sea = _sea_col(sc)
    sc.sea_grad = (mix(sc.horizon, sea, 0.6), darken(sea, 0.25), hz)
    c.rect(-10, hz, 980, 560 - hz, fill=lin(90, *sc.sea_grad[:2]))
    _water_glint(sc, hz, 520)
    segs = []
    for _ in range(5):
        x, y = rng.uniform(30, 900), rng.uniform(hz + 60, 520)
        segs.append(f"M{P(x - 20, y)} Q{P(x, y - 10)} {P(x + 20, y)}")
    c.path(" ".join(segs), fill="none", stroke=A("#ffffff", 50), sw=3)
    sc.water = (hz + 40, 520)
    sc.stage_top = None
    sc.features.append(rng.choice(["rolling waves", "gentle waves"]))


def t_lake(sc):
    c, rng = sc.c, sc.rng
    t_mountains(sc, lake=True)
    wt = rng.uniform(335, 355)
    sc.horizon_y = wt
    lake = sc.t("#4a8fc0") if not sc.night else "#1d3570"
    c.rect(-10, wt, 980, 560 - wt, fill=lin(90, mix(sc.horizon, lake, 0.45), darken(lake, 0.2)))
    top = rng.uniform(455, 470)
    _water_glint(sc, wt, top)
    sc.water = (wt + 25, top - 8)
    sc.ground_kind = "snow" if sc.snowy else "grass"
    sc.stage(top)


def t_desert(sc):
    c, rng = sc.c, sc.rng
    sand = rng.choice(["#d9893b", "#e0a458", "#c9663a"])
    if sc.night:
        sand = mix(sand, "#2a3a78", 0.55)
    else:
        sand = sc.t(sand)
    if not sc.lean and rng.random() < 0.45:
        for _ in range(rng.randint(1, 2)):
            mx, mw, mh = rng.uniform(40, 780), rng.uniform(130, 220), rng.uniform(60, 120)
            c.poly([(mx, 385), (mx + mw * 0.12, 380 - mh), (mx + mw * 0.88, 380 - mh), (mx + mw, 385)],
                   fill=mix(sc.horizon, darken(sand, 0.3), 0.6))
        sc.features.append("red rock mesas")
    LS.dunes(c, rng, sc.horizon, sand, 2, rng.uniform(360, 385))
    sc.ground_kind = "desert"
    sc.stage(rng.uniform(430, 450))
    if rng.random() < (0.35 if sc.lean else 0.7):
        sc.cactus_x = rng.choice([rng.uniform(30, 90), rng.uniform(870, 930)])


FLOWER_COLS = ["#ff8fab", "#ffd166", "#ffffff", "#c77dff", "#ff7b7b", "#8ecae6"]


def t_meadow(sc):
    c, rng = sc.c, sc.rng
    near = sc.t("#5aa64f")
    sc.hills(near, rng.randint(1, 2), rng.uniform(330, 360))
    sc.ground_kind = "grass"
    sc.stage(rng.uniform(415, 435))
    cols = rng.sample(FLOWER_COLS, 2)
    for k in range(1 if sc.lean else 2):
        pts = [(rng.uniform(10, 950), rng.uniform(sc.stage_top + 50, 530)) for _ in range(5)]
        dots(c, pts, sc.t(cols[k]) if not sc.night else mix(cols[k], "#8a9ad8", 0.3), 7)
    sc.flower_cols = cols
    sc.features.append(rng.choice(["colourful wildflowers", "little flowers", "flowers in the grass"]))


def t_city(sc):
    c, rng = sc.c, sc.rng
    top = rng.uniform(430, 450)
    base = top + 15
    night = sc.night or sc.tod == "storm"
    bcol = "#1f2648" if sc.night else sc.t(rng.choice(["#7f93b0", "#8a8fb0", "#6f8aa6"]))
    for layer in range(2):
        x, pts, wins = -10, [(-10, base + 5)], []
        col = mix(sc.horizon, bcol, 0.55 if layer == 0 else 0.92)
        while x < 960:
            w = rng.uniform(100, 160) if layer == 0 else rng.uniform(70, 130)
            h = (rng.uniform(150, 240) if layer == 0 else rng.uniform(70, 180))
            pts.append((x, base - h))
            if rng.random() < 0.2:
                pts.append((x + w / 2, base - h - w * 0.45))
            pts.append((x + w, base - h))
            if layer == 1:
                for _ in range(rng.randint(1, 2) if night else rng.choice([0, 0, 1])):
                    wins.append((x + rng.uniform(10, w - 10), base - rng.uniform(20, h - 12)))
            x += w
        pts.append((x, base + 5))
        c.poly(pts, fill=col)
    dots(c, wins, "#ffd27a" if night else A("#e8f1ff", 70), 6)
    sc.features.append(rng.choice(["lit windows", "glowing windows"]) if night else rng.choice(["tall buildings", "skyscrapers"]))
    sc.ground_kind = "snow" if sc.snowy else "park"
    sc.stage(top)


TERRAINS = {"mountains": t_mountains, "hills": t_hills, "snowy_woods": t_snowy_woods, "forest": t_forest,
            "beach": t_beach, "sea": t_sea, "lake": t_lake, "desert": t_desert, "meadow": t_meadow,
            "city": t_city}
LAND = ["mountains", "hills", "snowy_woods", "forest", "beach", "lake", "desert", "meadow", "city"]


def terrain_props(sc):
    """Small terrain extras that must be drawn after the stage (palms, cacti)."""
    c, rng = sc.c, sc.rng
    if getattr(sc, "palm_x", None) is not None:
        LS.palm(c, sc.palm_x, sc.ground_y(sc.palm_x) + 30, rng.uniform(170, 220), sc.t("#2f6b3e") if not sc.night else "#163040")
        sc.features.append("a palm tree")
    if getattr(sc, "cactus_x", None) is not None:
        LS.cactus(c, sc.cactus_x, sc.ground_y(sc.cactus_x) + 40, rng.uniform(90, 130), sc.t("#3f8a4a") if not sc.night else "#24405a")
        sc.features.append(rng.choice(["a saguaro cactus", "a cactus"]))


# ------------------------------------------------------------------ subjects
# Each subject: where (terrains), place (ground / perch / water / sky), h (base height px),
# aspect (width / height), plus a draw(sc, x, y, h) -> dict(noun, short, verb).
def _pick_coat(sc, coats, dark_ok=True, white_ok=True):
    ok = []
    for co in coats:
        main = co["main"]
        if not dark_ok and _light(main) < 0.3:
            continue
        if not white_ok and _light(main) > 0.9:
            continue
        ok.append(co)
    return sc.rng.choice(ok or coats)


def _acc(sc, opts=("scarf", "beanie")):
    """Winter accessory sometimes when it is cold."""
    if (sc.snowy or sc.terrain == "snowy_woods") and sc.rng.random() < 0.45:
        return sc.rng.choice(opts)
    return None


def _face(sc):
    return sc.rng.choices(["open", "happy"], [0.75, 0.25])[0]


def _white_ok(sc):
    return not (sc.ground_kind == "snow" and sc.tod in ("day", "dawn", "storm"))


def _moonlight(sc, x, y, h):
    if sc.night:
        sc.c.ell(x, y - h * 0.5, h * 0.55, h * 0.6, fill=A("#dce6ff", 13), soft=h * 0.2)


def d_fox(sc, x, y, h):
    rng = sc.rng
    coats = AN.FOX_COATS if sc.ground_kind == "snow" else AN.FOX_COATS[:3]
    coat = _pick_coat(sc, coats, white_ok=_white_ok(sc))
    acc = _acc(sc)
    ac = AN.pick_scarf(rng, coat["main"])
    s = h / 215
    _moonlight(sc, x, y, h)
    AN.shadow(sc.c, x + 10 * s, y - 3, 75 * s)
    AN.draw_fox(Rig(sc.c, x, y, s, m=rng.random() < 0.5), coat, _face(sc), acc, ac[0])
    word = "arctic fox" if coat["word"] == "arctic white" else f"{coat['word']} fox"
    noun = f"{article(word)} {word}"
    if acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    return dict(noun=noun, short="a fox", verb=rng.choice(["sitting", "sitting", "resting"]), plural="foxes")


def d_cat(sc, x, y, h):
    rng = sc.rng
    coat = _pick_coat(sc, AN.CAT_COATS, dark_ok=not sc.night, white_ok=_white_ok(sc))
    acc = rng.choice([None, None, "scarf", "collar", "bow"]) if not sc.snowy else rng.choice([None, "scarf"])
    ac = AN.pick_scarf(rng, coat["main"])
    s = h / 215
    _moonlight(sc, x, y, h)
    AN.shadow(sc.c, x, y - 3, 70 * s)
    AN.draw_cat(Rig(sc.c, x, y, s, m=rng.random() < 0.5), coat, _face(sc), acc, ac[0])
    noun = f"{article(coat['word'])} {coat['word']} cat"
    if acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    return dict(noun=noun, short="a cat", verb=rng.choice(["sitting", "sitting", "sitting quietly"]), plural="cats")


def d_owl(sc, x, y, h):
    rng = sc.rng
    coat = _pick_coat(sc, AN.OWL_COATS, white_ok=_white_ok(sc))
    perch = rng.choice(["stump", "log"])
    s = h / 235
    ph = 62 * s
    bark = "#7a5038" if not sc.night else "#5a4a5a"
    _moonlight(sc, x, y, h)
    AN.shadow(sc.c, x, y - 3, 70 * s)
    if perch == "stump":
        stump(sc.c, x, y, 110 * s, ph, bark)
        where = rng.choice(["perched on a tree stump", "sitting on an old stump"])
    else:
        log_perch(sc.c, x, y, 190 * s, ph, bark)
        where = rng.choice(["perched on a log", "sitting on a fallen log"])
    acc = _acc(sc)
    ac = AN.pick_scarf(rng, coat["main"])
    AN.draw_owl(Rig(sc.c, x, y - ph + 6 * s, s), coat, rng.choices(["open", "happy"], [0.85, 0.15])[0], acc, ac[0])
    noun = f"{article(coat['word'])} {coat['word']} owl"
    if acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    return dict(noun=noun, short="an owl", verb=where, plural="owls")


def d_penguin(sc, x, y, h):
    rng = sc.rng
    s = h / 165
    body = rng.choice(["#2d3a4f", "#33415c"]) if not sc.night else "#3d4f70"
    acc = rng.choice([None, "scarf", "beanie", "scarf"])
    ac = rng.choice(AN.SCARVES)
    AN.shadow(sc.c, x, y - 2, 55 * s, op=18)
    AN.draw_penguin(Rig(sc.c, x, y, s), body, _face(sc), acc, ac[0])
    noun = "a penguin"
    if acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    return dict(noun=noun, short="a penguin", verb=rng.choice(["standing", "standing", "waddling"]), plural="penguins")


def d_bear(sc, x, y, h):
    rng = sc.rng
    kinds = ["brown", "panda"] if sc.ground_kind != "snow" else ["brown", "polar", "panda"]
    if sc.ground_kind == "snow" and sc.tod not in ("day", "dawn", "storm"):
        kinds += ["polar", "polar"]
    if sc.ground_kind == "snow" and sc.tod in ("day", "dawn", "storm"):
        kinds = ["brown", "panda"]
    kind = rng.choice(kinds)
    s = h / 212
    acc = _acc(sc, ("scarf", "beanie"))
    ac = AN.pick_scarf(rng, AN.BEARS[kind]["main"])
    hold = "honey" if kind == "brown" and rng.random() < 0.25 and not acc else (
        "bamboo" if kind == "panda" and rng.random() < 0.4 and not acc else None)
    _moonlight(sc, x, y, h)
    AN.shadow(sc.c, x, y - 4, 80 * s)
    AN.draw_bear(Rig(sc.c, x, y, s, m=rng.random() < 0.5), kind, _face(sc), acc, ac[0], hold)
    word = AN.BEARS[kind]["word"]
    noun = f"{article(word)} {word}"
    if hold == "honey":
        noun += " holding a pot of honey"
    elif hold == "bamboo":
        noun += " holding bamboo"
    elif acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    short = "a panda" if kind == "panda" else ("a polar bear" if kind == "polar" else "a bear")
    return dict(noun=noun, short=short, verb="sitting", plural="bears" if kind != "panda" else "pandas")


def d_bunny(sc, x, y, h):
    rng = sc.rng
    coat = _pick_coat(sc, AN.BUNNY_COATS, white_ok=_white_ok(sc))
    s = h / 250
    lop = rng.random() < 0.25
    carrot = rng.random() < 0.2
    acc = rng.choice([None, None, "bow"] + (["scarf"] if not carrot else []))
    ac = AN.pick_scarf(rng, coat["main"])
    _moonlight(sc, x, y, h)
    AN.shadow(sc.c, x, y - 3, 65 * s)
    AN.draw_bunny(Rig(sc.c, x, y, s, m=rng.random() < 0.5), coat, _face(sc), lop, acc, ac[0], carrot)
    noun = f"{article(coat['word'])} {coat['word']} {'lop-eared ' if lop else ''}bunny"
    if carrot:
        noun += " holding a carrot"
    elif acc:
        noun += " wearing " + AN.acc_phrase(acc, ac[1])
    return dict(noun=noun, short=rng.choice(["a bunny", "a rabbit"]), verb="sitting", plural="bunnies")


def d_frog(sc, x, y, h):
    rng = sc.rng
    f = rng.choice(AN.FROGS)
    s = h / 140
    crown = rng.random() < 0.15
    AN.shadow(sc.c, x, y - 2, 70 * s)
    AN.draw_frog(Rig(sc.c, x, y, s), f, _face(sc), crown)
    noun = f"{article(f['word'])} {f['word']} frog" + (" wearing a tiny golden crown" if crown else "")
    return dict(noun=noun, short="a frog", verb=rng.choice(["sitting", "sitting happily"]), plural="frogs")


def d_bird(sc, x, y, h):
    rng = sc.rng
    key = rng.choice(list(AN.BIRDS))
    b = AN.BIRDS[key]
    s = h / 160
    ph = 70 * s
    bark = "#7a5038" if not sc.night else "#5a4a5a"
    AN.shadow(sc.c, x, y - 3, 50 * s)
    if rng.random() < 0.5:
        stump(sc.c, x, y, 90 * s, ph, bark)
        where = "perched on a tree stump"
    else:
        sc.c.rect(x - 9 * s, y - ph - 10 * s, 18 * s, ph + 10 * s, fill=lin(0, "#c79a6b", "#8a6040"))
        sc.c.rect(x - 13 * s, y - ph - 14 * s, 26 * s, 8 * s, fill="#7a5038")
        ph += 10 * s
        where = "perched on a fence post"
    AN.draw_bird(Rig(sc.c, x, y - ph + 2 * s, s, m=rng.random() < 0.5), b, _face(sc))
    return dict(noun=f"{article(b['word'])} {b['word']}", short="a little bird", verb=where, plural="birds")


def d_whale(sc, x, y, h):
    rng = sc.rng
    w = rng.choice(AN.WHALES)
    s = h / 150
    AN.draw_whale(Rig(sc.c, x, y, s, m=rng.random() < 0.5), w, _face(sc), spout=True)
    # water in front of the belly, matching the sea gradient at that height
    top, bot, hz = sc.sea_grad
    yt = y + 22 * s
    ry = 140

    def at(yy):
        col = mix(top, bot, clamp((yy - hz) / (560 - hz)))
        return sc.fn(col) if sc.fn else col
    sc.c.ell(x, yt + ry, 200 * s + 60, ry, fill=lin(90, at(yt), at(yt + ry)))
    word = f"{w['word']} whale" if w["word"] != "blue" else "big blue whale"
    return dict(noun=f"{article(word)} {word}", short="a whale",
                verb=rng.choice(["spouting water", "swimming", "surfacing"]), plural="whales")


# ---- objects
WALLS = [("#8a5a3c", "wooden"), ("#a0522d", "log"), ("#c0392b", "red"), ("#6d4c41", "wooden"),
         ("#e9dcc9", "white")]


def d_cabin(sc, x, y, h):
    rng = sc.rng
    s = h / 1.05
    wall, wword = rng.choice(WALLS)
    roof = rng.choice(["#3e2723", "#2c3e50", "#5d4037"])
    lit = sc.night or sc.tod == "storm"
    LS.cabin(sc.c, x - s / 2, y, s, wall, roof, lit)
    smoke = rng.random() < 0.5
    if smoke:
        cx, cy = x - s / 2 + s * 0.74, y - s * 0.6 - s * 0.45
        for k in range(3):
            sc.c.circle(cx + k * s * 0.08, cy - s * 0.1 - k * s * 0.14, s * (0.05 + 0.025 * k),
                        fill=A("#e8edf5", 60 - 15 * k))
    noun = rng.choice([f"a little {wword} cabin", f"a cosy {wword} cabin", "a cabin"])
    extra = []
    if lit:
        extra.append(rng.choice(["a glowing window", "warm light in the window"]))
    if smoke:
        extra.append("smoke rising from the chimney")
    if extra:
        noun += " with " + join_list(extra)
    return dict(noun=noun, short="a cabin", verb="", plural="cabins")


TENTS = [("#e76f51", "red"), ("#f4a261", "orange"), ("#2a9d8f", "teal"), ("#e9c46a", "yellow"), ("#4361ee", "blue")]


def d_camp(sc, x, y, h):
    rng = sc.rng
    col, word = rng.choice(TENTS)
    s = h / 0.7
    side = rng.choice([-1, 1])
    tx = x - side * s * 0.3
    LS.tent(sc.c, tx, y, s, col)
    LS.campfire(sc.c, tx + side * s * 0.85, y + 6, s * 0.26)
    return dict(noun=f"{article(word)} {word} tent and a campfire", short="a tent and a campfire", verb="",
                plural="tents")


def d_campfire(sc, x, y, h):
    LS.campfire(sc.c, x, y, h / 0.95)
    return dict(noun=sc.rng.choice(["a campfire", "a crackling campfire"]), short="a campfire", verb="", plural="campfires")


def d_sailboat(sc, x, y, h):
    rng = sc.rng
    sail, sword = rng.choice([("#ffffff", "white"), ("#f4e3c1", "cream"), ("#e76f51", "red"), ("#ffd166", "yellow")])
    hull = rng.choice(["#8a5a3c", "#2b2d42", "#c0392b", "#1d4e89"])
    LS.sailboat(sc.c, x, y, h / 1.1, hull, sail)
    return dict(noun=f"a sailboat with {article(sword)} {sword} sail", short="a sailboat",
                verb=rng.choice(["sailing", "drifting"]), plural="sailboats")


def d_lighthouse(sc, x, y, h):
    rng = sc.rng
    rock = sc.t("#5a5f6a") if not sc.night else "#2a3150"
    if sc.fn:
        rock = sc.fn(rock)
    c = sc.c
    if sc.terrain == "sea":
        # cliff rising from the water at the side of the slide
        k = 1 if x > 480 else -1
        e = 980 if k > 0 else -20
        c.path(smooth_path([(x - k * 170, 545), (x - k * 120, y + 30), (x - k * 40, y), (x + k * 80, y + 5),
                            (e, y + 30)]) + f" L{P(e, 545)} Z", fill=lin(90, lighten(rock, 0.1), darken(rock, 0.25)))
        where = rng.choice(["on a rocky cliff", "on a cliff above the sea"])
    else:
        c.path(smooth_path([(x - 110, y + 25), (x - 70, y - 8), (x, y - 14), (x + 75, y - 6), (x + 115, y + 25)]) + " Z",
               fill=lin(90, lighten(rock, 0.1), darken(rock, 0.2)))
        y -= 8
        where = "on the rocks"
    lit = sc.night or sc.tod == "storm"
    k = h / H0
    with c.frame(x, y, k):
        LS.lighthouse(c, 0, 0, h / 1.25 / k, lit)
    noun = "a red and white lighthouse" if rng.random() < 0.5 else "a lighthouse"
    if lit:
        noun += rng.choice([" shining its beam", " with a bright beam of light"])
    return dict(noun=noun, short="a lighthouse", verb=where, plural="lighthouses")


def d_windmill(sc, x, y, h):
    col = "#e9dcc9" if not sc.night else "#8a90b0"
    LS.windmill(sc.c, x, y, h / 1.5, col, sc.night)
    return dict(noun=sc.rng.choice(["a windmill", "an old windmill"]), short="a windmill", verb="", plural="windmills")


def d_balloon(sc, x, y, h):
    rng = sc.rng
    sets = [(["#e63946", "#ffd166", "#e63946"], "red and yellow"), (["#4361ee", "#ffffff", "#4361ee"], "blue and white"),
            (["#2a9d8f", "#f4a261", "#e9c46a"], "striped"), (["#9d4edd", "#ff8fab", "#ffd166"], "colourful"),
            (["#ff7b00", "#ffd166", "#ff7b00"], "orange and yellow")]
    cols, word = rng.choice(sets)
    r = h / 3.0
    hot_air_balloon(sc.c, rng, x, y - h + r, r, cols)
    return dict(noun=f"{article(word)} {word} hot air balloon", short="a hot air balloon",
                verb=rng.choice(["floating in the sky", "drifting overhead", "drifting across the sky"]), plural="hot air balloons")


ROCKETS = [("#f4f1ea", "#e63946", "red and white"), ("#eef2f7", "#3a86ff", "blue and white"),
           ("#ffd166", "#ef476f", "yellow and pink"), ("#e5e7eb", "#fb8500", "silver and orange")]


def d_rocket(sc, x, y, h):
    rng = sc.rng
    body, acc, word = rng.choice(ROCKETS)
    s = h / 260
    ang = rng.choice([-1, 1]) * rng.uniform(12, 30)
    oy = y - h * 0.62
    a = math.radians(ang)
    # exhaust puffs trailing behind
    for k in range(3, 0, -1):
        d = (130 + k * 42) * s
        c_ = "#ffffff" if not sc.night else "#dfe4f5"
        sc.c.circle(x - math.sin(a) * d, oy + math.cos(a) * d, (14 + 7 * k) * s, fill=A(c_, 80 - 15 * k))
    draw_rocket(SRig(sc.c, x, oy, ang, s), rng, body, acc, rng.uniform(70, 100), stripe=rng.random() < 0.5)
    return dict(noun=f"{article(word)} {word} rocket", short="a rocket",
                verb=rng.choice(["flying across the sky", "blasting off into the sky", "soaring upward"]),
                plural="rockets")


def d_ufo(sc, x, y, h, beam_to=None, target=None):
    rng = sc.rng
    c = sc.c
    s = h / 70
    uy = y - h * 0.6
    metal = rng.choice([("#e9ecef", "#868e96", "silver"), ("#d8f3dc", "#52796f", "green"),
                        ("#e0c3fc", "#7b5ea7", "purple")])
    beam = rng.choice([("#b8ff6b", "green"), ("#7df9ff", "cyan"), ("#fff3a0", "yellow")])
    if beam_to:
        bw = rng.uniform(85, 120) * max(1, s * 0.9)
        c.poly([(x - 26 * s, uy + 12 * s), (x + 26 * s, uy + 12 * s), (x + bw, beam_to), (x - bw, beam_to)],
               fill=lin(90, A(beam[0], 65), A(beam[0], 12)))
        c.ell(x, beam_to, bw * 1.05, 13, fill=A(beam[0], 40), soft=6)
    c.ell(x, uy - 10 * s, 30 * s, 27 * s, fill=lin(90, A("#e6fbff", 90), A("#9ef0ff", 75)))
    c.ell(x, uy + 2 * s, 84 * s, 20 * s, fill=lin(90, metal[0], metal[1]))
    c.ell(x, uy + 8 * s, 58 * s, 7 * s, fill=darken(metal[1], 0.35))
    dots(c, [(x + (k - 2) * 28 * s, uy + 2 * s - abs(k - 2) * 1.5) for k in range(5)], "#ffffff", round(7 * s))
    noun = rng.choice(["a UFO", "a flying saucer", f"a {metal[2]} flying saucer"])
    if beam_to:
        noun += f" with a glowing {beam[1]} beam"
        verb = rng.choice(["hovering low", "beaming light down", "hovering above the ground"])
    else:
        verb = rng.choice(["hovering in the sky", "hovering overhead"])
    return dict(noun=noun, short="a UFO", verb=verb, plural="UFOs")


SCARF_COLS = [("#e63946", "red"), ("#2a9d8f", "teal"), ("#f4a261", "orange"), ("#4361ee", "blue"), ("#9d4edd", "purple")]


def d_snowman(sc, x, y, h):
    rng = sc.rng
    c = sc.c
    r1 = h / 4.5
    r2, r3 = r1 * 0.72, r1 * 0.5
    y1 = y - r1
    y2 = y1 - r1 - r2 * 0.7
    y3 = y2 - r2 - r3 * 0.75
    s0, s1 = SNOW_COLS[sc.tod]
    AN.shadow(c, x, y - 2, r1 * 1.2)
    c.path(f"M{P(x - r2 * 0.8, y2)} L{P(x - r2 * 1.9, y2 - r2 * 0.7)} M{P(x + r2 * 0.8, y2)} "
           f"L{P(x + r2 * 1.9, y2 - r2 * 0.4)}", fill="none", stroke="#6d4c41", sw=max(3, r1 * 0.07))
    body = lin(0, "#ffffff", s1) if sc.tod not in NIGHTISH else lin(0, "#eef2ff", "#a9b6dc")
    for yy, r in ((y1, r1), (y2, r2), (y3, r3)):
        c.circle(x, yy, r, fill=body)
    col, word = rng.choice(SCARF_COLS)
    c.shape("rrect", x - r3 * 1.05, y3 + r3 * 0.72, r3 * 2.1, r3 * 0.42, fill=col, adj=50)
    c.shape("rrect", x + r3 * 0.2, y3 + r3 * 0.9, r3 * 0.42, r3 * 1.2, fill=darken(col, 0.1), adj=30, rot=-12)
    hat = rng.random() < 0.6
    if hat:
        c.rect(x - r3 * 0.68, y3 - r3 * 1.7, r3 * 1.36, r3 * 1.0, fill="#22222e")
        c.shape("rrect", x - r3 * 1.05, y3 - r3 * 0.8, r3 * 2.1, r3 * 0.2, fill="#22222e", adj=50)
    dots(c, [(x - r3 * 0.35, y3 - r3 * 0.15), (x + r3 * 0.35, y3 - r3 * 0.15),
             (x, y2 - r2 * 0.35), (x, y2 + r2 * 0.1)], "#1b1b2f", max(4, r3 * 0.2))
    c.poly([(x, y3 + r3 * 0.02), (x + r3 * 0.9, y3 + r3 * 0.18), (x, y3 + r3 * 0.26)], fill="#f77f00")
    noun = f"a snowman with {article(word)} {word} scarf" + (" and a top hat" if hat else "")
    return dict(noun=noun, short="a snowman", verb="", plural="snowmen")


def d_pumpkin(sc, x, y, h):
    rng = sc.rng
    n = rng.choice([1, 2, 3])
    carved = sc.night and rng.random() < 0.7
    w = h / 0.8
    xs = {1: [x], 2: [x - w * 0.55, x + w * 0.5], 3: [x - w * 0.75, x + w * 0.7, x]}[n]
    ws = {1: [w], 2: [w, w * 0.75], 3: [w * 0.8, w * 0.7, w]}[n]
    for i, (px, pw) in enumerate(zip(xs, ws)):
        AN.shadow(sc.c, px, y - 2, pw * 0.55)
        cs_pumpkin(sc.c, rng, px, y + (6 if i == 2 else 0), pw, carved=carved and i == n - 1)
    word = "jack-o'-lantern" if carved else "pumpkin"
    if n == 1:
        noun = f"a glowing {word}" if carved else rng.choice(["a big orange pumpkin", "a pumpkin"])
    else:
        noun = f"{['', '', 'two', 'three'][n]} pumpkins" + (" with a glowing jack-o'-lantern" if carved else "")
    return dict(noun=noun, short=noun, verb="", plural="pumpkins")


def d_xmas_tree(sc, x, y, h):
    rng = sc.rng
    c = sc.c
    g = rng.choice(["#2d7a4a", "#2a6b48", "#357f45"])
    if sc.night:
        g = mix(g, "#1b3a5a", 0.25)
    c.rect(x - h * 0.05, y - h * 0.12, h * 0.1, h * 0.13, fill="#6b4226")
    tiers = [(0.08, 0.45, 0.42), (0.3, 0.72, 0.56), (0.5, 1.0, 0.7)]
    for i, (t0, t1, wf) in enumerate(reversed(tiers)):
        w = h * wf
        c.shape("tri", x - w / 2, y - h * 0.1 - h * (1 - t0) * 0.88, w, h * (t1 - t0) * 0.88 + 4,
                fill=lin(0, lighten(g, 0.12), darken(g, 0.15)))
    cols = rng.sample(["#e63946", "#ffd166", "#4cc9f0", "#f1faee", "#ff8fab"], 2)
    for k, col in enumerate(cols):
        pts = []
        for _ in range(4):
            v = rng.uniform(0.2, 0.85)
            half = h * 0.33 * v
            pts.append((x + rng.uniform(-half, half), y - h * 0.12 - h * 0.88 * (1 - v) + h * 0.04))
        dots(c, pts, col, max(6, h * 0.045))
    c.shape_c("star5", x, y - h * 1.0, h * 0.17, h * 0.16, fill="#ffd60a", glow=(10, A("#ffd60a", 60)))
    noun = rng.choice(["a decorated Christmas tree", "a Christmas tree with a gold star",
                       "a little Christmas tree with baubles"])
    return dict(noun=noun, short="a Christmas tree", verb="", plural="Christmas trees")


def d_lone_tree(sc, x, y, h):
    rng = sc.rng
    c = sc.c
    t = sc.terrain
    if t == "beach":
        LS.palm(c, x - h * 0.1, y, h, sc.t("#2f6b3e") if not sc.night else "#163040")
        return dict(noun="a tall palm tree", short="a palm tree", verb="", plural="palm trees")
    if t == "desert":
        LS.cactus(c, x, y, h * 0.75, sc.t("#3f8a4a") if not sc.night else "#24405a")
        return dict(noun="a big saguaro cactus", short="a cactus", verb="", plural="cacti")
    if sc.ground_kind == "snow" or rng.random() < 0.35:
        col = "#2f6b4a" if not sc.night else "#1e3b52"
        snowy_pine(c, x, y, h, col, SNOW_COLS[sc.tod][0] if sc.ground_kind == "snow" else None)
        return dict(noun="a snowy pine tree" if sc.ground_kind == "snow" else "a tall pine tree",
                    short="a pine tree", verb="", plural="pine trees")
    if sc.autumn or rng.random() < 0.25:
        col, word = rng.choice([("#e07a3f", "orange"), ("#c9572e", "red"), ("#f2b04a", "golden")])
    else:
        col, word = rng.choice([("#4f9a4a", "green"), ("#5fae5a", "leafy green"), ("#e8a0c0", "pink blossoming")])
    if sc.night:
        col = mix(col, "#2a3a78", 0.4)
    LS.round_tree(c, x, y, h, col)
    return dict(noun=rng.choice([f"a lone {word} tree", f"a big {word} tree", f"a single round {word} tree"]),
                short="a lone tree", verb="", plural="trees")


ALL_LAND_NOSEA = ["mountains", "hills", "snowy_woods", "forest", "lake", "meadow", "city"]
SNOWY_OK = {"mountains", "hills", "city", "lake"}

# key: (draw, place, base height, aspect w/h, where, tods (None=any), needs_snow, weight, kind)
SUBJECTS = {
    "fox": (d_fox, "ground", 225, 0.95, ALL_LAND_NOSEA + ["desert"], None, False, 3.0, "animal"),
    "cat": (d_cat, "ground", 220, 0.8, ALL_LAND_NOSEA + ["beach", "desert"], None, False, 2.5, "animal"),
    "owl": (d_owl, "ground", 230, 0.75, ALL_LAND_NOSEA, None, False, 2.2, "animal"),
    "penguin": (d_penguin, "ground", 190, 0.7, ["snowy_woods", "beach", "mountains", "hills", "city", "lake"],
                None, "snow_or_beach", 1.6, "animal"),
    "bear": (d_bear, "ground", 225, 0.85, ["mountains", "hills", "snowy_woods", "forest", "lake", "meadow"],
             None, False, 1.8, "animal"),
    "bunny": (d_bunny, "ground", 225, 0.6, ALL_LAND_NOSEA, None, False, 2.2, "animal"),
    "frog": (d_frog, "ground", 140, 1.25, ["lake", "meadow", "forest", "hills"], ("day", "dawn", "sunset", "night", "dusk"),
             "no_snow", 1.0, "animal"),
    "bird": (d_bird, "ground", 170, 0.7, ALL_LAND_NOSEA + ["beach"], ("day", "dawn", "sunset", "dusk"), False, 1.2, "animal"),
    "whale": (d_whale, "water", 150, 2.2, ["sea", "beach"], ("day", "dawn", "sunset", "night", "dusk"), "no_snow", 1.2, "animal"),
    "cabin": (d_cabin, "ground", 230, 1.15, ["mountains", "hills", "snowy_woods", "forest", "lake", "meadow"],
              None, False, 2.0, "object"),
    "camp": (d_camp, "ground", 130, 2.4, ["mountains", "hills", "snowy_woods", "forest", "lake", "desert", "meadow", "beach"],
             ("day", "dawn", "sunset", "night", "dusk"), False, 1.5, "object"),
    "campfire": (d_campfire, "ground", 55, 1.6, ["mountains", "hills", "snowy_woods", "forest", "lake", "desert", "beach"],
                 ("sunset", "night", "dusk"), False, 0.0, "object"),   # companion only
    "sailboat": (d_sailboat, "water", 150, 0.9, ["sea", "beach", "lake"], None,
                 "no_snow", 1.2, "object"),
    "lighthouse": (d_lighthouse, "ground", 280, 0.6, ["sea", "beach"], None, "no_snow", 1.4, "object"),
    "windmill": (d_windmill, "ground", 310, 0.75, ["hills", "meadow"], None, False, 0.9, "object"),
    "balloon": (d_balloon, "sky", 190, 0.7, LAND + ["sea"], ("day", "dawn", "sunset", "dusk"), False, 1.2, "object"),
    "rocket": (d_rocket, "sky", 230, 0.6, LAND + ["sea"], ("day", "dawn", "sunset", "night", "dusk"), False, 1.0, "object"),
    "ufo": (d_ufo, "sky", 70, 2.4, LAND + ["sea"], ("night", "dusk", "sunset", "day"), False, 1.2, "object"),
    "snowman": (d_snowman, "ground", 280, 0.75, ["snowy_woods", "mountains", "hills", "city", "lake"], None, "snow", 1.4, "object"),
    "pumpkin": (d_pumpkin, "ground", 95, 1.9, ["hills", "forest", "meadow", "city", "mountains"], None, "no_snow", 0.9, "object"),
    "xmas_tree": (d_xmas_tree, "ground", 285, 0.62, ["snowy_woods", "city", "mountains", "hills"],
                  ("night", "dusk", "day", "dawn"), "snow", 1.0, "object"),
    "lone_tree": (d_lone_tree, "ground", 290, 0.6, ["mountains", "hills", "lake", "meadow", "beach", "desert", "snowy_woods"],
                  None, False, 0.8, "object"),
}
BIG_OBJECTS = {"cabin", "windmill", "lighthouse", "lone_tree", "xmas_tree"}


def subject_ok(key, terrain, tod, snowy):
    _d, place, _h, _a, where, tods, snow_req, _w, _k = SUBJECTS[key]
    if terrain not in where:
        return False
    if tods and tod not in tods:
        return False
    if snow_req == "snow" and not snowy:
        return False
    if snow_req == "no_snow" and snowy:
        return False
    if snow_req == "snow_or_beach" and not (snowy or terrain == "beach"):
        return False
    return True


# ------------------------------------------------------------------ planning
TERRAIN_W = {"mountains": 3, "hills": 3, "snowy_woods": 3, "forest": 3, "beach": 2.5, "sea": 2, "lake": 2.5,
             "desert": 2.5, "meadow": 3, "city": 2}
TOD_W = {"day": 3, "sunset": 2.5, "dawn": 1.5, "dusk": 1.5, "night": 3.5, "storm": 1}


def plan(rng, mode):
    """Pick main subject -> terrain -> snow -> tod (with retries until the combo is valid)."""
    keys = [k for k in SUBJECTS if SUBJECTS[k][7] > 0]
    for _ in range(200):
        main = rng.choices(keys, [SUBJECTS[k][7] for k in keys])[0]
        where = SUBJECTS[main][4]
        terrain = rng.choices(where, [TERRAIN_W[t] for t in where])[0]
        snow_req = SUBJECTS[main][6]
        if terrain == "snowy_woods":
            snowy = True
        elif terrain in SNOWY_OK:
            snowy = snow_req == "snow" or (snow_req not in ("no_snow",) and rng.random() < 0.25)
            if snow_req == "snow_or_beach":
                snowy = True
        else:
            snowy = False
        tods = list(TOD_W)
        wts = [TOD_W[t] for t in tods]
        if mode == "night":
            wts = [{"night": 6, "dusk": 2}.get(t, 0) for t in tods]
        elif mode == "weather":
            wts = [{"storm": 3, "day": 2, "night": 2, "dusk": 1, "dawn": 1.5}.get(t, 0.5) for t in tods]
        if main in ("owl", "ufo", "xmas_tree"):
            wts = [w * (2.5 if t in NIGHTISH else 1) for w, t in zip(wts, tods)]
        tod = rng.choices(tods, wts)[0]
        if terrain == "desert" and tod == "storm":
            continue
        if not subject_ok(main, terrain, tod, snowy):
            continue
        return main, terrain, snowy, tod
    return "fox", "hills", False, "night"


def pick_extras(rng, sc, mode, max_opt=2):
    tod, snowy = sc.tod, sc.snowy
    ex = set()
    p_aur = 0.6 if mode == "night" else 0.25
    if tod == "night":
        ex.add("stars")
        if rng.random() < 0.75:
            ex.add("moon")
        if rng.random() < p_aur:
            ex.add("aurora")
        if rng.random() < (0.45 if mode == "night" else 0.2):
            ex.add("shooting")
        if rng.random() < 0.15:
            ex.add("clouds")
    elif tod == "dusk":
        if rng.random() < 0.6:
            ex.add("stars")
        if rng.random() < 0.5:
            ex.add("moon")
        if rng.random() < p_aur * 0.6:
            ex.add("aurora")
        if rng.random() < 0.3:
            ex.add("clouds")
    elif tod == "storm":
        ex.add("clouds")
        if rng.random() < 0.6:
            ex.add("lightning")
    else:
        if rng.random() < (0.85 if tod != "day" else 0.65):
            ex.add("sun")
        if rng.random() < 0.6:
            ex.add("clouds")
        if tod in ("day", "dawn") and not sc.scheme and rng.random() < (0.45 if mode == "weather" else 0.15):
            ex.add("rainbow")
    # precipitation
    if snowy and tod != "storm" and rng.random() < (0.75 if mode == "weather" else 0.45):
        ex.add("snow")
    if tod == "storm":
        ex.add("snow" if snowy else ("rain" if rng.random() < 0.8 else ""))
    ex.discard("")
    # keep the backdrop lean: cap the optional extras (more subjects -> fewer extras)
    prio = {"night": ["aurora", "shooting", "rainbow", "clouds"],
            "weather": ["rainbow", "aurora", "clouds", "shooting"]}.get(mode, ["aurora", "rainbow", "shooting", "clouds"])
    opt = [e for e in prio if e in ex]
    for e in opt[max_opt:]:
        ex.discard(e)
    if max_opt < 2 and "aurora" in ex and "moon" in ex and rng.random() < 0.5:
        ex.discard("stars")
    return ex


# ------------------------------------------------------------------ layout
def layout_ground(rng, items, stage_top, region=(40, 920), ground_y=None):
    """items: list of dict(key, h, aspect, d). Assign x, y, h without overlaps."""
    lo, hi = region
    for it in items:
        it["y"] = stage_top + 22 + it["d"] * (522 - stage_top - 22)
        it["h"] *= 0.82 + 0.3 * it["d"]
        it["w"] = it["h"] * it["aspect"]
    total = sum(it["w"] for it in items) + 30 * (len(items) - 1)
    if total > hi - lo:
        f = (hi - lo) / total
        for it in items:
            it["h"] *= f
            it["w"] *= f
        total = hi - lo
    slack = hi - lo - total
    if len(items) == 1:
        it = items[0]
        cx = rng.uniform(max(lo + it["w"] / 2, 280), min(hi - it["w"] / 2, 680))
        it["x"] = cx
    else:
        cuts = sorted(rng.random() for _ in range(len(items)))
        weights = [cuts[0]] + [cuts[i] - cuts[i - 1] for i in range(1, len(cuts))] + [1 - cuts[-1]]
        ws = sum(weights)
        x = lo
        for i, it in enumerate(items):
            x += slack * weights[i] / ws
            it["x"] = x + it["w"] / 2
            x += it["w"] + 30
    if ground_y:
        for it in items:
            it["y"] = max(it["y"], ground_y(it["x"]) + 22)
    return


# ------------------------------------------------------------------ prompt
STYLES = ["flat vector", "storybook", "flat illustration", "kawaii", "cartoon", "minimal flat", "children's book"]
OPEN = ["", "", "", "", "Draw ", "Make ", "Create ", "Illustrate ", "Paint ", "PowerPoint art of ", "Generate ",
        "Slide art: ", "I want ", "Make me "]
TOD_PHR = {"day": ["on a sunny day", "in the daytime", "under a blue sky", "on a bright day"],
           "sunset": ["at sunset", "at golden hour", "under a sunset sky"],
           "dawn": ["at dawn", "at sunrise", "in the early morning"],
           "dusk": ["at dusk", "at twilight", "in the purple dusk"],
           "night": ["at night", "on a clear night", "at nighttime"],
           "storm": ["during a storm", "under a stormy sky", "on a stormy day"]}


def _np_list(sc, subs, detailed):
    """Group duplicates ('two bunnies') and join noun phrases."""
    out, seen = [], {}
    for s in subs:
        seen.setdefault(s["key"], []).append(s)
    for key, grp in seen.items():
        if len(grp) > 1:
            out.append(f"{['', '', 'two', 'three'][len(grp)]} {grp[0]['plural']}")
        else:
            out.append(grp[0]["noun"] if detailed else grp[0]["short"])
    return out


def subject_clause(sc, subs, detailed):
    rng = sc.rng
    ground = [s for s in subs if s["place"] in ("ground", "water")]
    sky = [s for s in subs if s["place"] == "sky"]
    keys = [s["key"] for s in subs]
    dup = len(set(keys)) < len(keys)
    if len(subs) == 1:
        s = subs[0]
        n = s["noun"] if detailed or rng.random() < 0.4 else s["short"]
        return f"{n} {s['verb']}".strip()
    if dup:
        return join_list(_np_list(sc, subs, detailed))
    # animal + object relation
    if len(ground) == 2 and not sky and rng.random() < 0.55:
        a, b = ground
        if a["kind"] != "animal" and b["kind"] == "animal":
            a, b = b, a
        if a["kind"] == "animal" and a["place"] == "ground" and b["place"] == "ground" and "perched" not in a["verb"]:
            na = a["noun"] if detailed else a["short"]
            nb = b["noun"] if detailed else b["short"]
            rel = rng.choice(["next to", "beside", "near"]) if b["key"] not in ("camp", "campfire") else \
                rng.choice(["by", "next to", "beside"])
            return f"{na} {a['verb']} {rel} {nb}"
    if sky and ground and (sky[0].get("target") or rng.random() < 0.7):
        g = join_list(_np_list(sc, ground, detailed))
        sk = sky[0]
        return f"{g}{rng.choice([', with', ' with', ' and'])} {sk['noun'] if detailed else sk['short']} {sk['verb']}"
    return join_list(_np_list(sc, subs, detailed))


COLOUR_WORDS = r"\b(green|orange|red|colourful|teal|violet|pink|purple|golden|blue|and)\b"


def decolor(ph):
    """Drop colour adjectives from a backdrop phrase (the colour scheme repaints it)."""
    head, sep, tail = ph.rpartition(" ")
    out = re.sub(COLOUR_WORDS, "", head)
    out = re.sub(r"\s+", " ", out + sep + tail).strip()
    out = re.sub(r"^(a|an) ", lambda m: article(out.split(" ", 1)[1]) + " " if " " in out else m.group(0), out)
    return out


def build_prompt(sc, subs):
    rng = sc.rng
    if sc.scheme:
        sc.sky_feats = [decolor(f) for f in sc.sky_feats]
        sc.features = [decolor(f) for f in sc.features]
    detailed = rng.random() < 0.5
    subj = subject_clause(sc, subs, detailed)
    loc = terrain_words(sc)
    if sc.terrain == "sea" and any(s["key"] == "lighthouse" for s in subs):
        loc = ""
    if sc.terrain == "beach" and any(s["place"] == "water" for s in subs):
        loc = rng.choice(["by the seashore", "near a sandy beach", "off a sandy beach", "by the beach"])
    tods = TOD_PHR[sc.tod]
    if sc.weather or not any("star" in f or "moon" in f for f in sc.sky_feats):
        tods = [t for t in tods if "clear" not in t]
    tod = rng.choice(tods)
    sky = list(sc.sky_feats)
    weather = list(sc.weather)
    feats = list(sc.features)
    scheme = rng.choice(SCHEMES[sc.scheme][1]) if sc.scheme else None
    # "under the northern lights" style lead feature (implies the time of day)
    lead = None
    for kw in ("northern lights", "aurora", "rainbow", "shooting star", "full moon", "crescent moon", "starry sky"):
        for f in sky:
            if kw in f:
                lead = f
                break
        if lead:
            break
    style = rng.choice(STYLES) if rng.random() < 0.35 else None
    r = rng.random()
    if r < 0.3:      # short
        parts = [subj]
        if lead and rng.random() < 0.6:
            parts.append(("under " if "rainbow" not in lead else "beneath ") + lead)
            if rng.random() < 0.5 and loc:
                parts.append(loc)
        else:
            if loc:
                parts.append(loc)
            parts.append(tod)
        if weather and (sc.mode == "weather" or rng.random() < 0.7):
            w = weather[0]
            parts.append(("in the " + w) if w in ("rain", "falling snow", "pouring rain", "falling rain")
                         else ("with " + w))
        p = " ".join(parts)
    elif r < 0.75:   # medium
        p = f"{subj} {loc} {tod}".replace("  ", " ")
        extras = list(sky)
        rng.shuffle(extras)
        extras = weather + (extras[:rng.randint(1, 3)] if extras else [])
        if feats and rng.random() < 0.4:
            extras.append(rng.choice(feats))
        if extras:
            p += rng.choice([", with ", " with ", ", featuring "]) + join_list(extras)
    else:            # long, detailed
        p = f"{subj} {loc} {tod}".replace("  ", " ")
        sent = []
        if sky:
            sent.append(rng.choice(["Above: ", "In the sky: ", "Overhead: ", "Sky: "]) + join_list(sky))
        rest = weather + feats
        if rest:
            sent.append(rng.choice(["Add ", "Include ", "Also ", "Details: "]) + join_list(rest))
        if sent:
            p += ". " + ". ".join(sent)
    p = p.strip().rstrip(",")
    if scheme:
        p += (", " if rng.random() < 0.6 else " ") + scheme if not p.endswith(".") else " " + scheme
    opener = rng.choice(OPEN)
    if style:
        if rng.random() < 0.5 or p.endswith("."):
            p = rng.choice([f"{style} illustration: ", f"{style} style, ", f"{style} art of "]) + p
            opener = ""
        else:
            p += f", {style} style"
    p = opener + p
    p = p[0].upper() + p[1:] if (rng.random() < 0.8 or opener) else p[0].lower() + p[1:]
    if rng.random() < 0.3 and not p.endswith("."):
        p += "."
    return re.sub(r"\s+", " ", p).replace(" ,", ",").replace("..", ".")


def layout_items(sc, items):
    rng = sc.rng
    g_items = [it for it in items if it["place"] == "ground"]
    crowd = {0: 1.0, 1: 1.0, 2: 0.86, 3: 0.76}[len(g_items)]
    for it in items:
        it["h"] = it["h0"] * crowd
        it.pop("target_item", None)
    if g_items:
        if sc.stage_top is None:     # open sea: only the lighthouse stands on its cliff
            for it in g_items:
                it["x"] = 480 + rng.choice([-1, 1]) * rng.uniform(250, 330)
                it["y"] = rng.uniform(330, 360)
                it["w"] = 400      # lighthouse + its cliff
        else:
            region = (40, 920)
            if getattr(sc, "palm_x", None) is not None or getattr(sc, "cactus_x", None) is not None:
                px = sc.palm_x if getattr(sc, "palm_x", None) is not None else sc.cactus_x
                region = (150, 920) if px < 480 else (40, 810)
            layout_ground(rng, g_items, sc.stage_top, region, sc.ground_y)
    placed = [(it["x"], it["w"] / 2 + 10, it["y"] - it["h"]) for it in g_items if "x" in it and "w" in it]

    def free_x(lo, hi, half_w, bottom):
        """Random x in [lo, hi] whose span avoids already placed items that reach above `bottom`."""
        cands = [lo + (hi - lo) * k / 12 for k in range(13)]
        rng.shuffle(cands)
        best, bscore = cands[0], -1e9
        for x in cands:
            score = min([abs(x - px) - hw - half_w for px, hw, ptop in placed if ptop < bottom] or [999])
            if score >= 0:
                return x
            if score > bscore:
                best, bscore = x, score
        return best

    for it in [it for it in items if it["place"] == "water"]:
        top, bot = sc.water
        it["y"] = rng.uniform(top + 0.45 * (bot - top), bot - 5) if it["key"] == "sailboat" else \
            rng.uniform(top + 0.55 * (bot - top), bot - 10)
        if it["key"] == "whale":
            it["h"] = min(it["h"], (bot - top) * 0.95)
        else:
            it["h"] = min(it["h"], (it["y"] - top + 40) * 0.95)
        hw = it["h"] * it["aspect"] / 2
        it["x"] = free_x(120 + hw * 0.6, 840 - hw * 0.6, hw, it["y"] + 20)
        placed.append((it["x"], hw, it["y"] - it["h"]))
    for it in [it for it in items if it["place"] == "sky"]:
        bx = sc.body[0] if sc.body else 480 + sc.body_side * 300
        side = -1 if bx > 480 else 1
        it["y"] = rng.uniform(250, 300) if it["key"] != "ufo" else rng.uniform(190, 230)
        hw = it["h"] * it["aspect"] / 2
        lo, hi = (480 + 100, 800) if side > 0 else (160, 380)
        it["x"] = free_x(lo, hi, hw, it["y"] + (it["h"] if it["key"] == "ufo" else 0))
        if it["key"] == "ufo":
            animals = [g for g in g_items if g["kind"] == "animal"]
            if animals and rng.random() < 0.5:      # beam down onto a ground animal
                tgt = rng.choice(animals)
                it["x"] = tgt["x"]
                it["target_item"] = tgt


def draw_items(sc, items, base_len, reserve):
    used = 0
    drawn = []
    for idx, it in enumerate(items):
        it.pop("info", None)
        sub = Canvas()
        real, sc.c = sc.c, sub
        if it["key"] == "ufo":
            tgt = it.get("target_item")
            if tgt:
                beam_to = tgt["y"] - 4
            elif sc.stage_top:
                beam_to = sc.stage_top + 30
            else:
                beam_to = sc.water[0] + 60
            info = d_ufo(sc, it["x"], it["y"], it["h"], beam_to=beam_to)
        elif it["key"] in FRAMED:
            # object drawn at a canonical size in its own local frame -> one `group` block
            with sub.frame(it["x"], it["y"], it["h"] / H0):
                info = SUBJECTS[it["key"]][0](sc, 0, 0, H0)
        else:
            info = SUBJECTS[it["key"]][0](sc, it["x"], it["y"], it["h"])
        sc.c = real
        sub.close_group()
        cost = len(sub.dsl()) + 1
        if idx > 0 and (base_len + used + cost + reserve > TARGET_CHARS
                        or base_len + used + cost > MAX_CHARS - reserve - 60):
            continue
        used += cost
        info.update(key=it["key"], place=it["place"], kind=it["kind"])
        it["info"], it["lines"] = info, sub.lines
        drawn.append(it)
    return drawn


# objects that are affine in (x, y, h): drawn at height H0 inside a local frame.
# (animals already group themselves via Rig; lighthouse/ufo reach absolute slide positions)
FRAMED = {"cabin", "camp", "campfire", "sailboat", "windmill", "balloon", "rocket", "snowman", "pumpkin",
          "xmas_tree", "lone_tree"}
H0 = 100


# ------------------------------------------------------------------ main builder
def build(rng, mode="scene"):
    sc = Scene(rng)
    main, terrain, snowy, tod = plan(rng, mode)
    sc.terrain, sc.snowy, sc.tod = terrain, snowy, tod
    sc.autumn = terrain in ("forest", "hills", "meadow") and not snowy and rng.random() < 0.3
    sc.mode = mode
    sc.horizon_y = rng.uniform(285, 320) if terrain in ("sea", "beach") else 380
    sc.scheme = None
    if mode == "palette" or (mode != "palette" and rng.random() < 0.12):
        names = [n for n in SCHEMES if not (n == "pastel" and tod in ("night", "dusk", "storm"))]
        sc.scheme = rng.choice(names)
        sc.autumn = False
    n = rng.choices([1, 2, 3], [0.45, 0.42, 0.13])[0]
    sc.lean = n > 1
    ex = pick_extras(rng, sc, mode, max_opt=1)
    if mode == "weather" and not ({"snow", "rain", "lightning", "rainbow"} & ex):
        if snowy:
            ex.add("snow")
        elif tod in ("day", "dawn") and not sc.scheme and rng.random() < 0.6:
            ex.add("rainbow")
        elif tod in NIGHTISH:
            ex |= {"rain", "clouds"}
            ex -= {"sun", "stars", "moon", "aurora", "shooting"}
        elif not subject_ok(main, terrain, "storm", snowy):
            sc.scheme = None
            ex.add("rainbow")
        else:     # daytime rain -> overcast storm sky
            sc.tod = tod = "storm"
            if sc.scheme == "pastel":
                sc.scheme = "sepia"
            ex = {"rain", "clouds"} | ({"lightning"} if rng.random() < 0.4 else set())

    # ---- companions (chosen before drawing so the backdrop can stay lean)
    subs = [main]
    cands = [k for k in SUBJECTS if k != main and subject_ok(k, terrain, tod, snowy)]
    if "campfire" in cands and "camp" in subs + cands and main == "camp":
        cands.remove("campfire")
    for _ in range(n - 1):
        opts = [k for k in cands if k not in subs or k in ("bunny", "penguin", "bird")]
        # one sky object at most, one water animal at most, keep animals <= 2
        if any(SUBJECTS[k][1] == "sky" for k in subs):
            opts = [k for k in opts if SUBJECTS[k][1] != "sky"]
        if sum(SUBJECTS[k][8] == "animal" for k in subs) >= 2:
            opts = [k for k in opts if SUBJECTS[k][8] != "animal"]
        if "camp" in subs:
            opts = [k for k in opts if k != "campfire"]
        if not opts:
            break
        wts = [max(SUBJECTS[k][7], 0.8 if k == "campfire" else 0) for k in opts]
        k = rng.choices(opts, wts)[0]
        subs.append(k)

    # ---- backdrop
    draw_sky(sc, ex)
    TERRAINS[terrain](sc)
    terrain_props(sc)
    if "lightning" in ex:
        bolt(sc.c, rng, sc.bolt_x, rng.uniform(70, 100), rng.uniform(130, 165))
    fn = scheme_fn(sc.scheme) if sc.scheme else None
    sc.fn = fn
    if fn:
        recolor(sc.c.lines, 0, len(sc.c.lines), fn)

    # ---- subjects: lay out, draw each into its own canvas (cost known), drop what does not fit
    items = []
    for i, k in enumerate(subs):
        d, place, h, aspect, *_rest = SUBJECTS[k]
        it = dict(key=k, place=place, h0=h * rng.uniform(0.92, 1.08), aspect=aspect, kind=SUBJECTS[k][8])
        n_ground = sum(SUBJECTS[q][1] == "ground" for q in subs)
        if k in BIG_OBJECTS and n_ground > 1:
            it["d"] = rng.uniform(0.0, 0.3)
        elif SUBJECTS[k][8] == "animal":
            it["d"] = rng.uniform(0.55, 1.0) if i == 0 else rng.uniform(0.4, 0.95)
        else:
            it["d"] = rng.uniform(0.3, 0.8)
        items.append(it)
    base_len = len(sc.c.dsl())
    reserve = 190 if "snow" in ex else (230 if "rain" in ex else 0)
    for attempt in range(2):
        layout_items(sc, items)
        drawn = draw_items(sc, items, base_len, reserve)
        if len(drawn) == len(items):
            break
        items = drawn       # re-layout the survivors so nothing sits in an empty corner
    water = sorted([i for i in drawn if i["place"] == "water"], key=lambda i: i["y"])
    rest = sorted([i for i in drawn if i["place"] == "sky"], key=lambda i: i["y"]) + \
        sorted([i for i in drawn if i["place"] == "ground"], key=lambda i: i["y"])
    wl = [ln for it in water for ln in it["lines"]]
    if sc.stage_idx is not None and wl:
        sc.c.lines[sc.stage_idx:sc.stage_idx] = wl
    else:
        sc.c.lines.extend(wl)
    for it in rest:
        sc.c.lines.extend(it["lines"])
    subs_info = []
    for it in drawn:
        info = it["info"]
        tgt = it.get("target_item")
        if it["key"] == "ufo" and tgt and tgt in drawn:
            info["target"] = True
            info["verb"] = f"beaming light down on the {tgt['info']['short'].split(' ', 1)[1]}"
        subs_info.append(info)

    # ---- weather in front
    wx_start = len(sc.c.lines)
    if "snow" in ex:
        snow_flakes(sc.c, rng, rng.randint(9, 12))
        sc.weather.append(rng.choice(["falling snow", "snowflakes", "gently falling snow"]))
    if "rain" in ex:
        rain(sc.c, rng, rng.randint(10, 13))
        sc.weather.append(rng.choice(["rain", "pouring rain", "falling rain"]))
    if fn:
        recolor(sc.c.lines, wx_start, len(sc.c.lines), fn)
    return build_prompt(sc, subs_info), sc.c.dsl()


def guarded(mode):
    def gen(rng):
        best = None
        for _ in range(6):
            p, d = build(rng, mode)
            if len(d) <= MAX_CHARS:
                return p, d
            if best is None or len(d) < len(best[1]):
                best = (p, d)
        return best
    return gen


register("compose_scene", weight=2.4)(guarded("scene"))
register("compose_night_sky", weight=1.4)(guarded("night"))
register("compose_weather", weight=1.1)(guarded("weather"))
register("compose_palette", weight=1.1)(guarded("palette"))
