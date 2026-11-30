"""Cute animals / characters: flat-vector critters in simple settings.

Every animal is drawn by a ``draw_*`` function in a local coordinate frame
(origin = bottom centre where the animal touches the ground, +y down, units
are canvas points at scale 1). A ``Rig`` maps that frame onto the canvas with
a translation, a uniform scale and an optional horizontal mirror, so the same
character can be placed, resized and flipped freely.
"""
from __future__ import annotations

import math
import re
from contextlib import contextmanager

from .common import _PREC, _n
from .common import (A, Canvas, P, article, darken, join_list, lighten, lin, make_prompt,
                     mix, rad, register, smooth_path)

INK = "#2b2b3a"
BLUSH = "#ff8fa3"
WHITE = "#ffffff"


# ------------------------------------------------------------------ rig
GROUPS = [True]  # emit characters as DSL `group X Y S [flip=h]` blocks in local coordinates


class Rig:
    """Local frame -> canvas. u,v local coords; (x, y) anchor; s scale; m mirror.

    With GROUPS on (default) the parts are written in local coordinates inside a
    `group` block, so a character's lines are the same wherever it is placed and
    the compiler (and PowerPoint, as a grpSp) handles the transform. With GROUPS
    off they are flattened to absolute slide coordinates (the original format).
    """

    def __init__(self, c, x, y, s, m=False):
        self.c, self.x, self.y, self.s, self.m = c, x, y, s, m
        self.local = GROUPS[0]

    def X(self, u):
        return u if self.local else self.x + (-u if self.m else u) * self.s

    def Y(self, v):
        return v if self.local else self.y + v * self.s

    @contextmanager
    def _emit(self):
        if not self.local:
            yield
            return
        sc = f"{self.s:.2f}".rstrip("0").rstrip(".")
        self.c.open_group(self, f"group {_n(self.x)} {_n(self.y)} {sc}" + (" flip=h" if self.m else ""))
        old, self.c._in_rig = _PREC[0], True
        _PREC[0] = 0.5
        try:
            yield
        finally:
            self.c._in_rig, _PREC[0] = False, old

    def _kw(self, kw):
        if self.local:  # compiler scales widths/effects and mirrors rotations
            if "sw" in kw:
                kw["sw"] = max(0.5, round(kw["sw"] * 2) / 2)
            return kw
        if "sw" in kw:
            kw["sw"] = max(1, int(round(kw["sw"] * self.s)))
        if self.m and kw.get("rot"):
            kw["rot"] = -kw["rot"]
        if "soft" in kw:
            kw["soft"] = max(1, kw["soft"] * self.s)
        if "glow" in kw:
            kw["glow"] = (max(1, kw["glow"][0] * self.s), kw["glow"][1])
        return kw

    def _len(self, v):
        return v if self.local else v * self.s

    def ell(self, u, v, rx, ry=None, **kw):
        ry = rx if ry is None else ry
        with self._emit():
            self.c.ell(self.X(u), self.Y(v), self._len(rx), self._len(ry), **self._kw(kw))

    def sh(self, preset, u, v, w, h, **kw):
        kw = self._kw(kw)
        if self.m and not self.local and preset in ("moon", "tear", "pie", "chord", "rtri", "blkarc"):
            f = kw.get("flip") or ""
            kw["flip"] = (f.replace("h", "") if "h" in f else "h" + f) or None
        with self._emit():
            self.c.shape_c(preset, self.X(u), self.Y(v), self._len(w), self._len(h), **kw)

    def poly(self, pts, **kw):
        with self._emit():
            self.c.poly([(self.X(u), self.Y(v)) for u, v in pts], **self._kw(kw))

    def line(self, u1, v1, u2, v2, color=INK, width=2):
        w = max(0.5, round(width * 2) / 2) if self.local else max(1, int(round(width * self.s)))
        with self._emit():
            self.c.line(self.X(u1), self.Y(v1), self.X(u2), self.Y(v2), color=color, width=w)

    def path(self, d, **kw):
        """d: path string in local coords, e.g. 'M -10 0 Q 0 8 10 0'."""
        with self._emit():
            out, nums = [], []
            for t in re.findall(r"[MLCQZ]|-?\d+(?:\.\d+)?", d):
                if t.isalpha():
                    out.append(t)
                else:
                    nums.append(float(t))
                    if len(nums) == 2:
                        out.append(P(self.X(nums[0]), self.Y(nums[1])))
                        nums = []
            self.c.path(" ".join(out), **self._kw(kw))

    def smooth(self, pts, closed=True, **kw):
        with self._emit():
            tp = [(self.X(u), self.Y(v)) for u, v in pts]
            self.c.path(smooth_path(tp, closed=closed), **self._kw(kw))

    def arc(self, u, v, w, bend, color=INK, width=3):
        """Open stroke curve from (u-w, v) to (u+w, v) bulging by `bend` (+ = down)."""
        self.path(f"M {u - w} {v} Q {u} {v + 2 * bend} {u + w} {v}", fill="none",
                  stroke=color, sw=width)


# ------------------------------------------------------------------ face parts
def eye(r, u, v, size, style="open", iris=None, ink=INK, slit=False, line=None):
    """Big friendly eye. style: open | happy | sleep. `line` colours closed eyes."""
    if style == "happy":
        r.arc(u, v + size * 0.3, size * 0.95, -size * 0.75, color=line or ink, width=size * 0.42)
        return
    if style == "sleep":
        r.arc(u, v, size * 0.95, size * 0.55, color=line or ink, width=size * 0.38)
        return
    if iris:
        r.ell(u, v, size * 0.9, size, fill=iris)
        if slit:
            r.ell(u, v, size * 0.32, size * 0.8, fill=ink)
        else:
            r.ell(u, v + size * 0.1, size * 0.55, size * 0.62, fill=ink)
    else:
        r.ell(u, v, size * 0.85, size, fill=ink)
    r.ell(u + size * 0.3, v - size * 0.38, size * 0.34, fill=WHITE)
    if size * r.s > 20:
        r.ell(u - size * 0.3, v + size * 0.4, size * 0.15, fill=A(WHITE, 85))


def eyes(r, dx, v, size, style="open", iris=None, ink=INK, slit=False, line=None):
    if style == "wink":
        eye(r, -dx, v, size, "open", iris, ink, slit)
        eye(r, dx, v, size, "happy", iris, ink, line=line)
        return
    for u in (-dx, dx):
        eye(r, u, v, size, style, iris, ink, slit, line)


def blush(r, dx, v, rx, ry, color=BLUSH, op=55):
    for u in (-dx, dx):
        r.ell(u, v, rx, ry, fill=A(color, op))


def cat_mouth(r, v, w, color=INK, width=2.5):
    r.path(f"M {-w} {v} Q {-w / 2} {v + w * 0.8} 0 {v - w * 0.1} Q {w / 2} {v + w * 0.8} {w} {v}",
           fill="none", stroke=color, sw=width)


# ------------------------------------------------------------------ settings
TODS = {
    "day": dict(sky=["#74c6f2", "#dff4ff"], tint=None, words=["on a sunny day", "under a blue sky",
                                                              "on a bright day", "in the daytime"]),
    "morning": dict(sky=["#9ad2f2", "#ffe6cf"], tint=None, words=["in the morning", "at dawn",
                                                                  "on a soft morning"]),
    "sunset": dict(sky=["#6a4c93", "#f08a7e", "#ffd38a"], tint=("#ff7f50", 0.18),
                   words=["at sunset", "at golden hour", "under a sunset sky"]),
    "night": dict(sky=["#10173a", "#2f3c7e"], tint=("#141c48", 0.55),
                  words=["at night", "under the stars", "on a starry night", "at nighttime"]),
}


SNOW = {"day": ("#ffffff", "#d6eaf7"), "morning": ("#fffaf4", "#e6eef8"), "sunset": ("#ffeae2", "#f2cfd0"),
        "night": ("#c3cff0", "#93a4d6")}


def snow_fill(tod):
    return lin(90, *SNOW[tod])


def tint(col, tod):
    t = TODS[tod]["tint"]
    return mix(col, t[0], t[1]) if t else col


def sky(c, tod, top=None):
    cols = TODS[tod]["sky"]
    if len(cols) == 3:
        c.bg(lin(90, cols[0], (cols[1], 60), cols[2]))
    else:
        c.bg(lin(90, *cols))


def sun(c, x, y, r, tod):
    if tod == "sunset":
        c.circle(x, y, r, fill=lin(90, "#ffe9a8", "#ff9a6b"), glow=(r * 0.6, A("#ffb38a", 50)))
    else:
        c.circle(x, y, r, fill="#fff3b5", glow=(r * 0.5, A("#fff3b5", 55)))


def moon(c, rng, x, y, r, crescent=None):
    crescent = rng.random() < 0.5 if crescent is None else crescent
    if crescent:
        c.shape_c("moon", x, y, r * 1.1, r * 2, fill="#fff4cf", rot=rng.choice([-25, -15, 20, 30]),
                  adj=rng.choice([30, 40]), glow=(r * 0.5, A("#fff4cf", 40)))
    else:
        c.circle(x, y, r, fill=rad("#fffbe6", "#ffe9a8"), glow=(r * 0.6, A("#fff4cf", 40)))
    return "a crescent moon" if crescent else "a full moon"


def stars(c, rng, n, y1=300, avoid=None):
    for _ in range(n):
        for _try in range(10):
            x, y = rng.uniform(20, 940), rng.uniform(15, y1)
            if not avoid or math.hypot(x - avoid[0], y - avoid[1]) > avoid[2]:
                break
        s = rng.uniform(7, 16)
        if rng.random() < 0.55:
            c.shape_c("star4", x, y, s, s, fill="#fff6d0", adj=18)
        else:
            c.circle(x, y, s * 0.18, fill=A("#ffffff", rng.randint(60, 95)))


def clouds(c, rng, n, tod, y0=40, y1=180):
    col = {"day": "#ffffff", "morning": "#fff8f0", "sunset": "#ffd6c9", "night": "#5b6aa8"}[tod]
    xs = sorted(rng.uniform(40, 920) for _ in range(n))
    for x in xs:
        w = rng.uniform(110, 190)
        c.shape_c("cloud", x, rng.uniform(y0, y1), w, w * 0.5, fill=A(col, rng.randint(70, 90)))


def hills(c, rng, tod, y, base="#8fd16a", n=2):
    """Layered rolling hills as huge ellipses (cheap and smooth)."""
    for i in range(n):
        col = tint(lighten(base, 0.18 * (n - 1 - i)) if i < n - 1 else base, tod)
        cx = rng.uniform(150, 810)
        c.ell(cx, y + 30 * i + 260, rng.uniform(560, 760), 290 - 10 * i, fill=col)


def grass_ground(c, rng, tod, y, base="#8fd16a"):
    far = tint(lighten(base, 0.25), tod)
    c.ell(rng.uniform(100, 400), y + 210, 520, 250, fill=far)
    c.ell(rng.uniform(560, 860), y + 220, 520, 250, fill=far)
    c.rect(-10, y + 40, 980, 520 - y, fill=tint(base, tod))
    c.ell(480, y + 40, 640, 36, fill=tint(base, tod))


def shadow(c, x, y, w, op=22):
    c.ell(x, y, w, w * 0.16, fill=A("#1a1a2e", op))


def flower(c, x, y, s, col):
    c.shape_c("star6", x, y, 22 * s, 22 * s, fill=col, adj=38)
    c.circle(x, y, 4 * s, fill="#ffd34d")


def snowfall(c, rng, n, y1=540, op=85):
    for _ in range(n):
        c.circle(rng.uniform(0, 960), rng.uniform(0, y1), rng.uniform(2, 5), fill=A(WHITE, op))


# ------------------------------------------------------------------ accessories
SCARVES = [("#e63946", "red"), ("#2a9d8f", "teal"), ("#f4a261", "orange"), ("#ffd166", "yellow"),
           ("#6a8eea", "blue"), ("#c77dff", "purple"), ("#ff8fab", "pink"), ("#6ab04c", "green")]


def pick_scarf(rng, fur):
    """Accessory colour that contrasts with the fur (skip near hues)."""
    from .common import to_rgb
    import colorsys
    fh, fl, fs = colorsys.rgb_to_hls(*to_rgb(fur))
    ok = []
    for col, name in SCARVES:
        h, l, s_ = colorsys.rgb_to_hls(*to_rgb(col))
        dh = min(abs(h - fh), 1 - abs(h - fh)) * 360
        if fs < 0.25 or dh > 40:
            ok.append((col, name))
    return rng.choice(ok or SCARVES)


def scarf(r, v, w, col, side=1):
    r.sh("rrect", side * w * 0.35, v + 22, w * 0.3, 40, fill=darken(col, 0.08), adj=40, rot=-side * 8)
    r.sh("rrect", 0, v, w, 20, fill=col, adj=50)
    r.line(-w * 0.25, v - 6, -w * 0.25, v + 6, color=A(WHITE, 60), width=4)
    r.line(w * 0.2, v - 6, w * 0.2, v + 6, color=A(WHITE, 60), width=4)


def beanie(r, v, w, col):
    """Knitted hat whose brim sits at local y=v on a head of half-width w."""
    r.sh("chord", 0, v + w * 0.15, w * 1.9, w * 1.5, fill=col, adj=[180, 0])
    r.sh("rrect", 0, v + w * 0.12, w * 1.95, w * 0.32, fill=darken(col, 0.12), adj=50)
    r.ell(0, v - w * 0.62, w * 0.22, fill=lighten(col, 0.7))


def party_hat(r, u, v, h, col):
    r.sh("tri", u, v - h / 2, h * 0.7, h, fill=lin(0, col, lighten(col, 0.3)), rot=-8)
    r.ell(u - h * 0.07, v - h, h * 0.13, fill="#ffd166")


def bow(r, u, v, w, col):
    r.sh("tri", u - w * 0.28, v, w * 0.6, w * 0.55, fill=col, rot=90)
    r.sh("tri", u + w * 0.28, v, w * 0.6, w * 0.55, fill=col, rot=-90)
    r.ell(u, v, w * 0.13, fill=darken(col, 0.15))


def collar(r, v, w, col):
    r.sh("rrect", 0, v, w, 10, fill=col, adj=50)
    r.ell(0, v + 9, 7, fill="#ffd34d")


# ------------------------------------------------------------------ cat
CAT_COATS = [
    dict(word="ginger", main="#f4a259", belly="#fff1e0", stripe="#de7b30", inner="#ffb6b0"),
    dict(word="orange tabby", main="#f6b26b", belly="#fff4e6", stripe="#e08a3c", inner="#ffb6b0"),
    dict(word="grey", main="#a3adba", belly="#eef1f5", stripe="#848f9e", inner="#ffc2c7"),
    dict(word="black", main="#34333f", belly="#34333f", inner="#8a6a7c", iris="#f7d046"),
    dict(word="white", main="#fbf7f2", belly="#ffffff", inner="#ffc6cf", iris="#79c6e8"),
    dict(word="tuxedo", main="#34333f", belly="#ffffff", inner="#8a6a7c", iris="#9be07a", muzzle=True),
    dict(word="cream", main="#f2ddb8", belly="#fff8ec", inner="#ffbfb8"),
    dict(word="brown tabby", main="#b98a64", belly="#f5e6d6", stripe="#8a5c3c", inner="#ffbfb8"),
]


def draw_cat(r, coat, face="open", acc=None, acc_col=None, tail=True):
    """Sitting cat, front view, ~215 tall at scale 1."""
    m, b = coat["main"], coat["belly"]
    if tail:
        r.path("M 36 -12 C 100 -14 104 -70 78 -98", fill="none", stroke=m, sw=17)
    r.ell(0, -62, 54, 62, fill=m)
    if b != m:
        r.ell(0, -52, 32, 44, fill=b)
    # feet
    r.ell(-22, -7, 19, 11, fill=lighten(m, 0.12) if b == m else b)
    r.ell(22, -7, 19, 11, fill=lighten(m, 0.12) if b == m else b)
    # ears (behind head)
    for s in (-1, 1):
        r.sh("tri", s * 44, -186, 46, 50, fill=m, rot=s * 18)
        r.sh("tri", s * 43, -181, 24, 28, fill=coat["inner"], rot=s * 18)
    r.ell(0, -140, 70, 57, fill=m)
    if coat.get("stripe"):
        for du, h in ((-14, 18), (0, 22), (14, 18)):
            r.sh("rrect", du, -186, 7, h, fill=coat["stripe"], adj=50)
    if coat.get("muzzle"):
        r.ell(0, -118, 30, 22, fill=b)
    lite = "#f3e9dc" if m == "#34333f" else INK
    eyes(r, 27, -142, 12, face, coat.get("iris"), line=lite,
         slit=bool(coat.get("iris")) and face == "open")
    blush(r, 46, -121, 12, 7)
    r.sh("tri", 0, -125, 13, 9, fill="#ff8a8a", flip="v")
    mouth_col = "#b8b8c8" if m == "#34333f" and not coat.get("muzzle") else INK
    cat_mouth(r, -117, 9, mouth_col)
    if acc == "scarf":
        scarf(r, -82, 104, acc_col)
    elif acc == "collar":
        collar(r, -83, 74, acc_col)
    elif acc == "bow":
        bow(r, 46, -186, 40, acc_col)
    elif acc == "hat":
        party_hat(r, -8, -192, 62, acc_col)


ACC_WORDS = {"scarf": "a cosy {c} scarf", "collar": "a {c} collar with a bell", "bow": "a {c} bow",
             "hat": "a {c} party hat", "beanie": "a {c} knitted beanie"}


def acc_phrase(acc, cname):
    if not acc:
        return None
    p = ACC_WORDS[acc].format(c=cname)
    return article(p[2:]) + p[1:]


def fix_plural(p):
    """make_prompt adds 'a' before every subject; drop it before counts."""
    p = re.sub(r"\b([Aa])n? ((?:flat vector|kawaii|cartoon|storybook|pastel|dreamy) )?(two|three|four|several)\b",
               lambda m: (m.group(3)[0].upper() if m.group(1) == "A" else m.group(3)[0]) + m.group(3)[1:]
               + (" " + m.group(2).strip() if m.group(2) else ""), p)
    return p


def indoor(c, rng):
    """Cosy room: wall, window with sky, floor. Returns (tod, floor_y, words)."""
    tod = rng.choice(["day", "sunset", "night"])
    wall = rng.choice(["#f6e6d8", "#e7eef7", "#f3e1e6", "#e6f0e4", "#f7efd9"])
    c.bg(wall)
    wx = rng.choice([150, 250, 710, 810])
    sky_cols = TODS[tod]["sky"]
    c.rect(wx - 95, 70, 190, 220, fill="#ffffff")
    c.rect(wx - 85, 80, 170, 200, fill=lin(90, sky_cols[0], sky_cols[-1]))
    if tod == "night":
        c.shape_c("moon", wx + 35, 130, 22, 40, fill="#fff4cf", rot=-20, adj=35,
                  glow=(10, A("#fff4cf", 40)))
        for sx, sy in ((wx - 50, 110), (wx + 40, 230)):
            c.shape_c("star4", sx, sy, 10, 10, fill="#fff6d0", adj=18)
    else:
        sun(c, wx + 30, 150 if tod == "day" else 240, 24, tod)
        c.shape_c("cloud", wx - 30, 120, 70, 34, fill=A(WHITE, 85))
    c.rect(wx - 3, 80, 6, 200, fill="#ffffff")
    c.rect(wx - 85, 177, 170, 6, fill="#ffffff")
    c.rect(wx - 105, 284, 210, 14, fill="#e9dccb")
    fy = 430
    c.rect(-10, fy - 20, 980, 160, fill=darken(wall, 0.12))
    c.rect(-10, fy - 22, 980, 6, fill=darken(wall, 0.2))
    words = {"day": "in a sunny room", "sunset": "by a window at sunset",
             "night": "by a window at night"}[tod]
    return tod, fy, words


@register("animal_cat", weight=1.2)
def gen_cat(rng):
    c = Canvas()
    n = rng.choices([1, 2], [0.78, 0.22])[0]
    setting = rng.choice(["indoor", "garden", "garden"])
    coats = rng.sample(CAT_COATS, n)
    details = []
    if setting == "indoor":
        tod, gy, where = indoor(c, rng)
        rug = rng.choice(["#e07a5f", "#81b29a", "#f2cc8f", "#a5a5e0"])
        c.ell(480, gy + 50, 300, 42, fill=rug)
        if n == 1:
            c.ell(480, gy + 50, 260, 32, fill=A(lighten(rug, 0.3), 80))
        details.append("a round rug")
    else:
        tod = rng.choice(["day", "day", "morning", "sunset", "night"])
        sky(c, tod)
        gy = rng.randint(420, 450)
        if tod == "night":
            details.append(moon(c, rng, rng.choice([150, 800]), 100, 40))
            stars(c, rng, 5 if n < 2 else 3, 260)
        else:
            sun(c, rng.choice([130, 820]), 110 if tod != "sunset" else 300, 42, tod)
            clouds(c, rng, 2 if n < 2 else 1, tod)
        grass_ground(c, rng, tod, gy - 40)
        if n < 2:
            fc = rng.choice(["#ff8fab", "#ffffff", "#ffd166", "#c77dff"])
            for x in rng.sample([60, 140, 230, 720, 820, 900], 3):
                flower(c, x, gy + rng.randint(10, 60), rng.uniform(0.8, 1.1), tint(fc, tod))
            details.append("little flowers")
        where = rng.choice(["in a garden", "on the grass", "in a meadow"])
        where += " " + rng.choice(TODS[tod]["words"])
    s = {1: rng.uniform(1.15, 1.4), 2: rng.uniform(0.95, 1.1), 3: rng.uniform(0.8, 0.9)}[n]
    xs = {1: [rng.randint(400, 560)], 2: [340, 620], 3: [230, 480, 730]}[n]
    descs = []
    for i, (x, coat) in enumerate(zip(xs, coats)):
        ss = s * (rng.uniform(0.8, 0.9) if n > 1 and i == 1 and rng.random() < 0.4 else 1)
        y = gy + 40 + rng.randint(-5, 10)
        shadow(c, x, y - 4, 75 * ss)
        face = rng.choices(["open", "happy", "wink"], [0.65, 0.25, 0.1])[0]
        acc = rng.choice([None, None, "scarf", "collar", "bow", "hat"]) if n == 1 else None
        ac = pick_scarf(rng, coat["main"])
        draw_cat(Rig(c, x, y, ss, m=(x > 480) if n > 1 else rng.random() < 0.5), coat, face, acc, ac[0])
        d = f"{article(coat['word'])} {coat['word']} cat"
        if acc:
            d += " wearing " + acc_phrase(acc, ac[1])
        descs.append(d)
    if n == 1:
        subj = descs[0].split(" ", 1)[1] + " sitting " + where
        short = f"a cute {coats[0]['word']} cat"
    else:
        subj = f"{['', '', 'two', 'three'][n]} cute cats sitting {where}"
        details = [join_list(descs)] + details
        short = f"{['', '', 'two', 'three'][n]} cute cats"
    if n == 1 and rng.random() < 0.6:
        subj = "cute " + subj
    return fix_plural(make_prompt(rng, subj, details, rng.choice(["flat vector", "kawaii", "cartoon", None]),
                                  short)), c.dsl()


# ------------------------------------------------------------------ cat portrait
def draw_cat_face(r, coat, face="open", tongue=False, whiskers=True):
    """Big cat head centred at local (0,0), ~ 300 wide at scale 1."""
    m = coat["main"]
    for s in (-1, 1):
        r.sh("tri", s * 92, -98, 92, 100, fill=m, rot=s * 20)
        r.sh("tri", s * 90, -90, 50, 56, fill=coat["inner"], rot=s * 20)
    r.ell(0, 0, 150, 118, fill=m)
    if coat.get("stripe"):
        for du, h in ((-28, 40), (0, 50), (28, 40)):
            r.sh("rrect", du, -95, 14, h, fill=coat["stripe"], adj=50)
        for s in (-1, 1):
            r.sh("rrect", s * 138, 0, 34, 11, fill=coat["stripe"], adj=50)
    if coat.get("muzzle") or coat["word"] in ("white",):
        r.ell(0, 46, 62, 46, fill=coat["belly"])
    lite = "#f3e9dc" if m == "#34333f" else INK
    eyes(r, 58, -6, 27, face, coat.get("iris"), line=lite,
         slit=bool(coat.get("iris")) and face == "open")
    blush(r, 98, 38, 26, 14)
    r.sh("tri", 0, 30, 26, 18, fill="#ff8a8a", flip="v")
    ink = "#c8c8d6" if m == "#34333f" and not coat.get("muzzle") else INK
    if tongue:
        r.ell(0, 62, 11, 13, fill="#ff6f8a")
    cat_mouth(r, 46, 18, ink, 4)
    if whiskers:
        wc = A("#ffffff" if m == "#34333f" else "#5a5a6a", 70)
        for s in (-1, 1):
            r.line(s * 120, 40, s * 182, 30, color=wc, width=3)
            r.line(s * 120, 52, s * 182, 58, color=wc, width=3)


@register("animal_cat_portrait", weight=0.9)
def gen_cat_portrait(rng):
    c = Canvas()
    bgc, bgw = rng.choice([("#ffd6e0", "pastel pink"), ("#cdeafe", "baby blue"), ("#fff1c1", "pale yellow"),
                           ("#d9f2d0", "mint green"), ("#e5dbff", "lavender"), ("#ffe2c6", "peach"),
                           ("#1f2a44", "navy")])
    dark = bgc == "#1f2a44"
    c.bg(rad(lighten(bgc, 0.35), bgc) if not dark else rad("#34446b", bgc))
    pat = rng.choice(["dots", "hearts", "stars", "fish"])
    pcol = A(WHITE if not dark else "#fff6d0", 60 if not dark else 80)
    cx = rng.choice([480, 480, 330, 630])
    pts = []
    for i in range(7):
        for _ in range(20):
            x, y = rng.uniform(30, 930), rng.uniform(30, 510)
            if abs(x - cx) > 230 and all(math.hypot(x - a, y - b) > 90 for a, b in pts):
                break
        pts.append((x, y))
        sz = rng.uniform(22, 40)
        if pat == "dots":
            c.circle(x, y, sz * 0.4, fill=pcol)
        elif pat == "hearts":
            c.shape_c("heart", x, y, sz, sz * 0.9, fill=pcol, rot=rng.randint(-20, 20))
        elif pat == "stars":
            c.shape_c("star5", x, y, sz, sz, fill=pcol, rot=rng.randint(-20, 20))
        else:
            c.ell(x, y, sz * 0.6, sz * 0.32, fill=pcol)
            c.shape_c("tri", x - sz * 0.75, y, sz * 0.5, sz * 0.45, fill=pcol, rot=90)
    coat = rng.choice(CAT_COATS)
    if dark and coat["main"] == "#34333f":
        coat = CAT_COATS[0]
    face = rng.choices(["open", "happy", "wink", "sleep"], [0.55, 0.25, 0.12, 0.08])[0]
    tongue = rng.random() < 0.25
    s = rng.uniform(1.15, 1.35) if cx == 480 else rng.uniform(1.05, 1.2)
    cy = 290
    c.ell(cx, cy + 10, 175 * s, 140 * s, fill=A(darken(bgc, 0.25), 25), soft=20)
    r = Rig(c, cx, cy, s)
    draw_cat_face(r, coat, face, tongue)
    acc = rng.choice([None, None, "bow", "hat"])
    ac = pick_scarf(rng, coat["main"])
    if acc == "bow":
        bow(r, 100, -88, 70, ac[0])
    elif acc == "hat":
        party_hat(r, -20, -104, 84, ac[0])
    pat_word = {"dots": "polka dots", "hearts": "little hearts", "stars": "little stars",
                "fish": "tiny fish"}[pat]
    exp = {"open": "big shiny eyes", "happy": "happy closed eyes", "wink": "a playful wink",
           "sleep": "sleepy closed eyes"}[face]
    det = [exp, f"a {bgw} background with {pat_word}", "pink blush cheeks"]
    if tongue:
        det.append("its tongue poking out")
    if acc:
        det.append(acc_phrase(acc, ac[1]))
    subj = f"{coat['word']} cat face portrait"
    return make_prompt(rng, subj, det, rng.choice(["kawaii", "flat vector", "cute", None]),
                       f"cute {coat['word']} cat face"), c.dsl()


# ------------------------------------------------------------------ fox
FOX_COATS = [
    dict(word="orange", main="#ec7a3c", white="#fff6ec", dark="#4a2c2a", inner="#ffd9c2"),
    dict(word="red", main="#d9582b", white="#fff3e6", dark="#3d2220", inner="#ffcdb8"),
    dict(word="golden", main="#f2a341", white="#fff8ea", dark="#5a3a24", inner="#ffe2bf"),
    dict(word="arctic white", main="#fbfcff", white="#ffffff", dark="#8e9bb5", inner="#d5deec"),
]


def draw_fox(r, coat, face="open", acc=None, acc_col=None):
    o, w, d = coat["main"], coat["white"], coat["dark"]
    r.ell(66, -62, 30, 68, rot=38, fill=lin(90, (w, 24), (o, 27)))
    r.ell(0, -60, 48, 60, fill=o)
    r.ell(0, -68, 27, 42, fill=w)
    for s in (-1, 1):
        r.sh("rrect", s * 19, -22, 20, 44, fill=d, adj=50)
    for s in (-1, 1):
        r.sh("tri", s * 40, -182, 46, 60, fill=lin(90, (d, 24), (o, 30)), rot=s * 16)
        r.sh("tri", s * 39, -173, 24, 32, fill=coat["inner"], rot=s * 16)
    r.ell(0, -136, 62, 50, fill=o)
    for s in (-1, 1):
        r.ell(s * 30, -118, 40, 22, rot=s * 18, fill=w)
    eyes(r, 25, -140, 10, face)
    r.ell(0, -116, 8, 6, fill=d if o != "#fbfcff" else INK)
    blush(r, 44, -124, 10, 6)
    if acc == "scarf":
        scarf(r, -84, 96, acc_col)
    elif acc == "beanie":
        beanie(r, -177, 52, acc_col)


def forest_bg(c, rng, tod, gy, season, ntrees=5):
    """Simple stylised trees on the horizon. season: autumn | snow | summer."""
    sky(c, tod)
    if tod == "night":
        moon(c, rng, rng.choice([140, 820]), 95, 36)
        stars(c, rng, 5, 220)
    else:
        sun(c, rng.choice([150, 810]), 110 if tod != "sunset" else 260, 40, tod)
    tree = {"autumn": ["#e07a3f", "#c9572e", "#f2b04a"], "snow": ["#3f7a6b", "#4f8a78", "#2f6a5d"],
            "summer": ["#5aa469", "#78bf73", "#3f8a55"]}[season]
    xs = sorted(rng.sample(range(40, 940, 70), ntrees))
    for x in xs:
        h = rng.uniform(130, 200)
        col = tint(rng.choice(tree), tod)
        if season == "snow":
            c.shape_c("tri", x, gy + 5 - h / 2, h * 0.6, h, fill=lin(90, (SNOW[tod][0], 18), (col, 22)))
        else:
            c.ell(x, gy - h * 0.35, h * 0.32, h * 0.45, fill=col)
    ground = {"autumn": "#d4a96a", "snow": "#e4eef9", "summer": "#8fd16a"}[season]
    gcol = tint(ground, tod) if season != "snow" else SNOW[tod][1]
    c.rect(-10, gy, 980, 560 - gy, fill=gcol)
    c.ell(480, gy, 620, 30, fill=gcol)


@register("animal_fox", weight=1.0)
def gen_fox(rng):
    c = Canvas()
    season = rng.choice(["autumn", "autumn", "snow", "summer"])
    tod = rng.choice(["day", "sunset", "morning", "night"] if season != "snow" else ["day", "night", "morning"])
    gy = rng.randint(380, 410)
    n = rng.choices([1, 2], [0.75, 0.25])[0]
    forest_bg(c, rng, tod, gy, season, 5 if n == 1 else 3)
    coat = rng.choice(FOX_COATS if season == "snow" else FOX_COATS[:3])
    extra = []
    if season == "autumn":
        for _ in range(4 if n == 1 else 1):
            x, y = rng.uniform(20, 940), rng.uniform(gy + 20, 530)
            c.ell(x, y, 9, 5, rot=rng.randint(0, 180), fill=tint(rng.choice(["#e07a3f", "#f2b04a", "#c9572e"]), tod))
        extra.append("falling autumn leaves")
    elif season == "snow":
        snowfall(c, rng, 10 if n == 1 else 5)
        extra.append("falling snow")
    xs = [rng.randint(380, 580)] if n == 1 else [rng.randint(300, 380), rng.randint(580, 660)]
    face = rng.choices(["open", "happy", "wink"], [0.6, 0.3, 0.1])[0]
    acc = rng.choice([None, "scarf", "beanie"] if season != "summer" else [None, None, "scarf"]) if n == 1 else None
    ac = pick_scarf(rng, coat["main"])
    for i, x in enumerate(xs):
        s = rng.uniform(1.25, 1.5) if n == 1 else (1.2 if i == 0 else 0.8)
        y = gy + rng.randint(70, 110)
        shadow(c, x + 10 * s, y - 3, 75 * s)
        draw_fox(Rig(c, x, y, s, m=(rng.random() < 0.5) if n == 1 else i == 1), coat, face, acc, ac[0])
    where = {"autumn": "in an autumn forest", "snow": "in a snowy forest", "summer": "in a green forest"}[season]
    tw = rng.choice(TODS[tod]["words"])
    if n == 1:
        subj = f"cute {coat['word']} fox sitting {where} {tw}"
    else:
        subj = f"mother {coat['word']} fox and her baby kit {where} {tw}"
    det = list(extra) + [rng.choice(["a bushy white-tipped tail", "a fluffy tail"])]
    if acc:
        det.append(acc_phrase(acc, ac[1]))
    if face == "happy":
        det.append("happy closed eyes")
    return make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "storybook", None]),
                       f"a cute {coat['word']} fox" if n == 1 else "a mother fox and her baby"), c.dsl()


# ------------------------------------------------------------------ owl
OWL_COATS = [
    dict(word="brown", main="#9c6b4e", belly="#f1dcc0", wing="#7a4f38", disc="#f7ead6", iris="#ffc93c"),
    dict(word="grey", main="#8e93a8", belly="#e8eaf2", wing="#6c7189", disc="#f4f5fa", iris="#ffb347"),
    dict(word="snowy white", main="#f2f2f2", belly="#ffffff", wing="#d4d8e0", disc="#ffffff", iris="#ffd23f"),
    dict(word="purple", main="#8a6cc4", belly="#e9ddff", wing="#6a4fa3", disc="#f4eeff", iris="#ffd166"),
    dict(word="teal", main="#3f9c95", belly="#d8f3ee", wing="#2d7a74", disc="#effbf8", iris="#ffcf5c"),
    dict(word="tawny", main="#c98a4b", belly="#f8e3c4", wing="#9c6533", disc="#fff2de", iris="#ff9f1c"),
]


def draw_owl(r, coat, face="open", acc=None, acc_col=None):
    m, wcol = coat["main"], coat["wing"]
    for s in (-1, 1):
        r.sh("tri", s * 38, -146, 30, 44, fill=wcol, rot=s * 26)
    r.ell(0, -76, 58, 76, fill=m)
    r.ell(0, -50, 40, 46, fill=coat["belly"])
    r.path("M -18 -48 Q -12 -41 -6 -48 Q 0 -41 6 -48 Q 12 -41 18 -48", fill="none",
           stroke=A(wcol, 55), sw=3)
    for s in (-1, 1):
        r.ell(s * 54, -66, 17, 46, rot=-s * 12, fill=wcol)
    for s in (-1, 1):
        r.ell(s * 24, -108, 28, fill=coat["disc"])
    if face == "open":
        eyes(r, 24, -108, 17, "open", iris=coat["iris"])
    else:
        eyes(r, 24, -106, 13, face)
    r.sh("tri", 0, -88, 15, 15, fill="#f39c3d", flip="v")
    for s in (-1, 1):
        r.sh("chord", s * 20, 2, 26, 16, fill="#f39c3d", adj=[180, 0])
    if acc == "scarf":
        scarf(r, -78, 92, acc_col)
    elif acc == "beanie":
        beanie(r, -136, 48, acc_col)


def branch(c, rng, y, side, tod, leaves="#6ab04c", n_leaves=3, col="#7a5038", thick=18):
    """Branch entering from one side (side=-1 left, 1 right) ending near the middle-far side."""
    x0, x1 = (-20, rng.randint(700, 820)) if side < 0 else (980, rng.randint(140, 260))
    xm = (x0 + x1) / 2
    bc = tint(col, tod)
    c.path(f"M{P(x0, y + 14)} Q{P(xm, y - 10)} {P(x1, y)}", fill="none", stroke=bc, sw=thick)
    tx = x0 + (x1 - x0) * 0.72
    c.path(f"M{P(tx, y)} Q{P(tx + 20 * -side, y - 40)} {P(tx + 50 * -side, y - 60)}", fill="none",
           stroke=bc, sw=thick * 0.5)
    pts = [(tx + 50 * -side, y - 60), (x1, y), (x0 + (x1 - x0) * 0.35, y + 4)]
    for i in range(n_leaves):
        lx, ly = pts[i % 3]
        c.ell(lx, ly - 8, 18, 9, rot=rng.choice([-30, 30, -60, 50]), fill=tint(leaves, tod))
    return x0, x1


@register("animal_owl", weight=1.0)
def gen_owl(rng):
    c = Canvas()
    tod = rng.choices(["night", "sunset", "day"], [0.65, 0.2, 0.15])[0]
    sky(c, tod)
    side = rng.choice([-1, 1])
    mx = 760 if side < 0 else 200
    det = []
    if tod == "night":
        det.append(moon(c, rng, mx, 140, rng.randint(55, 70), crescent=rng.random() < 0.3))
        stars(c, rng, 5, 380, avoid=(mx, 140, 110))
        det.append("twinkling stars")
    elif tod == "sunset":
        sun(c, mx, 330, 60, tod)
        clouds(c, rng, 2, tod)
    else:
        clouds(c, rng, 3, tod)
    by = rng.randint(380, 420)
    leaves = {"night": "#3f7a5b", "sunset": "#6ab04c", "day": "#6ab04c"}[tod]
    x0, x1 = branch(c, rng, by, side, tod, leaves=leaves, n_leaves=rng.randint(2, 3), thick=24)
    n = rng.choices([1, 2], [0.65, 0.35])[0]
    coats = [rng.choice(OWL_COATS)]
    coats.append(coats[0] if rng.random() < 0.6 else rng.choice(OWL_COATS))
    face = rng.choices(["open", "happy", "sleep"], [0.7, 0.15, 0.15])[0]
    acc = rng.choice([None, None, "scarf", "beanie"]) if n == 1 else None
    ac = pick_scarf(rng, coats[0]["main"])
    lo, hi = sorted((x0, x1))
    xs = [rng.randint(lo + 200, hi - 120) if side < 0 else rng.randint(lo + 120, hi - 200)] if n == 1 else \
        ([lo + 240, lo + 420] if side < 0 else [hi - 420, hi - 240])
    for i, x in enumerate(xs):
        s = rng.uniform(1.25, 1.45) if n == 1 else (1.15 if i == 0 else 0.8)
        # branch curve height at x (approx: quadratic through ends)
        t = (x - x0) / (x1 - x0)
        yb = (1 - t) ** 2 * (by + 14) + 2 * (1 - t) * t * (by - 10) + t * t * by
        draw_owl(Rig(c, x, yb - 6, s), coats[i], face if i == 0 else "open", acc, ac[0])
    tw = rng.choice(TODS[tod]["words"])
    if n == 1:
        subj = f"cute {coats[0]['word']} owl perched on a branch {tw}"
    else:
        same = coats[0] is coats[1]
        subj = (f"two {coats[0]['word']} owls, a big one and a baby, on a branch {tw}" if same else
                f"{coats[0]['word']} owl and a little {coats[1]['word']} owl on a branch {tw}")
    det += ["big round eyes" if face == "open" else ("sleepy closed eyes" if face == "sleep" else "happy closed eyes")]
    if acc:
        det.append(acc_phrase(acc, ac[1]))
    return fix_plural(make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "storybook", None]),
                                  f"cute owl {tw}" if n == 1 else "two cute owls on a branch")), c.dsl()


# ------------------------------------------------------------------ penguin
def draw_penguin(r, body="#2d3a4f", face="open", acc=None, acc_col=None, belly="#ffffff"):
    for s in (-1, 1):
        r.ell(s * 47, -72, 14, 36, rot=-s * 22, fill=darken(body, 0.1))
    r.ell(0, -80, 52, 80, fill=body)
    r.ell(0, -62, 38, 58, fill=belly)
    for s in (-1, 1):
        r.ell(s * 15, -114, 22, 20, fill=belly)
    eyes(r, 16, -116, 8, face)
    blush(r, 30, -102, 9, 5)
    r.sh("tri", 0, -102, 15, 11, fill="#f7a440", flip="v")
    for s in (-1, 1):
        r.ell(s * 18, -3, 16, 7, fill="#f7a440")
    if acc == "scarf":
        scarf(r, -84, 96, acc_col)
    elif acc == "beanie":
        beanie(r, -140, 44, acc_col)


@register("animal_penguin", weight=1.0)
def gen_penguin(rng):
    c = Canvas()
    n = rng.choices([1, 2, 3], [0.55, 0.33, 0.12])[0]
    tod = rng.choice(["day", "day", "night", "sunset"])
    sky(c, tod)
    det = []
    if tod == "night":
        if rng.random() < 0.6:
            for i in range(3):
                c.ell(rng.uniform(250, 700), rng.uniform(90, 170), rng.uniform(260, 380), 28,
                      rot=rng.randint(-12, 12), fill=A(rng.choice(["#5effc1", "#7af5d0", "#b28dff"]), 70), soft=22)
            det.append("a glowing aurora")
        else:
            det.append(moon(c, rng, rng.choice([150, 800]), 100, 40))
        stars(c, rng, 6, 260)
    elif tod == "sunset":
        sun(c, rng.choice([200, 760]), 300, 55, tod)
    else:
        sun(c, rng.choice([140, 820]), 100, 40, tod)
        clouds(c, rng, 2, tod)
    # distant icebergs
    ice = tint("#dff1fb", tod)
    for x in rng.sample([120, 300, 660, 840], 2):
        w = rng.uniform(140, 220)
        c.poly([(x - w / 2, 340), (x - w * 0.2, 340 - w * 0.45), (x + w * 0.1, 340 - w * 0.3),
                (x + w / 2, 340)], fill=lin(90, lighten(ice, 0.3), ice))
    c.rect(-10, 330, 980, 220, fill=lin(90, tint("#5fa8d3", tod), tint("#2f6f9f", tod)))
    gy = rng.randint(430, 455)
    c.ell(480, gy + 120, rng.randint(540, 620), 160, fill=snow_fill(tod))
    if n < 3 and (tod != "night" and rng.random() < 0.6 or tod == "night"):
        snowfall(c, rng, 8 if n == 1 else 5)
        det.append("gently falling snow")
    body = rng.choice(["#2d3a4f", "#2b2f3a", "#33415c"])
    face = rng.choices(["open", "happy"], [0.7, 0.3])[0]
    xs = {1: [480 + rng.randint(-60, 60)], 2: [400, 560], 3: [330, 480, 630]}[n]
    sizes = {1: [rng.uniform(1.4, 1.6)], 2: [1.25, 0.75], 3: [1.1, 0.7, 1.05]}[n]
    accs = []
    for i, (x, s) in enumerate(zip(xs, sizes)):
        acc = rng.choice([None, "scarf", "beanie", "scarf"]) if n < 3 else None
        ac = rng.choice(SCARVES)
        y = gy + 50 + (8 if s < 1 else 0)
        shadow(c, x, y - 2, 55 * s, op=18)
        draw_penguin(Rig(c, x, y, s), body, face, acc, ac[0])
        if acc:
            accs.append(acc_phrase(acc, ac[1]))
    tw = rng.choice(TODS[tod]["words"])
    if n == 1:
        subj = f"cute penguin standing on the ice {tw}"
        if accs:
            subj = f"cute penguin wearing {accs[0]}, standing on the ice {tw}"
    else:
        subj = {2: "penguin parent and chick", 3: "family of three penguins"}[n] + f" on the ice {tw}"
        kinds = sorted({"scarves" if "scarf" in a else "hats" for a in accs})
        if accs:
            det.append(("matching " if len(accs) > 1 else "") + "winter " + " and ".join(kinds)
                       if len(accs) > 1 else accs[0])
    det.append("icebergs in the background")
    short = rng.choice(["cute penguin", "a penguin in the snow"]) if n == 1 else \
        {2: "a penguin and its chick", 3: "a penguin family"}[n]
    return fix_plural(make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "cartoon", None]),
                                  short)), c.dsl()


# ------------------------------------------------------------------ bear / panda
BEARS = {
    "brown": dict(word="brown bear", main="#a8714a", light="#e9c9a3", ear="#e9c9a3", dark="#4a3024",
                  limb="#a8714a"),
    "honey": dict(word="honey-coloured teddy bear", main="#d59a5a", light="#f6dfbd", ear="#f6dfbd",
                  dark="#5a3a24", limb="#d59a5a"),
    "polar": dict(word="polar bear", main="#f6f3ec", light="#ffffff", ear="#e3dccd", dark="#3a3440",
                  limb="#f6f3ec"),
    "panda": dict(word="panda", main="#fbfbf7", light="#ffffff", ear="#2b2b33", dark="#2b2b33",
                  limb="#2b2b33"),
}


def draw_bear(r, kind, face="open", acc=None, acc_col=None, hold=None):
    b = BEARS[kind]
    m, limb = b["main"], b["limb"]
    for s in (-1, 1):
        r.ell(s * 46, -188, 21, fill=b["ear"] if kind == "panda" else m)
        if kind != "panda":
            r.ell(s * 46, -187, 11, fill=b["ear"] if kind != "polar" else "#e6ddd0")
    r.ell(0, -64, 58, 66, fill=limb if kind == "panda" else m)
    r.ell(0, -56, 40, 46, fill=b["light"])
    for s in (-1, 1):
        r.ell(s * 50, -82, 17, 31, rot=s * 28, fill=limb)
        r.ell(s * 30, -11, 23, 16, fill=limb)
        r.ell(s * 30, -10, 11, 8, fill="#f3b7a8" if kind != "panda" else "#4a4a55")
    r.ell(0, -146, 62, 52, fill=m)
    if kind == "panda":
        for s in (-1, 1):
            r.ell(s * 24, -148, 15, 20, rot=-s * 32, fill=b["dark"])
        eyes(r, 24, -150, 8, face, iris=WHITE, line=WHITE)
    else:
        eyes(r, 25, -152, 8, face)
    r.ell(0, -126, 25, 19, fill=b["light"] if kind != "polar" else "#ffffff")
    r.ell(0, -134, 10, 7, fill=b["dark"])
    cat_mouth(r, -125, 7, b["dark"])
    blush(r, 42, -128, 11, 6)
    if hold == "bamboo":
        r.sh("rrect", -44, -84, 13, 130, rot=-30, fill=lin(0, "#6fbf5a", "#9bdc7a"), adj=50)
        r.ell(-90, -146, 24, 8, rot=-60, fill="#5aa84a")
        r.ell(-50, -82, 17, 31, rot=-28, fill=limb)
    elif hold == "honey":
        r.sh("can", 0, -62, 52, 54, fill=lin(0, "#e0a13a", "#f5c35b"), adj=18)
        r.sh("rrect", 0, -82, 56, 12, fill="#c98a2e", adj=50)
        r.ell(0, -90, 18, 9, fill="#ffcf4d")
    if acc == "scarf":
        scarf(r, -92, 108, acc_col)
    elif acc == "beanie":
        beanie(r, -176, 58, acc_col)
    elif acc == "bow":
        bow(r, 0, -96, 40, acc_col)


def bamboo(c, rng, tod, n, gy):
    for x in sorted(rng.sample(range(40, 920, 70), n)):
        w = rng.randint(16, 24)
        g = tint(rng.choice(["#7cc36a", "#5fae5a", "#8fd07a"]), tod)
        d = darken(g, 0.25)
        c.rect(x, -5, w, gy + 15, fill=lin(90, g, (g, 30), (d, 31), (g, 33), (g, 62), (d, 63), (g, 65)))
        if rng.random() < 0.6:
            c.ell(x + w + 18, rng.uniform(60, gy - 120), 26, 8, rot=rng.choice([-25, 20]), fill=d)


@register("animal_bear", weight=1.1)
def gen_bear(rng):
    c = Canvas()
    kind = rng.choice(["brown", "honey", "polar", "panda"])
    tod = rng.choice(["day", "day", "sunset", "morning", "night"])
    sky(c, tod)
    gy = rng.randint(410, 440)
    det = []
    if tod == "night":
        det.append(moon(c, rng, rng.choice([140, 820]), 95, 38))
        stars(c, rng, 5, 220)
    elif kind != "panda":
        sun(c, rng.choice([140, 820]), 110 if tod != "sunset" else 280, 42, tod)
        clouds(c, rng, 1, tod)
    if kind == "panda":
        c.rect(-10, gy - 50, 980, 120, fill=tint("#a9dc8e", tod))
        bamboo(c, rng, tod, 3, gy)
        c.rect(-10, gy, 980, 560 - gy, fill=tint("#8fd16a", tod))
        c.ell(480, gy, 600, 26, fill=tint("#8fd16a", tod))
        where = "in a bamboo forest"
    elif kind == "polar":
        c.rect(-10, 300, 980, 250, fill=lin(90, tint("#5fa8d3", tod), tint("#2f6f9f", tod)))
        c.ell(480, gy + 140, 620, 190, fill=snow_fill(tod))
        snowfall(c, rng, 8)
        where = "on an ice floe"
        det.append("falling snow")
    else:
        grass_ground(c, rng, tod, gy - 30)
        for x in rng.sample([70, 160, 800, 890], 2):
            flower(c, x, gy + rng.randint(20, 70), 1, tint(rng.choice(["#ff8fab", "#ffd166", "#ffffff"]), tod))
        where = rng.choice(["in a meadow", "on a grassy hill"])
        det.append("little flowers")
    hold = None
    if kind == "panda" and rng.random() < 0.6:
        hold = "bamboo"
    elif kind in ("brown", "honey") and rng.random() < 0.4:
        hold = "honey"
    face = rng.choices(["open", "happy", "wink"], [0.6, 0.3, 0.1])[0]
    acc = rng.choice([None, None, "scarf", "bow"] + (["beanie"] if kind == "polar" else []))
    if hold == "honey" and acc in ("bow", "scarf"):
        acc = None
    ac = pick_scarf(rng, BEARS[kind]["main"])
    x = rng.randint(360, 600)
    s = rng.uniform(1.2, 1.4)
    y = gy + 60
    shadow(c, x, y - 4, 80 * s)
    draw_bear(Rig(c, x, y, s, m=rng.random() < 0.5), kind, face, acc, ac[0], hold)
    tw = rng.choice(TODS[tod]["words"])
    subj = f"cute {BEARS[kind]['word']} sitting {where} {tw}"
    if hold == "bamboo":
        det.append("a bamboo shoot in its paw")
    elif hold == "honey":
        det.append("a pot of honey")
    if acc:
        det.append(acc_phrase(acc, ac[1]))
    if face == "happy":
        det.append("a happy smile")
    return make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "cartoon", None]),
                       f"a cute {BEARS[kind]['word']}"), c.dsl()


# ------------------------------------------------------------------ bunny
BUNNY_COATS = [
    dict(word="white", main="#fbf8f4", light="#ffffff", inner="#ffc2cf"),
    dict(word="grey", main="#b8bcc8", light="#eef0f4", inner="#ffc2cf"),
    dict(word="brown", main="#c49a78", light="#f4e4d4", inner="#ffc2cf"),
    dict(word="cream", main="#f1dfc4", light="#fff9ef", inner="#ffc2cf"),
    dict(word="pink", main="#ffd1dc", light="#fff3f6", inner="#ff9fb6"),
]


def draw_bunny(r, coat, face="open", lop=False, acc=None, acc_col=None, carrot=False):
    m, l = coat["main"], coat["light"]
    for s in (-1, 1):
        if not (lop and s == 1):
            r.ell(s * 22, -214, 15, 48, rot=s * 10, fill=m)
            r.ell(s * 22, -210, 8, 35, rot=s * 10, fill=coat["inner"])
    r.ell(48, -26, 17, fill=l)
    r.ell(0, -56, 48, 56, fill=m)
    r.ell(0, -48, 30, 38, fill=l)
    for s in (-1, 1):
        r.ell(s * 25, -7, 22, 10, fill=l)
    r.ell(0, -138, 56, 48, fill=m)
    if lop:
        r.ell(58, -150, 14, 44, rot=-55, fill=m)
        r.ell(58, -150, 7, 32, rot=-55, fill=coat["inner"])
    eyes(r, 24, -140, 10, face)
    blush(r, 38, -122, 10, 6)
    r.ell(0, -124, 6, 4, fill="#ff8fa3")
    cat_mouth(r, -118, 6)
    if carrot:
        r.sh("tri", -22, -62, 20, 64, fill="#ff9f43", rot=200)
        r.ell(-14, -98, 6, 14, rot=20, fill="#5fbf5a")
        r.ell(-26, -97, 6, 14, rot=-25, fill="#4caf50")
    if acc == "bow":
        bow(r, -22, -176, 40, acc_col)
    elif acc == "scarf":
        scarf(r, -92, 98, acc_col)


@register("animal_bunny", weight=1.0)
def gen_bunny(rng):
    c = Canvas()
    tod = rng.choice(["day", "day", "morning", "sunset", "night"])
    sky(c, tod)
    det = []
    if tod == "night":
        det.append(moon(c, rng, rng.choice([150, 800]), 100, 45))
        stars(c, rng, 5, 260)
    else:
        sun(c, rng.choice([130, 820]), 110 if tod != "sunset" else 300, 42, tod)
        clouds(c, rng, 2, tod)
    gy = rng.randint(410, 440)
    grass_ground(c, rng, tod, gy - 40)
    n = rng.choices([1, 2], [0.7, 0.3])[0]
    fc = rng.choice(["#ff8fab", "#ffffff", "#ffd166", "#c77dff", "#ff7b7b"])
    for x in rng.sample([60, 150, 240, 720, 810, 900], 3 if n == 1 else 2):
        flower(c, x, gy + rng.randint(10, 70), rng.uniform(0.9, 1.2), tint(fc, tod))
    det.append("flowers in the grass")
    coats = rng.sample(BUNNY_COATS, 2)
    xs = [rng.randint(400, 560)] if n == 1 else [360, 600]
    descs = []
    for i, x in enumerate(xs):
        s = rng.uniform(1.1, 1.25) if n == 1 else rng.uniform(0.85, 0.95)
        lop = rng.random() < 0.3
        carrot = rng.random() < 0.35 and n == 1
        acc = rng.choice([None, None, "bow"] + ([] if carrot else ["scarf"])) if n == 1 else None
        ac = pick_scarf(rng, coats[i]["main"])
        face = rng.choices(["open", "happy", "wink"], [0.6, 0.3, 0.1])[0]
        y = gy + 50
        shadow(c, x, y - 3, 65 * s)
        draw_bunny(Rig(c, x, y, s, m=(x > 480) if n > 1 else rng.random() < 0.5), coats[i], face, lop,
                   acc, ac[0], carrot)
        d = f"{article(coats[i]['word'])} {coats[i]['word']} {'lop-eared ' if lop else ''}bunny"
        if carrot:
            d += " holding a carrot"
        if acc:
            d += " wearing " + acc_phrase(acc, ac[1])
        descs.append(d)
    tw = rng.choice(TODS[tod]["words"])
    if n == 1:
        subj = descs[0].split(" ", 1)[1] + f" in a meadow {tw}"
        subj = ("cute " + subj) if rng.random() < 0.5 else subj
    else:
        subj = f"two bunnies in a meadow {tw}"
        det.insert(0, join_list(descs))
    return fix_plural(make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "pastel", None]),
                                  rng.choice(["a cute bunny", "a little rabbit", "cute bunny rabbit"]) if n == 1
                                  else "two cute bunnies")), c.dsl()


# ------------------------------------------------------------------ frog
FROGS = [
    dict(word="green", main="#7cc95a", light="#d9f5b8", dark="#5aa845"),
    dict(word="lime green", main="#a3d94a", light="#effbc6", dark="#7fb534"),
    dict(word="teal", main="#4fb8a0", light="#d4f5ec", dark="#3a9681"),
    dict(word="blue", main="#5fa8e8", light="#dceeff", dark="#4486c4"),
    dict(word="pink", main="#f59ab5", light="#ffe3ec", dark="#d97a98"),
]


def draw_frog(r, f, face="open", crown=False):
    m, l, d = f["main"], f["light"], f["dark"]
    for s in (-1, 1):
        r.ell(s * 50, -20, 30, 19, fill=d)
    r.ell(0, -42, 56, 42, fill=m)
    r.ell(0, -32, 36, 26, fill=l)
    for s in (-1, 1):
        r.ell(s * 26, -5, 13, 7, fill=d)
    r.ell(0, -80, 64, 40, fill=m)
    for s in (-1, 1):
        r.ell(s * 34, -112, 24, fill=m)
    if face == "open":
        for s in (-1, 1):
            r.ell(s * 34, -113, 17, fill=WHITE)
        eyes(r, 34, -112, 10, "open")
    else:
        eyes(r, 34, -112, 12, face)
    blush(r, 46, -76, 11, 6)
    r.path("M -30 -72 Q 0 -50 30 -72", fill="none", stroke=INK, sw=3)
    if crown:
        r.poly([(-20, -128), (-20, -152), (-10, -140), (0, -158), (10, -140), (20, -152), (20, -128)],
               fill=lin(90, "#ffe27a", "#f5b82e"))


@register("animal_frog", weight=1.0)
def gen_frog(rng):
    c = Canvas()
    tod = rng.choices(["day", "sunset", "night", "morning"], [0.4, 0.2, 0.3, 0.1])[0]
    sky(c, tod)
    hz = rng.randint(250, 280)
    det = []
    if tod == "night":
        det.append(moon(c, rng, rng.choice([160, 800]), 95, 38))
        stars(c, rng, 4, 200)
    else:
        sun(c, rng.choice([150, 810]), 100 if tod != "sunset" else hz - 10, 40, tod)
        clouds(c, rng, 1, tod)
    c.ell(rng.uniform(150, 350), hz + 10, 330, 60, fill=tint("#7fbf6a", tod))
    c.ell(rng.uniform(600, 800), hz + 10, 330, 50, fill=tint("#6aae5c", tod))
    c.rect(-10, hz, 980, 560 - hz, fill=lin(90, tint("#7cc6e0", tod), tint("#3f8fc0", tod)))
    # reeds
    rx = rng.choice([70, 880])
    for k in range(2):
        x = rx + (k - 0.5) * 24
        top = hz - rng.randint(20, 70)
        c.line(x, hz + 60, x, top, color=tint("#4f9a4a", tod), width=4)
        c.shape_c("rrect", x, top + 14, 12, 34, fill=tint("#8a5a3c", tod), adj=50)
    det.append("cattail reeds")
    # lily pad
    px, py = rng.randint(400, 560), rng.randint(440, 470)
    pw = rng.randint(250, 290)
    c.ell(px, py + 10, pw * 0.6, 30, fill=A(WHITE, 30), stroke=A(WHITE, 50), sw=2)
    c.shape_c("pie", px, py + 6, pw, 70, fill=tint("#3f8f4a", tod), adj=[300, 250])
    c.shape_c("pie", px, py, pw, 70, fill=tint("#5fb55a", tod), adj=[300, 250])
    # second small pad with lotus
    if rng.random() < 0.6:
        qx = rng.choice([170, 790])
        c.shape_c("pie", qx, 500, 150, 40, fill=tint("#5fb55a", tod), adj=[300, 250])
        for a in (-35, 0, 35):
            c.shape_c("tear", qx + a * 0.6, 482, 26, 40, fill="#ffadc9" if a else "#ffd3e2", rot=a - 45, adj=100)
        det.append("a pink lotus flower")
    if tod == "night":
        for _ in range(5):
            c.circle(rng.uniform(40, 920), rng.uniform(220, 430), 3, fill="#fff27a", glow=(8, A("#fff27a", 60)))
        det.append("glowing fireflies")
    f = rng.choice(FROGS)
    face = rng.choices(["open", "happy"], [0.75, 0.25])[0]
    crown = rng.random() < 0.25
    s = rng.uniform(1.1, 1.3)
    draw_frog(Rig(c, px, py + 8, s), f, face, crown)
    tw = rng.choice(TODS[tod]["words"])
    subj = f"{f['word']} frog sitting on a lily pad {tw}"
    if crown:
        subj = f"{f['word']} frog prince wearing a little golden crown on a lily pad {tw}"
    subj = rng.choice(["cute ", "happy ", "little ", ""]) + subj
    det.append("a calm pond")
    return make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "cartoon", None]),
                       rng.choice(["a frog on a lily pad", "cute frog", "a happy little frog"])), c.dsl()


# ------------------------------------------------------------------ whale
WHALES = [
    dict(word="blue", main="#5b8def", belly="#dbe8ff", dark="#4370cc"),
    dict(word="navy", main="#3d5a9e", belly="#d7e2f5", dark="#2e4680"),
    dict(word="teal", main="#3fb0b0", belly="#d8f6f2", dark="#2f8f8f"),
    dict(word="purple", main="#8a7ee0", belly="#ebe7ff", dark="#6d61c2"),
    dict(word="pink", main="#f08bb0", belly="#ffe6ef", dark="#d06d93"),
]


def draw_whale(r, w, face="open", spout=True):
    """Side-view whale facing right, centred on its body, ~330 wide."""
    m, d = w["main"], w["dark"]
    r.ell(-180, -79, 32, 13, rot=10, fill=d)
    r.ell(-155, -104, 32, 13, rot=80, fill=d)
    r.smooth([(150, 0), (112, -58), (20, -74), (-80, -48), (-150, -72), (-132, -38), (-60, 22),
              (40, 42), (122, 34)], fill=lin(90, (m, 60), (w["belly"], 61)))
    for k in range(2):
        r.line(30 + 25 * k, 14 + 2 * k, 52 + 25 * k, 14 + 2 * k, color=A(d, 35), width=4)
    r.ell(22, 26, 30, 12, rot=35, fill=d)
    eye(r, 92, -18, 9, face)
    r.ell(76, 2, 11, 6, fill=A(BLUSH, 60))
    r.arc(118, 2, 16, 4, width=3)
    if spout:
        col = A("#bfe9ff", 90)
        r.sh("rrect", 70, -102, 10, 40, fill=col, adj=50)
        for du, dv, rr in ((-14, -128, 10), (0, -136, 12), (14, -128, 10), (-24, -112, 7), (24, -112, 7)):
            r.ell(70 + du, dv, rr, fill=col)


def fish(c, x, y, s, col, m=False):
    k = -1 if m else 1
    c.shape_c("tri", x - k * 20 * s, y, 18 * s, 20 * s, fill=darken(col, 0.1), rot=90 * k)
    c.ell(x, y, 18 * s, 11 * s, fill=col)
    c.circle(x + k * 9 * s, y - 2 * s, 2.5 * s, fill=INK)


@register("animal_whale", weight=1.0)
def gen_whale(rng):
    c = Canvas()
    w = rng.choice(WHALES)
    face = rng.choices(["open", "happy"], [0.7, 0.3])[0]
    mode = rng.choice(["surface", "surface", "under"])
    det = []
    m = rng.random() < 0.5
    if mode == "surface":
        tod = rng.choice(["day", "day", "sunset", "night", "morning"])
        sky(c, tod)
        if tod == "night":
            det.append(moon(c, rng, 800 if not m else 160, 95, 40))
            stars(c, rng, 6, 230)
        else:
            sun(c, 800 if not m else 160, 110 if tod != "sunset" else 300, 45, tod)
            clouds(c, rng, 2, tod)
        sea_y = rng.randint(300, 330)
        sea = tint("#3aa0d8", tod)
        c.rect(-10, sea_y, 980, 560 - sea_y, fill=lin(90, lighten(sea, 0.25), sea))
        s = rng.uniform(1.05, 1.25)
        x = rng.randint(430, 530)
        draw_whale(Rig(c, x, sea_y + 20, s, m=m), w, face, spout=True)
        c.ell(480, sea_y + 450, 900, 400, fill=A(darken(sea, 0.05), 80))
        for _ in range(3):
            wx, wy = rng.uniform(40, 920), rng.uniform(sea_y + 70, 520)
            c.path(f"M{P(wx - 22, wy)} Q{P(wx, wy - 12)} {P(wx + 22, wy)}", fill="none",
                   stroke=A(WHITE, 60), sw=3)
        tw = rng.choice(TODS[tod]["words"])
        subj = f"{w['word']} whale swimming in the ocean {tw}"
        det.append("a water spout")
        det.append("gentle waves")
    else:
        c.bg(lin(90, "#4fc3e8", "#1d5fa8", "#0f2e66"))
        for k in range(3):
            c.shape_c("tri", 150 + 300 * k + rng.randint(-40, 40), 200, 140, 520, fill=A(WHITE, 10),
                      rot=rng.randint(-15, 15) + 180)
        c.ell(480, 600, 640, 110, fill="#e9d6a3")
        sw_col = rng.choice(["#3fae6a", "#5fbf7a", "#2f9e7a"])
        for x in rng.sample([60, 120, 820, 890], 2):
            h = rng.randint(120, 200)
            c.path(smooth_path([(x, 545), (x + 18, 545 - h * 0.35), (x - 14, 545 - h * 0.7), (x + 8, 545 - h)]),
                   fill="none", stroke=sw_col, sw=12)
        for _ in range(rng.randint(2, 3)):
            fx, fy = rng.uniform(80, 880), rng.uniform(80, 200)
            fish(c, fx, fy, rng.uniform(0.9, 1.3), rng.choice(["#ffb347", "#ff7b7b", "#ffd84d", "#c77dff"]),
                 m=rng.random() < 0.5)
        for _ in range(4):
            c.circle(rng.uniform(100, 860), rng.uniform(40, 450), rng.uniform(4, 11), fill=A(WHITE, 20),
                     stroke=A(WHITE, 70), sw=2)
        s = rng.uniform(1.1, 1.3)
        draw_whale(Rig(c, rng.randint(440, 520), rng.randint(300, 330), s, m=m), w, face, spout=False)
        subj = f"{w['word']} whale swimming under the sea"
        det += ["little fish", "bubbles", "seaweed", "sunbeams in the water"]
    subj = rng.choice(["cute ", "happy ", "friendly ", ""]) + subj
    if face == "happy":
        det.append("a happy smile")
    return make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "cartoon", None]),
                       rng.choice(["a cute whale", "a happy whale", f"a cute {w['word']} whale"])), c.dsl()


# ------------------------------------------------------------------ bird
BIRDS = {
    "robin": dict(word="robin", main="#8d6e5a", breast="#f08a4b", wing="#6e5242"),
    "bluebird": dict(word="bluebird", main="#5b9bea", breast="#ffc9a0", wing="#3f7fcf"),
    "cardinal": dict(word="red cardinal", main="#e0413b", breast="#ef6a5f", wing="#b82f2b", crest=True,
                     mask=True),
    "canary": dict(word="yellow canary", main="#ffd23f", breast="#fff0a8", wing="#f2b62a"),
    "chickadee": dict(word="chickadee", main="#a9b0ba", breast="#f6ead8", wing="#7f8794", cap=True),
    "pink": dict(word="pink songbird", main="#ff9fbf", breast="#ffe0ea", wing="#ef7aa2"),
}


def draw_bird(r, b, face="open"):
    """Round bird facing right; origin = feet on the perch. ~95 tall at scale 1."""
    m = b["main"]
    if b.get("crest"):
        r.sh("tri", -4, -86, 22, 30, fill=m, rot=-25)
    r.ell(-40, -38, 26, 10, rot=-25, fill=b["wing"])
    for u in (-8, 6):
        r.line(u, -10, u - 2, 2, color="#e08a3a", width=3)
    r.ell(0, -44, 42, 38, fill=m)
    if b.get("cap"):
        r.sh("chord", 4, -50, 84, 76, fill="#2f2f38", adj=[200, 340])
    r.ell(12, -32, 27, 24, fill=b["breast"])
    r.ell(-12, -42, 26, 15, rot=18, fill=b["wing"])
    if b.get("mask"):
        r.ell(30, -50, 14, 11, fill="#2f2f38")
    eye(r, 20, -54, 6, face, ink=INK if not b.get("mask") else "#111111")
    r.ell(18, -40, 7, 4, fill=A(BLUSH, 60))
    r.sh("tri", 46, -48, 14, 14, fill="#f7a440", rot=90)


SEASONS = {
    "spring": dict(leaf="#ff9fc0", leaf2="#ffd0df", words="cherry blossom", tods=["day", "morning", "sunset"]),
    "summer": dict(leaf="#5fb55a", leaf2="#8fd16a", words="leafy", tods=["day", "morning", "sunset"]),
    "autumn": dict(leaf="#f08a3c", leaf2="#f6c046", words="autumn", tods=["day", "sunset", "morning"]),
    "winter": dict(leaf="#ffffff", leaf2="#e04848", words="snowy", tods=["day", "morning", "night"]),
}


@register("animal_bird", weight=1.0)
def gen_bird(rng):
    c = Canvas()
    season = rng.choice(list(SEASONS))
    S = SEASONS[season]
    tod = rng.choice(S["tods"])
    sky(c, tod)
    det = []
    if tod == "night":
        det.append(moon(c, rng, rng.choice([150, 810]), 100, 40))
        stars(c, rng, 5, 260)
    else:
        sun(c, rng.choice([140, 820]), 100 if tod != "sunset" else 330, 45, tod)
        clouds(c, rng, 2, tod)
    if season == "winter":
        snowfall(c, rng, 10)
    # branch across the frame
    side = rng.choice([-1, 1])
    y0, y1 = rng.randint(330, 380), rng.randint(390, 440)
    xa, xb = (-20, 980) if side < 0 else (980, -20)
    ym = (y0 + y1) / 2 - rng.randint(10, 30)
    bc = tint("#6e4a34", tod)
    c.path(f"M{P(xa, y0)} Q{P(480, ym)} {P(xb, y1)}", fill="none", stroke=bc, sw=16)
    if season == "winter":
        c.path(f"M{P(xa, y0 - 8)} Q{P(480, ym - 8)} {P(xb, y1 - 8)}", fill="none", stroke=tint("#ffffff", tod), sw=7)

    def by(x):
        t = (x - xa) / (xb - xa)
        return (1 - t) ** 2 * y0 + 2 * (1 - t) * t * ym + t * t * y1

    # twigs with blossoms / leaves / berries
    for tx in rng.sample([110, 190, 760, 850], 2):
        ty = by(tx)
        ex, ey = tx + rng.choice([-1, 1]) * 40, ty + rng.choice([-55, 50])
        c.line(tx, ty, ex, ey, color=bc, width=7)
        for k, (dx, dy) in enumerate(((0, 0), (16, 12), (-14, 10))):
            if season in ("spring",):
                c.shape_c("star5", ex + dx * 1.4, ey + dy * 1.4, 36, 36, fill=S["leaf"] if k else S["leaf2"], adj=45,
                          rot=rng.randint(0, 70))
            elif season == "winter":
                c.circle(ex + dx * 0.6, ey + dy * 0.6, 7, fill=tint(S["leaf2"], tod))
            else:
                c.ell(ex + dx, ey + dy, 16, 8, rot=rng.randint(-40, 40), fill=tint(S["leaf"] if k else S["leaf2"], tod))
    word = {"spring": "cherry blossoms", "summer": "green leaves", "autumn": "autumn leaves",
            "winter": "red berries and snow"}[season]
    det.append(word)
    n = rng.choices([1, 2, 3], [0.45, 0.4, 0.15])[0]
    kinds = rng.sample(list(BIRDS), 1) * n if rng.random() < 0.5 else rng.sample(list(BIRDS), n)
    xs = {1: [rng.randint(380, 580)], 2: [360, 590], 3: [300, 480, 660]}[n]
    s = {1: rng.uniform(1.6, 1.9), 2: rng.uniform(1.3, 1.5), 3: rng.uniform(1.15, 1.25)}[n]
    face = rng.choices(["open", "happy"], [0.75, 0.25])[0]
    for i, x in enumerate(xs):
        mir = (i == n - 1 and n > 1) if rng.random() < 0.7 else rng.random() < 0.5
        draw_bird(Rig(c, x, by(x) - 6, s * (0.85 if n == 3 and i == 1 else 1), m=mir), BIRDS[kinds[i]], face)
    names = [BIRDS[k]["word"] for k in kinds]
    tw = rng.choice(TODS[tod]["words"])
    if n == 1:
        subj = f"little {names[0]} perched on {article(S['words'])} {S['words']} branch {tw}"
    elif len(set(names)) == 1:
        subj = f"{['', '', 'two', 'three'][n]} little {names[0].replace('canary', 'canarie')}s on {article(S['words'])} {S['words']} branch {tw}"
    else:
        subj = f"{['', '', 'two', 'three'][n]} little birds on {article(S['words'])} {S['words']} branch {tw}"
        det.insert(0, join_list([f"{article(x)} {x}" for x in names]))
    if season == "winter":
        det.append("falling snow")
    return fix_plural(make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "storybook", None]),
                                  rng.choice(["a cute little bird", f"a cute {names[0]}"]) if n == 1 else
                                  rng.choice(["birds on a branch", f"{['', '', 'two', 'three'][n]} cute birds"]))), c.dsl()


# ------------------------------------------------------------------ sleepy cat
def draw_sleepy_cat(r, coat):
    """Curled-up sleeping cat seen from the side, head on the left. origin = bottom centre."""
    m, b = coat["main"], coat["belly"]
    if m == "#34333f":  # moonlit rim behind the whole silhouette
        r.ell(10, -52, 96, 54, fill=m, glow=(7, A("#cfd8ff", 45)))
        r.ell(-62, -72, 56, 46, fill=m, glow=(7, A("#cfd8ff", 45)))
    r.ell(10, -52, 96, 54, fill=m)
    if coat.get("stripe"):
        for du in (-10, 20, 50):
            r.sh("rrect", du, -92, 12, 28, fill=coat["stripe"], adj=50, rot=15)
    r.path("M 95 -30 C 110 10 40 8 -40 4", fill="none", stroke=m, sw=22)
    r.path("M -40 4 C -60 3 -80 0 -88 -6", fill="none", stroke=coat.get("stripe") or darken(m, 0.15), sw=22)
    for s in (-1, 1):
        r.sh("tri", -62 + s * 28, -118, 34, 38, fill=m, rot=s * 16 - 6)
        r.sh("tri", -62 + s * 27, -113, 18, 22, fill=coat["inner"], rot=s * 16 - 6)
    r.ell(-62, -72, 56, 46, fill=m)
    if b != m:
        r.ell(-62, -56, 30, 18, fill=b)
    for s in (-1, 1):
        r.arc(-62 + s * 22, -78, 11, 5, color=INK if m != "#34333f" else "#d8d8e8", width=4)
    r.sh("tri", -62, -62, 10, 7, fill="#ff8a8a", flip="v")
    for s in (-1, 1):
        r.ell(-62 + s * 36, -60, 10, 6, fill=A(BLUSH, 55))


@register("animal_sleepy_cat", weight=0.9)
def gen_sleepy_cat(rng):
    c = Canvas()
    night = rng.choice(["#141b3d", "#1d1a3f", "#0f2236", "#2a1d45"])
    c.bg(lin(90, night, lighten(night, 0.18)))
    mx = rng.choice([180, 300, 660, 780])
    det = [moon(c, rng, mx, rng.randint(100, 140), rng.randint(50, 65))]
    stars(c, rng, 8, 330, avoid=(mx, 120, 110))
    det.append("twinkling stars")
    coat = rng.choice([k for k in CAT_COATS if k["main"] != "#34333f"] + [CAT_COATS[3]])
    seat = rng.choice(["cushion", "cloud", "rooftop"])
    x = rng.randint(400, 560)
    s = rng.uniform(1.25, 1.45)
    if seat == "cushion":
        col = rng.choice(["#e86f8a", "#7f8cf0", "#f2b950", "#5fbfa6", "#c77dff"])
        c.ell(480, 520, 700, 90, fill="#2c2850")
        c.shape_c("rrect", x, 450, 300 * s, 70 * s, fill=lin(90, lighten(col, 0.2), col), adj=50)
        c.ell(x, 440 - 18 * s, 140 * s, 16 * s, fill=A(WHITE, 25))
        y = 450 - 22 * s
        cw = ['pink', 'periwinkle', 'mustard', 'teal', 'purple'][['#e86f8a', '#7f8cf0', '#f2b950', '#5fbfa6', '#c77dff'].index(col)]
        where = f"on a {rng.choice(['soft ', 'plump ', ''])}{cw} cushion"
    elif seat == "cloud":
        y = 420
        c.shape_c("cloud", x - 10, 440, 340 * s, 140 * s, fill=lin(90, "#ffffff", "#c9d3f2"))
        where = "on a fluffy cloud"
    else:
        roof = rng.choice(["#8a4a4a", "#4a5a8a", "#6a4a7a"])
        c.rect(780, 330, 60, 90, fill=darken(roof, 0.1))
        c.poly([(-10, 430), (980, 400), (980, 545), (-10, 545)], fill=roof)
        for k in range(5):
            c.line(-10, 452 + 20 * k, 980, 422 + 20 * k + 5 * k, color=A(darken(roof, 0.2), 70), width=3)
        y = 432 - 30 * (x / 990) + 5
        where = "on a rooftop"
    draw_sleepy_cat(Rig(c, x, y, s, m=rng.random() < 0.5), coat)
    subj = f"{coat['word']} cat curled up asleep {where} under the night sky"
    subj = rng.choice(["cute sleepy ", "sleeping ", "cosy ", ""]) + subj
    return make_prompt(rng, subj, det, rng.choice(["flat vector", "kawaii", "dreamy", None]),
                       rng.choice(["a sleeping cat under the moon", "sleepy kitty at night"])), c.dsl()
