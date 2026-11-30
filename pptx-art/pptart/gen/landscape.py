"""Compositional landscapes: sky (time of day) x terrain x foreground subjects x style.

Atmospheric perspective: far layers are mixed toward the horizon colour,
near layers get darker / more saturated. Everything is drawn back to front.
"""
import math

from .common import (A, Canvas, darken, hill_path, lighten, lin, mix, rad, register,
                     ridge_points, smooth_path, make_prompt, shift_hue, join_list)

# time of day -> sky stops (top..horizon), sun/moon colour, ground tint, words
SKIES = {
    "day": dict(stops=["#4a90d9", "#8cc4f0", "#d6eefc"], body="#fff6d5", night=False,
                land="#3f7a4f", words=["sunny", "bright daytime", "clear blue sky"]),
    "sunset": dict(stops=["#2d1b4e", "#8e3b6b", "#e8685a", "#ffc070"], body="#ffe3a3", night=False,
                   land="#3b2440", words=["sunset", "warm sunset", "golden hour"]),
    "dawn": dict(stops=["#5b7fbf", "#b9a3d0", "#f7c6b6", "#ffe8c2"], body="#fff1d6", night=False,
                 land="#4a5a78", words=["dawn", "soft pastel sunrise", "early morning"]),
    "dusk": dict(stops=["#0f1c3f", "#3b2f63", "#a05a8a", "#f2a07b"], body="#ffd6a0", night=False,
                 land="#1f1b38", words=["dusk", "twilight", "purple dusk"]),
    "night": dict(stops=["#050a1f", "#0f1d45", "#24386b"], body="#f4f1d0", night=True,
                  land="#0b1430", words=["night", "moonlit night", "starry night"]),
    "storm": dict(stops=["#2b2f3a", "#4b5262", "#7d8597"], body=None, night=False,
                  land="#2f3a36", words=["stormy", "moody overcast", "gloomy"]),
}


def sky(c, rng, tod, palette_shift=0):
    s = SKIES[tod]
    stops = [shift_hue(x, palette_shift) for x in s["stops"]]
    c.bg(lin(90, *stops))
    horizon = stops[-1]
    return stops, horizon


def stars(c, rng, n, ymax):
    for _ in range(n):
        x, y = rng.uniform(5, 955), rng.uniform(5, ymax)
        r = rng.choice([1, 1, 1.5, 2, 2.5])
        c.circle(x, y, r, fill=A("#ffffff", rng.randint(55, 100)))
    for _ in range(rng.randint(0, 3)):
        x, y = rng.uniform(30, 930), rng.uniform(15, ymax * 0.8)
        s = rng.uniform(10, 18)
        c.shape_c("star4", x, y, s, s, fill="#ffffff", glow=(6, A("#ffffff", 50)), adj=12)


def celestial(c, rng, tod, x, y, r):
    s = SKIES[tod]
    if s["body"] is None:
        return None
    if s["night"]:
        if rng.random() < 0.5:
            c.circle(x, y, r * 2.2, fill=A("#ffffff", 8), soft=r)
            c.circle(x, y, r, fill=s["body"], glow=(r * 0.6, A("#fff7c2", 40)))
            for _ in range(rng.randint(2, 3)):
                c.circle(x + rng.uniform(-0.5, 0.5) * r, y + rng.uniform(-0.5, 0.5) * r,
                         r * rng.uniform(0.1, 0.22), fill=A(darken(s["body"], 0.25), 45))
            return "a full moon"
        c.shape_c("moon", x, y, r * 1.1, r * 2, fill=s["body"], adj=rng.randint(30, 55),
                  rot=rng.randint(-30, 10), glow=(r * 0.4, A("#fff7c2", 40)))
        return "a crescent moon"
    c.circle(x, y, r * 2.6, fill=A(s["body"], 22), soft=r * 1.2)
    c.circle(x, y, r, fill=s["body"], glow=(r * 0.5, A(s["body"], 55)))
    return "a glowing sun" if tod != "day" else "a bright sun"


def clouds(c, rng, tod, n, ymax, colour=None):
    col = colour or {"day": "#ffffff", "sunset": "#ffb4a2", "dawn": "#ffffff", "dusk": "#c98bb0",
                     "night": "#3a4a7a", "storm": "#5a6170"}[tod]
    for _ in range(n):
        w = rng.uniform(140, 280)
        h = w * rng.uniform(0.35, 0.5)
        x, y = rng.uniform(-40, 900), rng.uniform(20, ymax)
        if rng.random() < 0.5:
            c.shape("cloud", x, y, w, h, fill=A(col, rng.randint(70, 95)))
        else:  # long soft streak
            c.ell(x + w / 2, y + h / 2, w * 0.8, h * 0.18, fill=A(col, rng.randint(35, 60)), soft=h * 0.15)


def aurora(c, rng):
    cols = rng.choice([["#3ef2a0", "#33c3ff"], ["#7cff8a", "#c86bff"], ["#2de2e6", "#a26bff"]])
    for i in range(3):
        y0 = rng.uniform(60, 160)
        pts = [(x, y0 + 50 * math.sin(x / rng.uniform(90, 160) + i)) for x in range(-20, 1000, 140)]
        d = smooth_path(pts)
        c.path(d, fill="none", stroke=A(cols[i % 2], 55), sw=rng.randint(26, 40), soft=18)
    return "green aurora" if cols[0] in ("#3ef2a0", "#7cff8a") else "a teal and violet aurora"


def birds(c, rng, colour, n):
    cx, cy = rng.uniform(150, 800), rng.uniform(80, 200)
    for _ in range(n):
        x, y, s = cx + rng.uniform(-120, 120), cy + rng.uniform(-50, 50), rng.uniform(7, 14)
        c.path(f"M{x - s:.0f} {y - s * 0.4:.0f} Q{x - s * 0.4:.0f} {y - s * 0.6:.0f} {x:.0f} {y:.0f} "
               f"Q{x + s * 0.4:.0f} {y - s * 0.6:.0f} {x + s:.0f} {y - s * 0.4:.0f}",
               fill="none", stroke=colour, sw=2)


# ------------------------------------------------------------- terrain layers
def mountain_layers(c, rng, horizon, near, n_layers, base, style, snow=False):
    for i in range(n_layers):
        t = (i + 1) / n_layers
        col = mix(horizon, near, 0.25 + 0.75 * t)
        y = base + i * rng.uniform(35, 60)
        amp = rng.uniform(140, 230) * (1.0 - 0.35 * t)
        pts = ridge_points(rng, y, amp, n=rng.randint(5, 8), jag=0.6)
        poly = pts + [(970, 545), (-10, 545)]
        kw = {}
        if style == "papercut":
            kw["shadow"] = (14, 4, A("#000000", 35))
        top = lighten(col, 0.08)
        c.poly(poly, fill=lin(90, top, col), **kw)
        if snow and i == 0:
            for (x0, y0), (x1, y1), (x2, y2) in zip(pts, pts[1:], pts[2:]):
                if y1 < y0 and y1 < y2 and (y + 10 - y1) > amp * 0.55:
                    f = 0.28
                    c.poly([(x1, y1), (x1 + (x2 - x1) * f, y1 + (y2 - y1) * f),
                            (x1 + (x2 - x1) * f * 0.5, y1 + (y2 - y1) * f * 0.8),
                            (x1, y1 + (y2 - y1) * f * 0.6),
                            (x1 + (x0 - x1) * f * 0.5, y1 + (y0 - y1) * f * 0.85),
                            (x1 + (x0 - x1) * f, y1 + (y0 - y1) * f)], fill=A("#f4f8ff", 92))
        if style == "misty" and i < n_layers - 1:
            c.rect(-10, y - 20, 980, 70, fill=A(horizon, 45), soft=30)
    return base + (n_layers - 1) * 45


def hill_layers(c, rng, horizon, near, n_layers, base, style):
    for i in range(n_layers):
        t = (i + 1) / n_layers
        col = mix(horizon, near, 0.3 + 0.7 * t)
        y = base + i * rng.uniform(45, 70)
        kw = {"shadow": (16, 4, A("#000000", 30))} if style == "papercut" else {}
        c.path(hill_path(rng, y, rng.uniform(30, 80), n=rng.randint(3, 5)), fill=col, **kw)
        if style == "misty" and i < n_layers - 1:
            c.rect(-10, y + 10, 980, 60, fill=A(horizon, 40), soft=30)
    return base + (n_layers - 1) * 55


def dunes(c, rng, horizon, sand, n_layers, base):
    for i in range(n_layers):
        t = (i + 1) / n_layers
        col = mix(horizon, sand, 0.35 + 0.65 * t)
        y = base + i * rng.uniform(40, 70)
        c.path(hill_path(rng, y, rng.uniform(30, 70), n=3), fill=lin(0, lighten(col, 0.12), darken(col, 0.12)))
    return base + (n_layers - 1) * 55


def sea(c, rng, tod, horizon, y, sun_x, deep):
    c.rect(-10, y, 980, 560 - y, fill=lin(90, mix(horizon, deep, 0.55), deep))
    # reflection of the sun / moon
    body = SKIES[tod]["body"]
    if body:
        for k in range(rng.randint(5, 8)):
            yy = y + 8 + k * rng.uniform(14, 22)
            w = rng.uniform(60, 140) * (1 - k * 0.06)
            c.rect(sun_x - w / 2 + rng.uniform(-15, 15), yy, w, 3, fill=A(body, 60 - k * 5))
    for _ in range(rng.randint(3, 6)):
        xx, yy = rng.uniform(0, 900), rng.uniform(y + 20, 520)
        c.rect(xx, yy, rng.uniform(30, 90), 2, fill=A("#ffffff", 25))


# ------------------------------------------------------------- foreground objects
def pine(c, x, ground, h, col, trunk=None):
    w = h * 0.42
    c.rect(x - h * 0.03, ground - h * 0.18, h * 0.06, h * 0.2, fill=trunk or darken(col, 0.3))
    for k in range(3):
        tw = w * (1 - k * 0.22)
        top = ground - h * (0.42 + k * 0.27) - h * 0.15
        c.shape("tri", x - tw / 2, top, tw, h * 0.45, fill=lighten(col, 0.05 * k))


def round_tree(c, x, ground, h, col):
    c.rect(x - h * 0.04, ground - h * 0.5, h * 0.08, h * 0.5, fill=darken(col, 0.45))
    c.circle(x, ground - h * 0.65, h * 0.32, fill=col)
    c.circle(x - h * 0.1, ground - h * 0.72, h * 0.16, fill=A(lighten(col, 0.25), 70))


def palm(c, x, ground, h, col):
    lean = h * 0.18
    c.path(f"M{x:.0f} {ground:.0f} Q{x + lean * 0.2:.0f} {ground - h * 0.5:.0f} {x + lean:.0f} {ground - h:.0f}",
           fill="none", stroke=col, sw=max(4, h * 0.05))
    tx, ty = x + lean, ground - h
    for ang in (-160, -125, -60, -20, -95):
        a = math.radians(ang)
        ex, ey = tx + math.cos(a) * h * 0.45, ty + math.sin(a) * h * 0.2 + h * 0.18
        mx, my = tx + math.cos(a) * h * 0.25, ty - h * 0.08
        c.path(f"M{tx:.0f} {ty:.0f} Q{mx:.0f} {my - h * 0.06:.0f} {ex:.0f} {ey:.0f} Q{mx:.0f} {my + h * 0.04:.0f} "
               f"{tx:.0f} {ty:.0f} Z", fill=col)


def cactus(c, x, ground, h, col):
    w = h * 0.16
    c.shape("rrect", x - w / 2, ground - h, w, h, fill=col, adj=50)
    c.shape("rrect", x - w * 1.9, ground - h * 0.62, w * 0.8, h * 0.32, fill=col, adj=50)
    c.rect(x - w * 1.5, ground - h * 0.38, w * 1.2, w * 0.55, fill=col)
    c.shape("rrect", x + w * 1.1, ground - h * 0.75, w * 0.8, h * 0.3, fill=col, adj=50)
    c.rect(x + w * 0.3, ground - h * 0.52, w * 1.2, w * 0.55, fill=col)


def cabin(c, x, ground, s, wall, roof, night):
    w, h = s, s * 0.6
    if night:
        c.circle(x + w * 0.3, ground - h * 0.45, s * 0.5, fill=A("#ffcf70", 18), soft=s * 0.25)
    c.rect(x, ground - h, w, h, fill=wall)
    c.shape("tri", x - w * 0.12, ground - h - s * 0.45, w * 1.24, s * 0.46, fill=roof)
    c.rect(x + w * 0.68, ground - h - s * 0.42, w * 0.12, s * 0.22, fill=darken(wall, 0.3))
    win = "#ffd27a" if night else lighten(wall, 0.45)
    c.rect(x + w * 0.15, ground - h * 0.7, w * 0.22, h * 0.3, fill=win, glow=(8, A("#ffd27a", 60)) if night else None)
    c.rect(x + w * 0.55, ground - h * 0.62, w * 0.2, h * 0.62, fill=darken(wall, 0.35))
    return "a cozy cabin with a glowing window" if night else "a little cabin"


def lighthouse(c, x, ground, h, night):
    w = h * 0.22
    c.poly([(x - w / 2, ground), (x + w / 2, ground), (x + w * 0.32, ground - h), (x - w * 0.32, ground - h)],
           fill="#f4f1ea")
    for k in range(3):
        y = ground - h * (0.2 + 0.28 * k)
        c.poly([(x - w * (0.47 - 0.05 * k), y), (x + w * (0.47 - 0.05 * k), y),
                (x + w * (0.44 - 0.05 * k), y - h * 0.11), (x - w * (0.44 - 0.05 * k), y - h * 0.11)], fill="#d64541")
    c.rect(x - w * 0.42, ground - h - 4, w * 0.84, 6, fill="#2b2d42")
    c.rect(x - w * 0.25, ground - h - h * 0.14, w * 0.5, h * 0.14, fill="#ffe8a3" if night else "#9fd3e6",
           glow=(14, A("#ffe08a", 70)) if night else None)
    c.shape("tri", x - w * 0.36, ground - h - h * 0.25, w * 0.72, h * 0.12, fill="#2b2d42")
    if night:
        bx, by = x, ground - h - h * 0.07
        c.poly([(bx, by - 6), (bx - 420, by - 70), (bx - 420, by + 40), (bx, by + 6)],
               fill=lin(180, A("#fff2b0", 0), A("#fff2b0", 45)))
    return "a lighthouse" + (" shining its beam" if night else "")


def sailboat(c, x, y, s, hull, sail):
    c.path(f"M{x - s * 0.6:.0f} {y:.0f} L{x + s * 0.6:.0f} {y:.0f} L{x + s * 0.42:.0f} {y + s * 0.2:.0f} "
           f"L{x - s * 0.42:.0f} {y + s * 0.2:.0f} Z", fill=hull)
    c.rect(x - 2, y - s * 1.1, 4, s * 1.1, fill=darken(hull, 0.2))
    c.poly([(x + 4, y - s * 1.05), (x + 4, y - s * 0.08), (x + s * 0.55, y - s * 0.08)], fill=sail)
    c.poly([(x - 4, y - s * 0.9), (x - 4, y - s * 0.08), (x - s * 0.4, y - s * 0.08)], fill=darken(sail, 0.08))
    return "a sailboat"


def windmill(c, x, ground, h, col, night):
    w = h * 0.3
    c.poly([(x - w / 2, ground), (x + w / 2, ground), (x + w * 0.3, ground - h), (x - w * 0.3, ground - h)], fill=col)
    c.shape("tri", x - w * 0.4, ground - h - w * 0.35, w * 0.8, w * 0.38, fill=darken(col, 0.3))
    c.rect(x - w * 0.12, ground - w * 0.5, w * 0.24, w * 0.5, fill=darken(col, 0.4))
    hx, hy = x, ground - h - w * 0.05
    base = 30 + hash((x, h)) % 40
    L = h * 0.55  # four blades: thin rects rotated about their own centres
    for k in range(4):
        a = base + 90 * k
        cx = hx + math.cos(math.radians(a)) * L / 2
        cy = hy + math.sin(math.radians(a)) * L / 2
        c.rect(cx - L / 2, cy - w * 0.09, L, w * 0.18, fill=lighten(col, 0.35), rot=a)
    c.circle(hx, hy, w * 0.1, fill=darken(col, 0.4))
    return "a windmill"


def campfire(c, x, ground, s):
    c.ell(x, ground, s * 1.6, s * 0.5, fill=A("#ff9a3c", 25), soft=s * 0.4)
    c.rect(x - s * 0.6, ground - s * 0.12, s * 1.2, s * 0.16, fill="#5a3825", rot=15)
    c.rect(x - s * 0.6, ground - s * 0.12, s * 1.2, s * 0.16, fill="#6b4430", rot=-15)
    c.shape("tear", x - s * 0.32, ground - s * 0.95, s * 0.64, s * 0.85, fill=lin(90, "#ffe066", "#ff6b1a"),
            rot=-45, glow=(s * 0.4, A("#ff8c1a", 55)))
    return "a crackling campfire"


def tent(c, x, ground, s, col):
    c.shape("tri", x - s / 2, ground - s * 0.7, s, s * 0.7, fill=col)
    c.shape("tri", x - s * 0.12, ground - s * 0.35, s * 0.24, s * 0.35, fill=darken(col, 0.45))
    return "a tent"


# ------------------------------------------------------------- generator
TOD_ADJ = {"day": ["sunny", "bright daytime", "summer day"], "sunset": ["sunset", "golden hour", "warm sunset"],
           "dawn": ["dawn", "early morning", "pastel sunrise"], "dusk": ["dusk", "twilight", "purple dusk"],
           "night": ["night", "moonlit", "starry night"], "storm": ["stormy", "moody overcast", "gloomy"]}
TOD_AT = {"day": ["on a sunny day", "under a clear blue sky", "in the daytime"],
          "sunset": ["at sunset", "at golden hour"], "dawn": ["at dawn", "at sunrise"],
          "dusk": ["at dusk", "at twilight"], "night": ["at night", "under the stars", "on a moonlit night"],
          "storm": ["under a stormy sky", "in a storm"]}
TREE_COLS = {"day": "#2f6b3e", "dawn": "#3b4f6e", "sunset": "#2a1a33", "dusk": "#1b1733",
             "night": "#0a1226", "storm": "#22302b"}


@register("land_scene", weight=6.0)
def gen(rng):
    c = Canvas()
    tod = rng.choices(list(SKIES), weights=[3, 3, 2, 2, 3, 1])[0]
    terrain = rng.choices(["mountains", "hills", "lake", "sea", "desert", "snowy"], weights=[3, 3, 2, 2, 1.5, 1.5])[0]
    style = rng.choices(["flat", "papercut", "misty"], weights=[3, 2, 2])[0]
    if terrain == "desert" and tod == "storm":
        tod = "sunset"
    if terrain == "snowy" and tod == "day":
        tod = rng.choice(["night", "dawn", "dusk"])
    hue_shift = rng.uniform(-18, 18)
    stops, horizon = sky(c, rng, tod, hue_shift)
    s = SKIES[tod]
    details = []

    # sky features
    if s["night"]:
        stars(c, rng, rng.randint(8, 18), 300)
        details.append("twinkling stars")
        if rng.random() < 0.35:
            details.append(aurora(c, rng))
    body_x = rng.uniform(140, 820)
    body_y = rng.uniform(90, 230) if tod not in ("sunset", "dawn") else rng.uniform(200, 290)
    if terrain == "sea" and tod in ("sunset", "dawn"):
        body_y = rng.uniform(230, 280)
    bd = celestial(c, rng, tod, body_x, body_y, rng.uniform(26, 60))
    if bd:
        details.append(bd)
    if tod == "storm" or rng.random() < 0.55:
        clouds(c, rng, tod, rng.randint(2, 5) + (3 if tod == "storm" else 0), 230)
        details.append("drifting clouds" if tod != "storm" else "heavy clouds")
    if tod == "storm" and rng.random() < 0.6:
        bx = rng.uniform(150, 800)
        c.shape("bolt", bx, 150, 70, 160, fill="#fff3a0", glow=(16, A("#fff3a0", 60)))
        details.append("a lightning bolt")

    near = {"day": "#1f4d2e", "dawn": "#2c3550", "sunset": "#2a1530", "dusk": "#14112a",
            "night": "#060b1c", "storm": "#1b2420"}[tod]
    near = shift_hue(near, hue_shift)
    land = shift_hue(s["land"], hue_shift)
    ground = 470

    if terrain == "mountains":
        mountain_layers(c, rng, horizon, near, rng.randint(3, 4), rng.uniform(290, 340), style)
        subj = "mountain range"
    elif terrain == "snowy":
        mountain_layers(c, rng, horizon, mix(near, "#5b6f9a", 0.4), rng.randint(2, 3), rng.uniform(300, 340), style, snow=True)
        c.path(hill_path(rng, 455, 30, n=3), fill=lin(90, "#e8eef8", "#b9c7dd"))
        subj = "snowy mountain landscape"
        details.append("snow-capped peaks")
        near = "#3e5a6e"
    elif terrain == "hills":
        hill_layers(c, rng, horizon, mix(land, near, 0.5), rng.randint(3, 4), rng.uniform(330, 380), style)
        subj = "rolling hills landscape"
    elif terrain == "desert":
        sand = rng.choice(["#d9893b", "#c9663a", "#e0a458"])
        if s["night"] or tod == "dusk":
            sand = mix(sand, near, 0.55)
        if rng.random() < 0.5:  # mesas
            for _ in range(rng.randint(1, 3)):
                mx, mw, mh = rng.uniform(50, 800), rng.uniform(120, 240), rng.uniform(60, 140)
                top = 380 - mh
                c.poly([(mx, 385), (mx + mw * 0.12, top), (mx + mw * 0.88, top), (mx + mw, 385)],
                       fill=mix(horizon, darken(sand, 0.25), 0.6))
            details.append("red rock mesas")
        dunes(c, rng, horizon, sand, rng.randint(2, 4), rng.uniform(370, 410))
        subj = "desert landscape"
        near = darken(sand, 0.55)
    elif terrain == "lake":
        n = rng.randint(2, 3)
        base = rng.uniform(260, 300)
        water_y = 380
        mountain_layers(c, rng, horizon, near, n, base, "flat")
        # cover the bottom with the lake, and mirror a faded version of the sky colour
        c.rect(-10, water_y, 980, 170, fill=lin(90, mix(horizon, near, 0.45), mix(stops[0], near, 0.4)))
        for k in range(6):
            yy = water_y + 12 + k * 22
            c.rect(rng.uniform(80, 500), yy, rng.uniform(80, 300), 2, fill=A("#ffffff", 22))
        if bd:
            c.ell(body_x, water_y + (water_y - body_y) * 0.35, 30, 6, fill=A(s["body"], 45), soft=4)
        subj = "mountain lake"
        details.append("a calm reflective lake")
        ground = 545
    else:  # sea
        sea_y = rng.uniform(300, 340)
        deep = mix(shift_hue("#0b3a66", hue_shift), near, 0.4)
        if rng.random() < 0.5:  # distant island
            ix = rng.uniform(80, 700)
            c.path(smooth_path([(ix, sea_y + 1), (ix + 60, sea_y - 40), (ix + 160, sea_y - 25), (ix + 240, sea_y + 1)]) + " Z",
                   fill=mix(horizon, near, 0.6))
            details.append("a distant island")
        sea(c, rng, tod, horizon, sea_y, body_x, deep)
        subj = "seascape"
        ground = 545

    # ---- foreground subjects
    tree_col = shift_hue(TREE_COLS[tod], hue_shift)
    if terrain in ("mountains", "hills", "snowy") or (terrain == "lake" and rng.random() < 0.8):
        fg_col = near if terrain != "snowy" else "#2b3d4f"
        # foreground ground strip
        if terrain != "lake":
            c.path(hill_path(rng, ground, 25, n=3), fill=fg_col)
            gy = ground + 10
        else:
            gy = 545
        kind = rng.choice(["pine", "pine", "round"]) if terrain != "snowy" else "pine"
        if terrain == "lake":
            kind = "pine"
        n_trees = rng.randint(2, 7)
        sides = rng.choice(["left", "right", "both", "spread"])
        xs = []
        for _ in range(n_trees):
            if sides == "left":
                xs.append(rng.uniform(-20, 330))
            elif sides == "right":
                xs.append(rng.uniform(630, 980))
            elif sides == "both":
                xs.append(rng.choice([rng.uniform(-20, 260), rng.uniform(700, 980)]))
            else:
                xs.append(rng.uniform(-20, 980))
        has_cabin = terrain in ("hills", "mountains", "snowy") and rng.random() < 0.4
        cabin_x = rng.uniform(380, 560)
        for x in sorted(xs, key=lambda _: rng.random()):
            if has_cabin and abs(x - cabin_x - 50) < 90:
                continue
            h = rng.uniform(90, 190) if terrain != "lake" else rng.uniform(120, 230)
            if kind == "pine":
                pine(c, x, gy, h, darken(tree_col, rng.uniform(0, 0.25)) if terrain != "snowy" else "#1d3b3a")
            else:
                round_tree(c, x, gy, h * 0.9, lighten(tree_col, rng.uniform(0, 0.2)))
        details.append(("pine trees" if kind == "pine" else "round trees") + (" on the shore" if terrain == "lake" else ""))
        if has_cabin:
            details.append(cabin(c, cabin_x, gy, rng.uniform(90, 130), rng.choice(["#8a5a3c", "#a0522d", "#6d4c41", "#c0392b"]),
                                 rng.choice(["#3e2723", "#2c3e50", "#5d4037"]), s["night"] or tod == "dusk"))
        elif rng.random() < 0.3 and terrain != "lake":
            fx = rng.uniform(360, 600)
            details.append(tent(c, fx, gy, rng.uniform(80, 110), rng.choice(["#e76f51", "#f4a261", "#2a9d8f"])))
            if s["night"] or tod == "dusk":
                details.append(campfire(c, fx + 90, gy, 28))
        elif rng.random() < 0.25 and terrain == "hills":
            details.append(windmill(c, rng.uniform(300, 650), gy, rng.uniform(120, 170), "#e9dcc9" if not s["night"] else "#2a3352", s["night"]))
    elif terrain == "desert":
        for _ in range(rng.randint(1, 4)):
            cactus(c, rng.uniform(40, 920), rng.uniform(500, 530), rng.uniform(70, 150), darken(near, 0.1) if tod != "day" else "#2f7d4a")
        details.append("saguaro cacti")
    elif terrain == "sea":
        r = rng.random()
        if r < 0.4:
            # beach with palms
            c.path(hill_path(rng, 480, 20, n=2), fill=lin(90, "#e9c98f", "#c8a46a") if tod == "day" else darken("#c8a46a", 0.55))
            for _ in range(rng.randint(1, 3)):
                palm(c, rng.choice([rng.uniform(30, 250), rng.uniform(700, 930)]), 500, rng.uniform(150, 230), tree_col)
            details.append("palm trees on a sandy beach")
        elif r < 0.75:
            details.append(sailboat(c, rng.uniform(200, 760), rng.uniform(380, 430), rng.uniform(50, 80),
                                    darken(near, 0.2), lighten(horizon, 0.5)))
        else:
            c.path(smooth_path([(560, 545), (640, 430), (760, 400), (900, 420), (980, 470)]) + " L980 545 Z", fill=near)
            details.append(lighthouse(c, rng.uniform(720, 840), 420, rng.uniform(130, 170), s["night"] or tod in ("dusk", "storm")))
    if not s["night"] and rng.random() < 0.35:
        birds(c, rng, darken(near, 0.2), rng.randint(3, 6))
        details.append("a flock of birds")

    adj_word = rng.choice(TOD_ADJ[tod])
    at_word = rng.choice(TOD_AT[tod])
    style_word = {"flat": rng.choice(["flat vector", "minimal flat", "flat illustration"]),
                  "papercut": rng.choice(["layered paper-cut", "papercut", "paper craft layered"]),
                  "misty": rng.choice(["misty layered", "atmospheric", "hazy"])}[style]
    subject = f"{subj} {at_word}" if rng.random() < 0.5 else f"{adj_word} {subj}"
    short = f"{adj_word} {subj}"
    prompt = make_prompt(rng, subject, details, style_word, short)
    return prompt, c.dsl()
