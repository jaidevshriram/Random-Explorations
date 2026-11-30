"""City, underwater / sea and seasonal / holiday scenes.

Generators: city_skyline, city_street, sea_underwater, sea_sailboat,
season_christmas_tree, season_snowman, season_halloween, season_fireworks,
season_rainbow, season_weather, season_party.
"""
from __future__ import annotations

import math

from .common import (Canvas, A, lin, rad, mix, lighten, darken, hsl, P,
                     smooth_path, make_prompt, register, color_name, join_list, article)

W, H = 960, 540


# ------------------------------------------------------------------ helpers
def pick(rng, items, weights=None):
    return rng.choices(items, weights=weights)[0] if weights else rng.choice(items)


def grad_at(stops, t):
    """Colour of an evenly spaced gradient (list of hex) at t in 0-1."""
    t = max(0.0, min(1.0, t))
    n = len(stops) - 1
    i = min(int(t * n), n - 1)
    return mix(stops[i], stops[i + 1], t * n - i)


def q_wave(y, amp, n, x0=-10, x1=970, bottom=545, up=True):
    """Smooth wave band of n quadratic humps, filled to the bottom."""
    seg = (x1 - x0) / n
    s = -1 if up else 1
    d = f"M{P(x0, y)}"
    for i in range(n):
        d += f" Q{P(x0 + seg * (i + 0.5), y + s * amp)} {P(x0 + seg * (i + 1), y)}"
        s = -s
    return d + f" L{P(x1, bottom)} L{P(x0, bottom)} Z"


def hill(rng, y, amp, n=3, bottom=545, x0=-10, x1=970):
    pts = [(x0 + (x1 - x0) * i / n, y - amp * rng.uniform(0.0, 1.0)) for i in range(n + 1)]
    return smooth_path(pts) + f" L{P(x1, bottom)} L{P(x0, bottom)} Z"


def stars(c, rng, n, ymax, col="#ffffff", twinkle=0, avoid=None):
    for _ in range(n):
        x, y = rng.randint(8, 952), rng.randint(6, ymax)
        if avoid and math.hypot(x - avoid[0], y - avoid[1]) < avoid[2]:
            continue
        r = rng.choice([1, 1, 2, 2, 3])
        c.ell(x, y, r, r, fill=A(col, rng.randint(45, 95)))
    for _ in range(twinkle):
        s = rng.randint(10, 20)
        c.shape_c("star4", rng.randint(30, 930), rng.randint(12, ymax), s, s, fill=col, adj=15,
                  glow=(4, A(col, 50)))


def halo(c, cx, cy, r, col, a=40):
    c.circle(cx, cy, r, fill=rad((A(col, a), 0), (A(col, 0), 70)))


def full_moon(c, cx, cy, r, col="#fdf1c7", craters=True, rng=None, glow_a=45):
    halo(c, cx, cy, r * 3, col, 30)
    c.circle(cx, cy, r, fill=rad(lighten(col, 0.6), col), glow=(r * 0.35, A(col, glow_a)))
    if craters and rng:
        for _ in range(2):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.15, 0.55) * r
            cr = r * rng.uniform(0.12, 0.22)
            c.circle(cx + d * math.cos(a), cy + d * math.sin(a), cr, fill=A(darken(col, 0.18), 45))


def crescent(c, cx, cy, r, col="#fdf1c7"):
    halo(c, cx, cy, r * 2.6, col, 25)
    c.shape_c("moon", cx, cy, r, r * 2, fill=lin(0, lighten(col, 0.4), col), adj=38,
              glow=(r * 0.3, A(col, 50)))


def cloud(c, cx, cy, w, col="#ffffff", alpha=100, soft=None, shade=None):
    h = w * 0.55
    fill = A(col, alpha) if not shade else lin(90, A(col, alpha), A(shade, alpha))
    c.shape_c("cloud", cx, cy, w, h, fill=fill, soft=soft)


def flat_cloud(c, cx, by, w, col="#ffffff", shade=None):
    """Icon-style cloud: pill base + two puffs (opaque)."""
    h = w * 0.34
    top = lighten(col, 0.1)
    bot = shade or darken(col, 0.08)
    c.circle(cx + w * 0.14, by - h * 0.95, w * 0.2, fill=lin(90, top, bot))
    c.circle(cx - w * 0.12, by - h * 0.9, w * 0.26, fill=lin(90, top, bot))
    c.shape("rrect", cx - w / 2, by - h, w, h, fill=lin(90, mix(top, bot, 0.5), bot), adj=50)


def arch_up(c, x, y, w, h, **kw):
    """Round-topped arch filling the visual box (x, y, w, h)."""
    c.shape("arch", x + w / 2 - h / 2, y + h / 2 - w / 2, h, w, rot=270, **kw)


def gull(c, x, y, s, col):
    c.path(f"M{P(x - s, y - s * 0.2)} Q{P(x - s * 0.5, y - s * 0.6)} {P(x, y)} "
           f"Q{P(x + s * 0.5, y - s * 0.6)} {P(x + s, y - s * 0.2)}", fill="none", stroke=col, sw=2)


def snowfall(c, rng, n, ymax=540, col="#ffffff"):
    for _ in range(n):
        r = rng.choice([2, 2, 3, 3, 4, 5])
        c.circle(rng.randint(6, 954), rng.randint(6, ymax), r, fill=A(col, rng.randint(55, 95)))


def an(word):
    return f"{article(word)} {word}"


def tod_at(rng, mode):
    """Time-of-day phrase usable after a noun: 'at night', 'on a sunny day'."""
    return rng.choice({
        "day": ["on a sunny day", "in the daytime", "on a clear day"],
        "sunset": ["at sunset", "at golden sunset", "at dusk"],
        "dusk": ["at twilight", "at dusk", "in the evening"],
        "night": ["at night", "at midnight", "by night"],
        "neon": ["at night"],
        "dawn": ["at dawn", "at sunrise", "in the early morning"],
    }[mode])


def tod_word(rng, mode):
    return rng.choice({
        "day": ["daytime", "sunny day", "bright day", "clear day"],
        "sunset": ["sunset", "golden sunset", "dusk"],
        "dusk": ["twilight", "dusk", "evening"],
        "night": ["night", "nighttime", "midnight"],
        "neon": ["night", "neon night"],
        "dawn": ["dawn", "sunrise", "early morning"],
    }[mode])


# ================================================================== CITY
SKIES = {
    "day": lambda rng: [hsl(rng.uniform(205, 218), 0.7, 0.5), hsl(200, 0.7, 0.75), hsl(195, 0.6, 0.9)],
    "sunset": lambda rng: [hsl(rng.uniform(255, 275), 0.45, 0.22), hsl(rng.uniform(330, 350), 0.55, 0.5),
                           hsl(rng.uniform(22, 32), 0.9, 0.6), hsl(42, 0.95, 0.75)],
    "dusk": lambda rng: [hsl(rng.uniform(225, 240), 0.55, 0.14), hsl(265, 0.35, 0.33),
                         hsl(rng.uniform(320, 340), 0.45, 0.58), hsl(25, 0.8, 0.78)],
    "night": lambda rng: [hsl(rng.uniform(222, 236), 0.6, 0.06), hsl(225, 0.5, 0.16), hsl(215, 0.45, 0.3)],
    "neon": lambda rng: [hsl(rng.uniform(255, 270), 0.8, 0.06), hsl(275, 0.6, 0.18), hsl(rng.uniform(310, 330), 0.7, 0.42)],
}


def _building_cols(rng, mode):
    if mode == "day":
        scheme = rng.choice(["glass", "warm", "mixed", "mono"])
        h0 = rng.uniform(195, 225)

        def f():
            if scheme == "glass":
                return hsl(h0 + rng.uniform(-15, 15), rng.uniform(0.25, 0.45), rng.uniform(0.38, 0.62))
            if scheme == "warm":
                return hsl(rng.uniform(15, 45), rng.uniform(0.25, 0.5), rng.uniform(0.5, 0.72))
            if scheme == "mono":
                return hsl(h0, 0.12, rng.uniform(0.4, 0.75))
            return rng.choice([hsl(h0, 0.35, rng.uniform(0.4, 0.6)), hsl(25, 0.35, rng.uniform(0.55, 0.72)),
                               hsl(170, 0.25, rng.uniform(0.45, 0.6)), hsl(0, 0, rng.uniform(0.6, 0.85))])
        return f, {"glass": "blue glass", "warm": "warm sandstone", "mixed": "colourful",
                   "mono": "grey"}[scheme]
    if mode == "sunset":
        return (lambda: hsl(rng.uniform(265, 300), rng.uniform(0.25, 0.4), rng.uniform(0.16, 0.28))), "purple"
    if mode == "dusk":
        return (lambda: hsl(rng.uniform(230, 255), rng.uniform(0.3, 0.45), rng.uniform(0.14, 0.24))), "indigo"
    if mode == "night":
        return (lambda: hsl(rng.uniform(218, 235), rng.uniform(0.3, 0.45), rng.uniform(0.13, 0.24))), "dark navy"
    return (lambda: hsl(rng.uniform(255, 280), rng.uniform(0.4, 0.6), rng.uniform(0.07, 0.13))), "dark violet"


def _draw_building(c, rng, x, w, top, base, col, mode, wincols, neon_cols, budget):
    """One front building with roof detail and a few windows. Returns tokens-ish line count used."""
    h = base - top
    used = 0
    roof = pick(rng, ["flat", "setback", "spire", "antenna", "dome", "slant", "flat"])
    hi, sh = lighten(col, 0.12), darken(col, 0.28)
    night = mode in ("night", "dusk", "neon", "sunset")
    # behind-body roof parts
    if roof == "dome" and w > 50:
        c.ell(x + w / 2, top, w * 0.32, w * 0.22, fill=lin(0, hi, sh))
        used += 1
    if roof == "setback" and h > 120:
        sw_ = w * rng.uniform(0.5, 0.75)
        sh_ = rng.uniform(25, 55)
        c.rect(x + (w - sw_) / 2, top - sh_, sw_, sh_ + 2, fill=lin(0, hi, sh))
        used += 1
        if rng.random() < 0.5:
            c.line(x + w / 2, top - sh_, x + w / 2, top - sh_ - rng.uniform(20, 45), color=sh, width=3)
            used += 1
    if roof == "spire":
        sw_ = w * rng.uniform(0.25, 0.45)
        c.shape("tri", x + (w - sw_) / 2, top - sw_ * 1.6, sw_, sw_ * 1.6 + 1, fill=lin(0, hi, sh))
        used += 1
    if roof == "antenna":
        ah = rng.uniform(25, 60)
        c.line(x + w * 0.5, top, x + w * 0.5, top - ah, color=sh, width=3)
        used += 1
        if night:
            c.circle(x + w * 0.5, top - ah, 3, fill="#ff4b4b", glow=(4, "#ff4b4b@60"))
            used += 1
    if roof == "slant":
        s = w * rng.uniform(0.2, 0.45)
        if rng.random() < 0.5:
            c.poly([(x, top + 1), (x, top - s), (x + w, top + 1)], fill=hi)
        else:
            c.poly([(x, top + 1), (x + w, top - s), (x + w, top + 1)], fill=sh)
        used += 1
    # body: two-tone facade
    style = rng.random()
    if mode == "day" and style < 0.35:
        fill = lin(90, lighten(col, 0.25), darken(col, 0.1))
    elif style < 0.45:
        split = rng.randint(55, 75)
        fill = lin(0, (hi, 0), (hi, split), (sh, split), (sh, 100))
    else:
        fill = lin(0, hi, sh)
    c.rect(x, top, w, h + 4, fill=fill)
    used += 1
    if neon_cols and rng.random() < 0.4:
        nc = rng.choice(neon_cols)
        c.line(x + 2, top, x + w - 2, top, color=nc, width=2, glow=(6, A(nc, 70)))
        used += 1
    # windows
    if budget <= 0:
        return used
    m = max(6, w * 0.12)
    if not night:
        wc = A(lighten(col, 0.6), rng.randint(35, 55))
        if rng.random() < 0.5:   # vertical ribbons
            k = 2 if w < 120 else 3
            gap = (w - 2 * m) / (2 * k - 1)
            for i in range(k):
                c.rect(x + m + i * 2 * gap, top + m, gap, h - m, fill=wc)
            used += k
        else:                    # horizontal bands
            k = min(3, max(2, int(h // 90)))
            step = (h - m) / k
            for i in range(k):
                c.rect(x + m * 0.7, top + m + i * step, w - 1.4 * m, step * 0.4, fill=wc)
            used += k
    else:
        cols = max(2, int((w - 2 * m) // 16))
        rows = max(3, int((h - m) // 22))
        cw = (w - 2 * m) / cols
        rh = 22
        k = rng.randint(2, 3)
        if rng.random() < 0.35 and h > 140:
            wc = rng.choice(wincols)
            c.rect(x + w * rng.uniform(0.25, 0.6), top + m, max(8, w * 0.1), h - m,
                   fill=lin(90, A(wc, 85), A(wc, 15)))
            return used + 1
        cells = rng.sample([(i, j) for i in range(cols) for j in range(min(rows, 12))], min(k, cols * min(rows, 12)))
        wc = rng.choice(wincols)
        for (i, j) in cells:
            c.rect(x + m + i * cw + cw * 0.2, top + m + j * rh, cw * 0.6, rh * 0.55,
                   fill=A(wc, rng.randint(75, 100)), glow=(3, A(wc, 40)) if mode == "neon" else None)
        used += len(cells)
        if rng.random() < 0.2 and h > 120:   # a dim lit ribbon
            c.rect(x + m, top + m + rows * 0.5 * rh, w - 2 * m, 4, fill=A(wc, 35))
            used += 1
    return used


@register("city_skyline", weight=1.4)
def gen_city_skyline(rng):
    c = Canvas()
    mode = pick(rng, ["day", "sunset", "dusk", "night", "neon"], [3, 3, 2, 3, 2])
    water = rng.random() < 0.5
    horizon = rng.randint(375, 420) if water else rng.randint(455, 500)
    sky = SKIES[mode](rng)
    c.bg(lin(90, *sky))
    details, extras = [], []

    sun_x = rng.randint(220, 740)
    # sky objects
    if mode == "day":
        sx, sy = rng.choice([rng.randint(90, 250), rng.randint(710, 870)]), rng.randint(70, 130)
        c.circle(sx, sy, 34, fill="#fff6d0", glow=(30, "#fff2b0@55"))
        for _ in range(rng.randint(1, 2)):
            cloud(c, rng.randint(60, 900), rng.randint(60, 200), rng.randint(120, 220), "#ffffff", 90)
        details += ["a bright sun", "fluffy clouds"]
    elif mode == "sunset":
        r = rng.randint(55, 85)
        sy = horizon * rng.uniform(0.38, 0.5)
        halo(c, sun_x, sy, r * 3.5, "#ffd27a", 55)
        c.circle(sun_x, sy, r, fill=lin(90, "#fff1a8", "#ff9e57"), glow=(25, "#ffb36b@50"))
        for _ in range(rng.randint(1, 2)):
            cy = rng.randint(70, 230)
            c.shape_c("rrect", rng.randint(80, 880), cy, rng.randint(160, 320), rng.randint(8, 14),
                      fill=A(hsl(340, 0.5, 0.65), 55), adj=50, soft=4)
        details += ["a huge setting sun", "a warm orange and purple sky"]
    elif mode == "dusk":
        crescent(c, rng.randint(120, 840), rng.randint(70, 140), rng.randint(22, 32))
        stars(c, rng, rng.randint(4, 6), 200)
        details += ["a crescent moon", "first stars"]
    elif mode == "night":
        stars(c, rng, rng.randint(3, 5), horizon - 150, twinkle=rng.randint(0, 1))
        mx, my = rng.randint(100, 860), rng.randint(70, 130)
        full_moon(c, mx, my, rng.randint(28, 42), rng=rng)
        details += ["a glowing full moon", "a starry sky", "lit windows"]
    else:  # neon
        stars(c, rng, rng.randint(3, 5), 200, col="#ffd6ff")
        r = rng.randint(80, 115)
        cy = horizon * rng.uniform(0.38, 0.48)
        c.circle(sun_x, cy, r, fill=lin(90, "#ffe66d", "#ff6c8f", "#c03bff"), glow=(30, "#ff3fa4@45"))
        for i in range(3):
            y = cy + r * (0.15 + 0.25 * i)
            c.rect(sun_x - r - 2, y, 2 * r + 4, 4 + i * 3, fill=grad_at(sky, y / horizon * 0.95))
        details += ["a striped synthwave sun", "neon pink and cyan glow", "a purple sky"]

    # far skyline: one stepped polygon
    hazecol = {"day": mix(sky[-1], sky[0], 0.35), "sunset": hsl(rng.uniform(310, 335), 0.3, 0.45),
               "dusk": hsl(rng.uniform(250, 270), 0.3, 0.36), "night": hsl(225, 0.35, 0.2),
               "neon": hsl(275, 0.5, 0.2)}[mode]
    pts, x = [(-5, horizon + 2)], -5
    while x < 965:
        bw = min(rng.randint(100, 190), 965 - x)
        top = horizon - rng.randint(60, 200)
        pts += [(x, top), (x + bw, top)]
        x += bw
    pts += [(965, horizon + 2)]
    c.poly(pts, fill=hazecol if mode != "day" else A(hazecol, 85))

    # front buildings
    colf, cword = _building_cols(rng, mode)
    wincols = {"day": ["#ffffff"], "sunset": ["#ffd27a", "#ffb35c"], "dusk": ["#ffd88a", "#ffe9b3"],
               "night": ["#ffd36e", "#ffe7a3", "#9fd8ff"], "neon": ["#2de2e6", "#ff3fa4", "#f9f871"]}[mode]
    neon_cols = ["#2de2e6", "#ff3fa4", "#b967ff"] if mode == "neon" else None
    xs, x = [], rng.randint(-30, 0)
    while x < 900:
        bw = rng.randint(110, 190)
        if 960 - (x + bw) < 80:
            bw = 975 - x
        gap = rng.choice([0, 0, rng.randint(10, 40)])
        xs.append((x, bw))
        x += bw + gap
    towers = set(rng.sample(range(len(xs)), min(len(xs), rng.randint(1, 3))))
    budget = 5
    refl = []
    for i, (bx, bw) in enumerate(xs):
        bh = horizon * (rng.uniform(0.58, 0.78) if i in towers else rng.uniform(0.22, 0.5))
        bh = max(70, min(horizon - 70, bh))
        top = horizon - bh
        col = colf()
        used = _draw_building(c, rng, bx, bw, top, horizon, col, mode, wincols, neon_cols, budget)
        budget -= used
        refl.append((bx, bw, top, col))
    if mode == "neon" and rng.random() < 0.8:
        bx, bw, top, _ = rng.choice([r for r in refl if 40 < r[0] < 860] or refl)
        nc = rng.choice(neon_cols)
        c.shape("rrect", bx + bw * 0.2, top + 30, bw * 0.6, 26, fill="none", stroke=nc, sw=3, adj=40,
                glow=(8, A(nc, 70)))
        details.append("a glowing neon sign")

    if water:
        wcol = {"day": hsl(205, 0.55, 0.45), "sunset": hsl(rng.uniform(290, 320), 0.3, 0.32),
                "dusk": hsl(250, 0.35, 0.25), "night": hsl(225, 0.45, 0.16), "neon": hsl(280, 0.5, 0.2)}[mode]
        c.rect(0, horizon, 960, 540 - horizon, fill=lin(90, wcol, darken(sky[0] if mode != "day" else wcol, 0.4)))
        # blurred reflection band of the towers
        dark = darken(refl[0][3], 0.15)
        c.rect(-20, horizon, 1000, rng.randint(70, 110), fill=lin(90, A(dark, 70), A(dark, 0)), soft=6)
        glint = {"day": "#ffffff", "sunset": "#ffd27a", "dusk": "#ffc9a8", "night": "#ffe7a3",
                 "neon": "#ff3fa4"}[mode]
        for _ in range(rng.randint(2, 3)):
            y = rng.randint(horizon + 8, 532)
            gx = sun_x if mode in ("sunset", "neon") and rng.random() < 0.6 else rng.randint(40, 920)
            ln = rng.randint(20, 90)
            c.line(gx - ln / 2, y, gx + ln / 2, y, color=A(glint, rng.randint(35, 75)), width=rng.choice([2, 3]))
        extras.append(rng.choice(["a reflection in the river", "a calm harbour reflecting the towers",
                                  "water reflections"]))
    else:
        gcol = darken(refl[0][3], 0.35) if mode != "day" else hsl(130, 0.25, 0.32)
        c.rect(0, horizon, 960, 540 - horizon, fill=lin(90, gcol, darken(gcol, 0.3)))
        if mode == "day" and rng.random() < 0.7:
            for _ in range(rng.randint(3, 4)):
                tx, r = rng.randint(10, 950), rng.randint(16, 26)
                c.circle(tx, horizon + 2, r, fill=lin(90, hsl(115, 0.4, 0.45), hsl(125, 0.45, 0.3)))
            extras.append("a row of round trees")
        elif mode != "day" and rng.random() < 0.45:
            lc = wincols[0]
            for k in range(rng.randint(3, 4)):
                lx = 60 + k * rng.randint(170, 220)
                if lx > 940:
                    break
                c.circle(lx, horizon + 14, 3, fill=lc, glow=(6, A(lc, 60)))
            extras.append("street lights")

    tod = tod_at(rng, mode)
    style = rng.choice(["flat vector", "minimalist", "modern flat", None, "vector illustration"])
    if mode == "neon":
        subj = rng.choice(["neon cyberpunk city skyline", "synthwave city skyline at night",
                           "cyberpunk skyline with neon lights"])
    else:
        subj = rng.choice([f"city skyline {tod}", f"{tod_word(rng, mode)} city skyline", f"skyline of {cword} skyscrapers {tod}",
                           f"downtown skyline {tod}"])
    short = {"day": "city skyline", "sunset": "city at sunset", "dusk": "city at dusk",
             "night": "city at night", "neon": "neon city"}[mode]
    return make_prompt(rng, subj, details + extras, style, short), c.dsl()


# ------------------------------------------------------------------ street
HOUSE_COLS = ["#f4a6a6", "#f7d794", "#9ad0c2", "#a3c4f3", "#cdb4db", "#ffcf99", "#b5e48c", "#f28482",
              "#84a59d", "#f6bd60", "#90dbf4", "#e5989b", "#ffd6a5", "#bde0fe", "#e76f51", "#2a9d8f"]


@register("city_street", weight=1.1)
def gen_city_street(rng):
    c = Canvas()
    mode = pick(rng, ["day", "sunset", "dusk"], [5, 2, 2])
    gy = rng.randint(440, 470)
    sky = {"day": [hsl(rng.uniform(195, 210), 0.65, 0.68), hsl(195, 0.6, 0.88)],
           "sunset": [hsl(20, 0.85, 0.7), hsl(40, 0.95, 0.85)],
           "dusk": [hsl(240, 0.45, 0.2), hsl(280, 0.35, 0.4), hsl(20, 0.6, 0.7)]}[mode]
    c.bg(lin(90, *sky))
    details = []
    if mode == "day":
        c.circle(rng.randint(80, 880), rng.randint(50, 90), 30, fill="#fff3c4", glow=(24, "#fff3c4@50"))
        for _ in range(rng.randint(1, 2)):
            cloud(c, rng.randint(80, 880), rng.randint(50, 130), rng.randint(110, 180), "#ffffff", 90)
        details.append(rng.choice(["a blue sky with clouds", "fluffy clouds"]))
    elif mode == "sunset":
        halo(c, rng.randint(200, 760), 140, 260, "#fff1c1", 60)
        details.append("a warm golden-hour sky")
    else:
        crescent(c, rng.randint(80, 880), rng.randint(50, 90), 20)
        stars(c, rng, 8, 150)
        details += ["a crescent moon", "glowing windows"]

    pal = rng.sample(HOUSE_COLS, 6)
    n = rng.choice([3, 3, 4])
    total = 960 + rng.randint(20, 60)
    ws = [rng.uniform(0.8, 1.25) for _ in range(n)]
    ws = [w / sum(ws) * total for w in ws]
    x = -rng.randint(10, 40)
    roofcol = rng.choice(["#5b4b5a", "#3d405b", "#8d5a4a", "#4a4e69", "#6d4c41"])
    trim = "#ffffff" if mode != "dusk" else "#e8e3f0"
    lit = "#ffd27a"
    glass = {"day": lin(90, "#d9f0ff", "#8fb8de"), "sunset": lin(90, "#ffe6b8", "#e9a77a"),
             "dusk": None}[mode]
    shade = 0.0 if mode == "day" else (0.15 if mode == "sunset" else 0.45)
    names = []
    wbudget = 4
    bounds = []
    for i in range(n):
        w = ws[i]
        col = darken(pal[i % len(pal)], shade)
        names.append(color_name(pal[i % len(pal)]))
        hh = rng.randint(200, 290)
        top = gy - hh
        roof = pick(rng, ["gable", "flat", "step", "mansard"], [4, 3, 2, 2])
        if roof == "gable":
            rh = w * rng.uniform(0.28, 0.4)
            c.poly([(x - 8, top + 2), (x + w / 2, top - rh), (x + w + 8, top + 2)], fill=darken(roofcol, shade * 0.5))
        elif roof == "step":
            s = w / 5
            c.poly([(x + 4, top + 2), (x + 4, top - s * 0.6), (x + s, top - s * 0.6), (x + s, top - s * 1.2),
                    (x + 2 * s, top - s * 1.2), (x + 2 * s, top - s * 1.8), (x + 3 * s, top - s * 1.8),
                    (x + 3 * s, top - s * 1.2), (x + 4 * s, top - s * 1.2), (x + 4 * s, top - s * 0.6),
                    (x + w - 4, top - s * 0.6), (x + w - 4, top + 2)], fill=col)
        elif roof == "mansard":
            c.shape("trap", x - 2, top - 34, w + 4, 36, fill=darken(roofcol, shade * 0.5), adj=22)
        c.rect(x, top, w, hh + 2, fill=col)
        if roof == "flat":
            c.rect(x - 4, top - 10, w + 8, 14, fill=trim if rng.random() < 0.5 else darken(col, 0.25))
        # windows: up to two rows of two/three
        cols_ = 2
        rows = 2 if hh > 235 and (n == 3 or wbudget > 0) else 1
        wbudget -= 2 * rows
        ww = min(46, w / (cols_ * 2))
        wh = ww * rng.uniform(1.3, 1.6)
        arch = rng.random() < 0.4
        for r in range(rows):
            wy = top + (hh - 95 - rows * wh) / (rows + 1) * (r + 1) + r * wh
            for k in range(cols_):
                wx = x + w * (k + 0.5) / cols_ - ww / 2
                if mode == "dusk":
                    g = A(lit, 100) if rng.random() < 0.6 else "#3a3f63"
                else:
                    g = glass
                if arch:
                    arch_up(c, wx, wy, ww, wh, fill=g, stroke=trim, sw=3)
                else:
                    c.rect(wx, wy, ww, wh, fill=g, stroke=trim, sw=3)
        # door
        dw, dh = min(52, w * 0.24), rng.randint(70, 88)
        dx = x + rng.choice([0.34, 0.5, 0.66]) * w - dw / 2
        dcol = rng.choice(["#2b2d42", "#6b2737", "#1d3557", "#2d6a4f", "#7f5539", "#ffffff"])
        arch_up(c, dx, gy - dh, dw, dh + 2, fill=dcol, stroke=trim, sw=3)
        x += w
        bounds.append(x)
    # pavement + road
    c.rect(0, gy, 960, 22, fill=lin(90, "#d8d2c8", "#b9b1a5") if mode != "dusk" else "#6c6880")
    road = "#4a4e5a" if mode != "dusk" else "#2b2d3e"
    c.rect(0, gy + 22, 960, 540 - gy - 22, fill=road)
    for k in range(3):
        c.rect(70 + k * 330, gy + 22 + (540 - gy - 22) / 2 - 3, 120, 6, fill=A("#ffffff", 70))
    extras = []
    if rng.random() < 0.45:
        spots = [b for b in bounds if 40 < b < 920]
        for tx in rng.sample(spots, min(len(spots), rng.randint(1, 2))):
            c.rect(tx - 4, gy - 60, 8, 62, fill="#6d4c41")
            c.circle(tx, gy - 80, rng.randint(32, 42), fill=lin(90, hsl(110, 0.45, 0.5), hsl(125, 0.5, 0.32)))
        extras.append("small street trees")
    elif mode == "dusk":
        spots = [b for b in bounds if 30 < b < 930]
        for lx in rng.sample(spots, min(len(spots), rng.randint(2, 3))):
            c.rect(lx - 2, gy - 120, 5, 122, fill="#22223b")
            c.circle(lx, gy - 124, 8, fill="#ffe7a3", glow=(14, "#ffd27a@60"))
        extras.append("glowing street lamps")
    names = list(dict.fromkeys(names))
    colours = join_list(names[:4])
    subj = rng.choice(["row of colourful townhouses", f"street of {colours} houses",
                       f"cosy street with {n} houses", "row of colourful terraced houses",
                       "row of pastel row houses"])
    if mode != "day":
        subj += rng.choice([f" {tod_at(rng, mode)}", f" in the {('evening' if mode == 'dusk' else 'sunset')} light"])
    style = rng.choice(["flat", "flat vector", "cute", "storybook", None])
    short = "colourful houses" if mode == "day" else "street at dusk"
    return make_prompt(rng, subj, details + extras + ["front doors"], style, short), c.dsl()


# ================================================================== SEA
def fish(c, x, y, L, col, face=1, eye=True, grad=True, stripes=0):
    h = L * 0.46
    tail_x = x - face * L * 0.45
    c.poly([(tail_x + face * L * 0.1, y), (tail_x - face * L * 0.28, y - h * 0.55),
            (tail_x - face * L * 0.22, y), (tail_x - face * L * 0.28, y + h * 0.55)], fill=darken(col, 0.12))
    c.ell(x, y, L / 2, h / 2, fill=lin(90, lighten(col, 0.25), darken(col, 0.12)) if grad else col)
    for s in range(stripes):
        sx = x + face * L * (0.18 - 0.28 * s)
        c.ell(sx, y, L * 0.05, h * 0.42, fill="#ffffff")
    if eye:
        c.circle(x + face * L * 0.27, y - h * 0.08, max(2, L * 0.05), fill="#1b1b2f")


@register("sea_underwater", weight=1.3)
def gen_sea_underwater(rng):
    c = Canvas()
    mode = pick(rng, ["reef", "deep"], [3, 2])
    details = []
    if mode == "reef":
        top, bot = hsl(rng.uniform(180, 195), 0.7, 0.55), hsl(rng.uniform(205, 220), 0.7, 0.22)
    else:
        top, bot = hsl(rng.uniform(205, 220), 0.7, 0.25), hsl(rng.uniform(230, 245), 0.7, 0.06)
    c.bg(lin(90, top, bot))
    # light rays
    nr = rng.randint(2, 3) if mode == "reef" else rng.randint(0, 2)
    for _ in range(nr):
        x0 = rng.randint(60, 900)
        w0, w1 = rng.randint(20, 50), rng.randint(90, 180)
        sk = rng.randint(-160, 160)
        c.poly([(x0 - w0, -5), (x0 + w0, -5), (x0 + sk + w1, 420), (x0 + sk - w1, 420)],
               fill=lin(90, A("#ffffff", rng.randint(18, 28)), A("#ffffff", 0)), soft=10)
    if nr:
        details.append("sun rays filtering down")
    # surface shimmer
    if mode == "reef" and rng.random() < 0.5:
        c.path(q_wave(18, 10, 4, bottom=-20), fill=A("#ffffff", 30))
    # sand
    sand = rng.choice(["#e9d8a6", "#f2dfb0", "#d9c49a"]) if mode == "reef" else hsl(220, 0.25, 0.2)
    c.path(hill(rng, rng.randint(470, 495), 40, 2), fill=lin(90, sand, darken(sand, 0.25)))
    floor = 490
    # seaweed / kelp
    kelp = rng.randint(2, 3)
    kc = [hsl(rng.uniform(95, 150), 0.55, 0.42) if mode == "reef" else hsl(rng.uniform(150, 175), 0.45, 0.3)
          for _ in range(2)]
    for _ in range(kelp):
        x = rng.randint(20, 940)
        ht = rng.randint(140, 300)
        sw_ = rng.randint(28, 50)
        y0 = floor + rng.randint(0, 25)
        d = (f"M{P(x, y0)} Q{P(x - sw_, y0 - ht * 0.33)} {P(x, y0 - ht * 0.5)} "
             f"Q{P(x + sw_, y0 - ht * 0.75)} {P(x + rng.randint(-10, 10), y0 - ht)}")
        c.path(d, fill="none", stroke=rng.choice(kc), sw=rng.randint(10, 15))
    details.append(rng.choice(["swaying seaweed", "green kelp", "seaweed"]))
    # coral
    if mode == "reef":
        cpal = ["#ff6f61", "#ff9a8b", "#f7b267", "#c77dff", "#ff5d8f", "#ffd166"]
        for _ in range(2):
            cx = rng.randint(60, 900)
            colr = rng.choice(cpal)
            kind = rng.choice(["tube", "brain", "branch", "fan", "fan"])
            if kind == "fan":
                r = rng.randint(70, 110)
                c.rect(cx - 4, floor - r * 0.3, 8, r * 0.3 + 12, fill=darken(colr, 0.2))
                c.shape("pie", cx - r, floor - r * 1.25, 2 * r, 2 * r, adj=[200, 340],
                        fill=rad((lighten(colr, 0.3), 30), (colr, 60), (darken(colr, 0.15), 100)))
            elif kind == "tube":
                for k in range(3):
                    th = rng.randint(55, 110)
                    c.shape("rrect", cx + k * 22 - 33, floor + 8 - th, 19, th + 10, fill=lin(0, lighten(colr, 0.2), colr), adj=50)
            elif kind == "brain":
                r = rng.randint(45, 65)
                c.shape("chord", cx - r, floor + 10 - r, 2 * r, 2 * r, adj=[180, 0],
                        fill=rad(lighten(colr, 0.35), colr))
                c.shape("chord", cx - r * 0.7, floor + 10 - r * 0.7, 1.4 * r, 1.4 * r, adj=[180, 0], fill="none",
                        stroke=A(darken(colr, 0.2), 60), sw=3)
            else:
                b = rng.randint(70, 100)
                d = (f"M{P(cx, floor + 10)} L{P(cx, floor - b * 0.5)} L{P(cx - b * 0.4, floor - b)} "
                     f"M{P(cx, floor - b * 0.5)} L{P(cx + b * 0.35, floor - b * 1.15)} "
                     f"M{P(cx + b * 0.12, floor - b * 0.8)} L{P(cx + b * 0.45, floor - b * 0.7)}")
                c.path(d, fill="none", stroke=colr, sw=12)
        details.append("colourful coral")
        if rng.random() < 0.6:
            s = rng.randint(30, 44)
            c.shape_c("star5", rng.randint(60, 900), rng.randint(500, 520), s, s, fill=rng.choice(["#ff8c42", "#ff595e"]),
                      adj=28, rot=rng.randint(0, 60))
            details.append("a starfish")
    else:
        for _ in range(2):
            r = rng.randint(30, 60)
            c.ell(rng.randint(40, 920), floor + 12, r, r * 0.55, fill=hsl(220, 0.2, 0.14))
    # fish school
    fcol = rng.choice(["#ffd166", "#ff9f1c", "#4cc9f0", "#f15bb5", "#9bf6ff", "#caffbf"])
    face = rng.choice([1, -1])
    nf = rng.randint(3, 4)
    sx, sy = rng.randint(220, 740), rng.randint(140, 300)
    for _ in range(nf):
        L = rng.randint(30, 46)
        fish(c, sx + rng.randint(-170, 170), sy + rng.randint(-70, 70), L, fcol, face, eye=False, grad=False)
    details.append(f"a school of {color_name(fcol)} fish")
    # feature fish or jellyfish
    if mode == "reef":
        L = rng.randint(80, 120)
        kind = rng.choice(["clown", "plain"])
        fx = rng.randint(160, 800)
        fy = rng.randint(250, 380)
        if kind == "clown":
            fish(c, fx, fy, L, "#ff7b25", -face, stripes=2)
            details.append("a clownfish")
        else:
            fc = rng.choice(["#4361ee", "#7209b7", "#06d6a0", "#ef476f"])
            fish(c, fx, fy, L, fc, -face)
            details.append(f"a big {color_name(fc)} fish")  # 'big' keeps the article valid
        if rng.random() < 0.3:
            fish(c, rng.randint(100, 860), rng.randint(120, 220), L * 0.7, rng.choice(["#ffd60a", "#3a86ff"]), face)
    nj = rng.randint(1, 2) if mode == "deep" else rng.choice([0, 0, 1])
    jc = rng.choice(["#ff8fd8", "#b28dff", "#7ae7ff", "#ffb3c6"])
    for _ in range(nj):
        jx, jy, r = rng.randint(120, 840), rng.randint(110, 280), rng.randint(28, 50)
        nt = 3 if r > 40 else 2
        for k in range(nt):
            tx = jx - r * 0.5 + k * r / (nt - 1)
            ln = r * rng.uniform(1.8, 2.8)
            d = (f"M{P(tx, jy)} Q{P(tx - 12, jy + ln * 0.33)} {P(tx, jy + ln * 0.6)} "
                 f"Q{P(tx + 12, jy + ln * 0.85)} {P(tx + rng.randint(-6, 6), jy + ln)}")
            c.path(d, fill="none", stroke=A(jc, 60), sw=3)
        c.path(f"M{P(jx - r, jy)} C{P(jx - r, jy - r * 1.35)} {P(jx + r, jy - r * 1.35)} {P(jx + r, jy)} "
               f"Q{P(jx, jy + r * 0.3)} {P(jx - r, jy)} Z",
               fill=lin(90, A(lighten(jc, 0.5), 85), A(jc, 60)), glow=(14, A(jc, 55)))
    if nj:
        details.append("glowing jellyfish" if nj > 1 else "a glowing jellyfish")
    # bubbles
    nb = 3
    bx = rng.randint(100, 860)
    for _ in range(nb):
        r = rng.randint(4, 12)
        c.circle(bx + rng.randint(-60, 60), rng.randint(40, 420), r, fill=A("#ffffff", 15), stroke=A("#ffffff", 70), sw=2)
    details.append("rising bubbles")
    subj = rng.choice(["coral reef underwater scene", "underwater scene", "tropical reef under the sea",
                       "ocean floor scene"]) if mode == "reef" else \
        rng.choice(["deep sea scene", "dark deep ocean scene", "deep underwater scene"])
    style = rng.choice(["flat vector", "flat", "cartoon", None, "modern flat"])
    short = "underwater reef" if mode == "reef" else "deep sea jellyfish"
    return make_prompt(rng, subj, details, style, short), c.dsl()


@register("sea_sailboat", weight=1.1)
def gen_sea_sailboat(rng):
    c = Canvas()
    mode = pick(rng, ["day", "sunset", "night", "dawn"], [3, 3, 2, 2])
    horizon = rng.randint(300, 350)
    sky = {"day": [hsl(205, 0.7, 0.55), hsl(195, 0.7, 0.85)],
           "sunset": [hsl(265, 0.4, 0.3), hsl(340, 0.55, 0.6), hsl(30, 0.95, 0.68)],
           "night": [hsl(230, 0.6, 0.07), hsl(225, 0.45, 0.25)],
           "dawn": [hsl(210, 0.45, 0.65), hsl(330, 0.5, 0.82), hsl(40, 0.9, 0.85)]}[mode]
    c.bg(lin(90, *sky))
    details = []
    lx = rng.randint(180, 780)
    if mode == "night":
        stars(c, rng, 7, horizon - 40, twinkle=1)
        full_moon(c, lx, rng.randint(80, 150), rng.randint(26, 36), rng=rng)
        glint = "#fff1c7"
        details += ["a full moon", "stars"]
    else:
        r = {"day": 34, "sunset": 70, "dawn": 55}[mode]
        sy = {"day": rng.randint(70, 120), "sunset": horizon - r * 0.3, "dawn": horizon - r * 0.55}[mode]
        scol = {"day": "#fff6d0", "sunset": "#ffc46b", "dawn": "#ffe3a3"}[mode]
        if mode != "day":
            halo(c, lx, sy, r * 3.5, scol, 50)
        c.circle(lx, sy, r, fill=rad(lighten(scol, 0.5), scol), glow=(20, A(scol, 50)))
        glint = scol
        details.append({"day": "a bright sun", "sunset": "a setting sun", "dawn": "the rising sun"}[mode])
        for _ in range(rng.randint(1, 3)):
            cc = "#ffffff" if mode == "day" else lighten(sky[1], 0.25)
            cloud(c, rng.randint(80, 880), rng.randint(50, horizon - 110), rng.randint(110, 200), cc, 85,
                  soft=3 if mode != "day" else None)
    # distant island
    if rng.random() < 0.5:
        ix, iw = rng.randint(40, 820), rng.randint(140, 260)
        icol = mix(sky[-1], "#1d3557" if mode != "night" else "#000000", 0.45)
        c.path(f"M{P(ix, horizon + 1)} Q{P(ix + iw * 0.3, horizon - rng.randint(30, 60))} {P(ix + iw * 0.55, horizon - 20)} "
               f"Q{P(ix + iw * 0.8, horizon - 34)} {P(ix + iw, horizon + 1)} Z", fill=icol)
        details.append("a distant island")
    # sea
    sea = {"day": hsl(200, 0.7, 0.42), "sunset": hsl(255, 0.35, 0.35), "night": hsl(225, 0.5, 0.14),
           "dawn": hsl(215, 0.4, 0.55)}[mode]
    c.rect(0, horizon, 960, 540 - horizon, fill=lin(90, lighten(sea, 0.15), darken(sea, 0.35)))
    for k in range(rng.randint(3, 5)):
        y = horizon + 6 + (k + rng.random()) * (540 - horizon) / 8 * 0.7
        ln = 20 + (y - horizon) * 0.5
        gx = lx + rng.randint(-30, 30)
        c.line(gx - ln / 2, y, gx + ln / 2, y, color=A(glint, rng.randint(45, 80)), width=3)
    # boat
    L = rng.randint(170, 260)
    bx = rng.choice([rng.randint(230, 380), rng.randint(560, 730)])
    by = rng.randint(horizon + 70, horizon + 120)
    face = rng.choice([1, -1])
    hull = rng.choice(["#ffffff", "#e63946", "#1d3557", "#f4a261", "#2a9d8f"])
    sail = rng.choice(["#ffffff", "#fff3e0", "#ffd6a5", "#e63946", "#f1faee"])
    if mode == "night":
        hull, sail = darken(hull, 0.45), darken(sail, 0.45)
    hh = L * 0.19
    mast_x = bx - face * L * 0.04
    mast_top = by - hh - L * rng.uniform(0.95, 1.2)
    boom = by - hh - L * 0.08
    c.ell(bx, by + 6, L * 0.55, 8, fill=A("#000000", 25), soft=6)
    c.rect(mast_x - 3, mast_top, 6, by - mast_top - hh + 2, fill="#5c4033")
    two = rng.random() < 0.7
    sw_ = L * 0.42
    s2 = False
    sail_fill = lin(0, lighten(sail, 0.2), darken(sail, 0.12)) if face == 1 else lin(0, darken(sail, 0.12), lighten(sail, 0.2))
    c.path(f"M{P(mast_x + face * 6, mast_top + 6)} Q{P(mast_x + face * sw_ * 0.85, mast_top + (boom - mast_top) * 0.55)} "
           f"{P(mast_x + face * sw_, boom)} L{P(mast_x + face * 6, boom)} Z", fill=sail_fill)
    if s2:
        c.poly([(mast_x + face * 10, boom - (boom - mast_top) * 0.35), (mast_x + face * sw_ * 0.68, boom - (boom - mast_top) * 0.35),
                (mast_x + face * sw_ * 0.6, boom - (boom - mast_top) * 0.2), (mast_x + face * 8, boom - (boom - mast_top) * 0.2)],
               fill=rng.choice(["#e63946", "#457b9d", "#f4a261"]))
    if two:
        c.path(f"M{P(mast_x - face * 6, mast_top + 14)} Q{P(mast_x - face * L * 0.28, mast_top + (boom - mast_top) * 0.6)} "
               f"{P(mast_x - face * L * 0.38, boom + 4)} L{P(mast_x - face * 6, boom + 4)} Z", fill=sail_fill)
    flag = rng.choice(["#e63946", "#ffb703", "#219ebc"])
    c.poly([(mast_x, mast_top), (mast_x - face * 26, mast_top + 7), (mast_x, mast_top + 14)], fill=flag)
    c.path(f"M{P(bx - L / 2, by - hh)} L{P(bx + L / 2, by - hh)} Q{P(bx + L * 0.4 * face, by)} {P(bx + L * 0.25 * face, by)} "
           f"L{P(bx - L * 0.32 * face, by)} Q{P(bx - L * 0.45 * face, by - hh * 0.3)} {P(bx - L / 2 * face, by - hh)} Z"
           if face == 1 else
           f"M{P(bx + L / 2, by - hh)} L{P(bx - L / 2, by - hh)} Q{P(bx - L * 0.4, by)} {P(bx - L * 0.25, by)} "
           f"L{P(bx + L * 0.32, by)} Q{P(bx + L * 0.45, by - hh * 0.3)} {P(bx + L / 2, by - hh)} Z",
           fill=lin(90, hull, darken(hull, 0.25)))
    stripe = rng.choice(["#ffffff", "#e63946", "#ffb703", "#1d3557"])
    if stripe != hull:
        c.rect(bx - L * 0.47, by - hh + 3, L * 0.94, 5, fill=stripe)
    # foreground waves
    fw = mix(sea, "#ffffff", 0.1)
    c.path(q_wave(by + 12, 10, rng.choice([6, 8])), fill=lin(90, A(fw, 85), darken(sea, 0.3)))
    if rng.random() < 0.6:
        c.path(q_wave(by + 50, 12, 5, up=False), fill=lin(90, darken(sea, 0.1), darken(sea, 0.45)))
    if mode != "night" and rng.random() < 0.7:
        gc = "#2b2d42" if mode == "day" else "#4a3b5c"
        for _ in range(rng.randint(2, 4)):
            gull(c, rng.randint(80, 880), rng.randint(60, horizon - 60), rng.randint(9, 16), gc)
        details.append("seagulls")
    sail_word = (color_name(sail) + " ") if mode != "night" else ""
    sails = f"two {sail_word}sails" if two else f"a single {sail_word}sail"
    subj = rng.choice([f"sailboat at sea {tod_at(rng, mode)}", f"little sailboat on the ocean {tod_at(rng, mode)}",
                       f"{tod_word(rng, mode)} seascape with a sailboat",
                       f"sailing boat with {an(color_name(hull if mode != 'night' else lighten(hull, 0.45)))} hull"])
    style = rng.choice(["flat vector", "minimal", "flat", None, "poster-style"])
    short = {"day": "sailboat", "sunset": "sailboat at sunset", "night": "boat under the moon",
             "dawn": "sailboat at dawn"}[mode]
    return make_prompt(rng, subj, details + [sails, "calm waves"], style, short), c.dsl()


# ================================================================== SEASONAL
ORN = ["#e63946", "#ffd166", "#4cc9f0", "#f72585", "#ffffff", "#ff9f1c", "#b5179e", "#90e0ef"]


def present(c, rng, x, y, w, h):
    col = rng.choice(["#e63946", "#2a9d8f", "#4361ee", "#f4a261", "#9d4edd", "#ffd166"])
    rib = rng.choice(["#ffd166", "#ffffff", "#e63946"]) if col not in ("#ffd166",) else "#e63946"
    c.rect(x, y, w, h, fill=lin(0, lighten(col, 0.1), darken(col, 0.15)))
    c.rect(x + w / 2 - 5, y, 10, h, fill=rib)
    c.rect(x - 3, y, w + 6, 12, fill=darken(col, 0.1))
    c.shape_c("heart", x + w / 2, y - 7, 24, 16, fill=rib, rot=180)
    return col


@register("season_christmas_tree", weight=1.1)
def gen_christmas_tree(rng):
    c = Canvas()
    mode = pick(rng, ["night", "indoor", "pastel"], [4, 3, 2])
    details = []
    if mode == "night":
        c.bg(lin(90, hsl(225, 0.55, 0.1), hsl(215, 0.45, 0.32)))
        stars(c, rng, 6, 260)
        if rng.random() < 0.5:
            crescent(c, rng.choice([110, 850]), 90, 24)
            details.append("a crescent moon")
        c.path(hill(rng, 450, 30, 2), fill=lin(90, "#f4f8ff", "#c6d4ea"))
        ground = 470
    elif mode == "indoor":
        wall = rng.choice(["#7a2e3a", "#2d4a3e", "#3d405b", "#5e3b56"])
        c.bg(lin(90, lighten(wall, 0.1), darken(wall, 0.2)))
        wx = rng.choice([70, 640])
        c.rect(wx, 70, 250, 230, fill=lin(90, "#0f1c3f", "#3b5b9a"), stroke="#f2e8cf", sw=12)
        c.line(wx + 125, 70, wx + 125, 300, color="#f2e8cf", width=8)
        c.line(wx, 185, wx + 250, 185, color="#f2e8cf", width=8)
        for _ in range(6):
            c.circle(wx + rng.randint(12, 238), rng.randint(82, 290), rng.choice([2, 3, 4]), fill=A("#ffffff", 85))
        c.circle(wx + rng.randint(30, 220), 110, 14, fill="#fdf1c7", glow=(8, "#fdf1c7@50"))
        c.rect(0, 440, 960, 100, fill=lin(90, "#a47148", "#6f4518"))
        c.rect(0, 436, 960, 8, fill=darken(wall, 0.35))
        ground = 470
        details += ["a snowy window"]
    else:
        bgc = rng.choice(["#fdf0d5", "#e8f1f2", "#fde2e4", "#e2ece9"])
        c.bg(bgc)
        c.circle(480, 290, 240, fill=darken(bgc, 0.06))
        ground = 480
        c.ell(480, ground + 6, 230, 18, fill=darken(bgc, 0.1))
    # tree
    cx = rng.randint(400, 560) if mode != "indoor" else (480 + (120 if wx < 400 else -120))
    tiers = rng.randint(3, 4)
    th_total = rng.randint(330, 370)
    top = ground - 40 - th_total
    base_w = rng.randint(300, 360)
    green = rng.choice([hsl(140, 0.5, 0.32), hsl(155, 0.45, 0.28), hsl(130, 0.4, 0.36)])
    c.rect(cx - 18, ground - 50, 36, 52, fill=lin(0, "#8b5a2b", "#5c3a1e"))
    tier_info = []
    for i in range(tiers):
        t0 = i / tiers
        yt = top + th_total * (t0 * 0.85)
        yb = top + th_total * ((i + 1) / tiers)
        hw = base_w / 2 * (0.45 + 0.55 * (i + 1) / tiers)
        tier_info.append((yt, yb, hw))
    for i, (yt, yb, hw) in reversed(list(enumerate(tier_info))):
        g = lighten(green, 0.04 * i)
        c.path(f"M{P(cx, yt)} L{P(cx + hw, yb)} Q{P(cx, yb + 22)} {P(cx - hw, yb)} Z",
               fill=lin(0, lighten(g, 0.12), darken(g, 0.18)))
    # garland
    gcol = rng.choice(["#ffd166", "#f1faee", "#e63946"])
    if rng.random() < 0.75:
        for (yt, yb, hw) in tier_info[1:]:
            ym = yt + (yb - yt) * 0.55
            hwm = hw * ((ym - yt) / (yb - yt))
            c.path(f"M{P(cx - hwm * 0.95, ym - 8)} Q{P(cx, ym + 26)} {P(cx + hwm * 0.95, ym - 16)}",
                   fill="none", stroke=gcol, sw=4)
        details.append(f"{color_name(gcol)} garlands")
    # ornaments
    no = rng.randint(5, 8)
    oc = rng.sample(ORN, 3)
    lights = rng.random() < 0.5
    for _ in range(no):
        i = rng.randrange(1 if tiers > 1 else 0, tiers)
        yt, yb, hw = tier_info[i]
        y = rng.uniform(yt + (yb - yt) * 0.35, yb - 6)
        half = hw * (y - yt) / (yb - yt) * 0.85
        x = cx + rng.uniform(-half, half)
        col = rng.choice(oc)
        if lights and rng.random() < 0.4:
            c.circle(x, y, 4, fill=lighten(col, 0.4), glow=(7, A(col, 70)))
        else:
            r = rng.randint(8, 12)
            c.circle(x, y, r, fill=rad(lighten(col, 0.55), col, darken(col, 0.2)))
    details.append(f"{join_list([color_name(o) for o in oc])} baubles")
    if lights:
        details.append("twinkling lights")
    sc = "#ffd60a"
    c.shape_c("star5", cx, top + 2, 56, 54, fill=lin(90, "#fff3b0", sc), glow=(16, A(sc, 60)))
    details.append("a glowing gold star on top")
    # presents
    if rng.random() < 0.8:
        k = rng.randint(1, 2)
        spots = [cx - base_w / 2 - 20, cx + base_w / 2 - 70, cx - 60][:k]
        for sx in spots:
            pw, ph = rng.randint(60, 90), rng.randint(45, 70)
            present(c, rng, sx, ground + 4 - ph, pw, ph)
        details.append("wrapped presents" if k > 1 else "a wrapped present")
    if mode == "night":
        snowfall(c, rng, rng.randint(6, 9))
        details.append("falling snow")
    elif mode == "pastel":
        for _ in range(rng.randint(4, 6)):
            s = rng.randint(10, 18)
            c.shape_c("star4", rng.randint(60, 900), rng.randint(40, 460), s, s, fill=A(rng.choice(oc), 80), adj=20)
        details.append("sparkles")
    subj = {"night": rng.choice(["Christmas tree in a snowy night", "decorated Christmas tree outdoors at night",
                                 "Christmas tree in the snow"]),
            "indoor": rng.choice(["Christmas tree in a cosy living room", "decorated Christmas tree by a window",
                                  "festive Christmas tree indoors"]),
            "pastel": rng.choice(["minimal Christmas tree card", "Christmas tree on a pastel background",
                                  "simple Christmas tree illustration"])}[mode]
    style = rng.choice(["flat vector", "flat", "festive", None, "holiday card"])
    return make_prompt(rng, subj, details, style, "christmas tree"), c.dsl()


@register("season_snowman", weight=1.0)
def gen_snowman(rng):
    c = Canvas()
    mode = pick(rng, ["night", "day"], [3, 2])
    details = []
    if mode == "night":
        c.bg(lin(90, hsl(232, 0.55, 0.08), hsl(222, 0.45, 0.3)))
        stars(c, rng, rng.randint(3, 5), 280, twinkle=rng.randint(0, 1))
        mx = rng.choice([rng.randint(90, 260), rng.randint(700, 870)])
        if rng.random() < 0.6:
            full_moon(c, mx, rng.randint(80, 130), rng.randint(30, 40), rng=rng)
            details.append("a full moon")
        else:
            crescent(c, mx, rng.randint(80, 120), 28)
            details.append("a crescent moon")
        snow = ["#e8f0ff", "#aebfe0"]
        far = hsl(225, 0.3, 0.45)
    else:
        c.bg(lin(90, hsl(205, 0.6, 0.62), hsl(200, 0.5, 0.9)))
        c.circle(rng.randint(100, 860), 80, 34, fill="#fff6d0", glow=(24, "#fff6d0@60"))
        snow = ["#ffffff", "#cfdff2"]
        far = hsl(205, 0.3, 0.8)
        details.append("a pale winter sky")
    c.path(hill(rng, 390, 50, 2), fill=far)
    # pines
    pc = hsl(170, 0.35, 0.18 if mode == "night" else 0.3)
    for _ in range(rng.randint(2, 3) if mode == "day" else 2):
        px, ph = rng.randint(20, 940), rng.randint(90, 160)
        py = rng.randint(400, 430)
        c.shape("tri", px - ph * 0.3, py - ph, ph * 0.6, ph, fill=lin(0, lighten(pc, 0.08), pc))
        c.shape("tri", px - ph * 0.16, py - ph - 4, ph * 0.32, ph * 0.55, fill=snow[0])
    details.append("snowy pine trees")
    c.path(hill(rng, 445, 35, 2), fill=lin(90, snow[0], snow[1]))
    # snowman
    sx = rng.randint(330, 630)
    gy = rng.randint(480, 500)
    r1 = rng.randint(70, 85)
    r2, r3 = r1 * 0.72, r1 * 0.5
    y1 = gy - r1
    y2 = y1 - r1 - r2 * 0.7
    y3 = y2 - r2 - r3 * 0.75
    body = rad("#ffffff", snow[0], snow[1])
    c.ell(sx, gy, r1 * 1.2, 14, fill=A(darken(snow[1], 0.2), 50), soft=6)
    arm = "#6d4c41"
    c.path(f"M{P(sx - r2 * 0.8, y2)} L{P(sx - r2 * 2.0, y2 - r2 * 0.7)} M{P(sx - r2 * 1.6, y2 - r2 * 0.45)} L{P(sx - r2 * 1.8, y2 - r2 * 0.95)}",
           fill="none", stroke=arm, sw=5)
    c.path(f"M{P(sx + r2 * 0.8, y2)} L{P(sx + r2 * 2.0, y2 - r2 * rng.uniform(-0.2, 0.7))}", fill="none", stroke=arm, sw=5)
    for (y, r) in ((y1, r1), (y2, r2), (y3, r3)):
        c.circle(sx, y, r, fill=body)
    scarf = rng.choice(["#e63946", "#2a9d8f", "#f4a261", "#4361ee", "#9d4edd"])
    c.shape("rrect", sx - r3 * 1.05, y3 + r3 * 0.72, r3 * 2.1, r3 * 0.42, fill=lin(90, lighten(scarf, 0.1), darken(scarf, 0.15)), adj=50)
    c.shape("rrect", sx + r3 * 0.2, y3 + r3 * 0.9, r3 * 0.42, r3 * 1.3, fill=darken(scarf, 0.08), adj=30, rot=-12)
    hat = rng.choice(["top", "beanie"])
    if hat == "top":
        c.rect(sx - r3 * 0.68, y3 - r3 * 1.75, r3 * 1.36, r3 * 1.05, fill=lin(0, "#3a3a4a", "#15151d"))
        c.rect(sx - r3 * 0.68, y3 - r3 * 0.95, r3 * 1.36, r3 * 0.2, fill=scarf)
        c.shape("rrect", sx - r3 * 1.05, y3 - r3 * 0.8, r3 * 2.1, r3 * 0.2, fill="#15151d", adj=50)
        details.append("a black top hat")
    else:
        c.shape("chord", sx - r3 * 0.95, y3 - r3 * 1.15, r3 * 1.9, r3 * 1.9, adj=[180, 0], fill=scarf)
        c.shape("rrect", sx - r3 * 1.0, y3 - r3 * 0.45, r3 * 2.0, r3 * 0.3, fill=lighten(scarf, 0.3), adj=50)
        c.circle(sx, y3 - r3 * 1.15, r3 * 0.22, fill="#ffffff")
        details.append(f"{an(color_name(scarf))} knitted hat")
    for dx in (-0.35, 0.35):
        c.circle(sx + dx * r3, y3 - r3 * 0.12, r3 * 0.1, fill="#1b1b2f")
    c.poly([(sx, y3 + r3 * 0.02), (sx + r3 * 0.95, y3 + r3 * 0.18), (sx, y3 + r3 * 0.26)], fill="#f77f00")
    for k in range(3):
        c.circle(sx, y2 - r2 * 0.45 + k * r2 * 0.42, r2 * 0.08, fill="#1b1b2f")
    details += [f"{an(color_name(scarf))} scarf", "a carrot nose", "stick arms"]
    snowfall(c, rng, rng.randint(4, 6))
    details.append("falling snowflakes")
    subj = rng.choice([f"snowman on a snowy {'night' if mode == 'night' else 'day'}", "cheerful snowman in a winter landscape",
                       f"snowman under a {'starry' if mode == 'night' else 'bright'} sky", "winter scene with a snowman"])
    style = rng.choice(["flat vector", "cute", "flat", None, "holiday"])
    return make_prompt(rng, subj, details, style, "snowman"), c.dsl()


def pumpkin(c, rng, x, gy, w, carved=False):
    h = w * rng.uniform(0.7, 0.85)
    cy = gy - h / 2
    o1, o2 = rng.choice([("#ff9f1c", "#d9480f"), ("#f8961e", "#c2410c"), ("#f77f00", "#b23a0b")])
    c.shape("rrect", x - w * 0.05, cy - h / 2 - h * 0.22, w * 0.1, h * 0.3, fill="#4f772d", adj=40, rot=rng.randint(-15, 15))
    c.ell(x - w * 0.22, cy, w * 0.28, h / 2, fill=o2)
    c.ell(x + w * 0.22, cy, w * 0.28, h / 2, fill=o2)
    c.ell(x, cy, w * 0.26, h / 2 * 1.02, fill=lin(0, lighten(o1, 0.12), o1))
    if carved:
        gl = rng.choice(["#fff07a", "#ffe066"])
        for sx in (-1, 1):
            c.shape("tri", x + sx * w * 0.17 - w * 0.1, cy - h * 0.3, w * 0.2, h * 0.22, fill=gl, glow=(3, A(gl, 50)))
        mw = w * 0.6
        c.shape("chord", x - mw / 2, cy - mw * 0.55, mw, mw * 0.9, adj=[0, 180], fill=gl, glow=(4, A(gl, 50)))


def bat(c, x, y, s, col):
    c.poly([(x, y - s * 0.15), (x - s * 0.3, y - s * 0.3), (x - s, y - s * 0.4), (x - s * 0.75, y), (x - s * 0.45, y - s * 0.05),
            (x, y + s * 0.3), (x + s * 0.45, y - s * 0.05), (x + s * 0.75, y), (x + s, y - s * 0.4), (x + s * 0.3, y - s * 0.3)],
           fill=col)


@register("season_halloween", weight=1.0)
def gen_halloween(rng):
    c = Canvas()
    pal = rng.choice(["purple", "orange", "teal"])
    sky = {"purple": [hsl(265, 0.5, 0.1), hsl(280, 0.45, 0.3), hsl(320, 0.45, 0.5)],
           "orange": [hsl(260, 0.45, 0.14), hsl(330, 0.45, 0.35), hsl(25, 0.85, 0.55)],
           "teal": [hsl(200, 0.6, 0.08), hsl(185, 0.45, 0.25), hsl(170, 0.35, 0.45)]}[pal]
    c.bg(lin(90, *sky))
    details = []
    stars(c, rng, rng.randint(2, 4), 220)
    mx, my, mr = rng.randint(180, 780), rng.randint(110, 160), rng.randint(60, 85)
    mcol = rng.choice(["#fff1c1", "#ffe8a3", "#f5f3ff"])
    full_moon(c, mx, my, mr, mcol, rng=rng, glow_a=55)
    details.append("a huge glowing full moon")
    sil = darken(sky[0], 0.5)
    # hill with house or tree
    c.path(hill(rng, 400, 60, 2), fill=mix(sky[1], sil, 0.6))
    feat = rng.choice(["house", "tree", "none"])
    if feat == "house":
        hx = rng.choice([rng.randint(80, 220), rng.randint(720, 840)])
        hy = 360
        c.poly([(hx - 60, hy), (hx - 60, hy - 70), (hx - 75, hy - 70), (hx - 5, hy - 130), (hx - 5, hy - 160),
                (hx + 10, hy - 190), (hx + 25, hy - 160), (hx + 25, hy - 110), (hx + 70, hy - 70), (hx + 60, hy - 70),
                (hx + 60, hy)], fill=mix(sky[1], sil, 0.75))
        for wx, wy in ((hx - 35, hy - 55), (hx + 5, hy - 140)):
            c.rect(wx, wy, 14, 18, fill="#ffd166", glow=(6, "#ffb703@60"))
        details.append("a haunted house on the hill")
    elif feat == "tree":
        tx = rng.choice([rng.randint(60, 200), rng.randint(760, 900)])
        tc = mix(sky[1], sil, 0.85)
        d = f"M{P(tx, 400)} L{P(tx, 300)} L{P(tx - 50, 240)} M{P(tx, 300)} L{P(tx + 40, 230)} L{P(tx + 70, 220)} M{P(tx - 25, 270)} L{P(tx - 70, 265)} M{P(tx + 25, 260)} L{P(tx + 30, 200)}"
        c.path(d, fill="none", stroke=tc, sw=9)
        details.append("a bare spooky tree")
    # gravestones
    if rng.random() < 0.5:
        gc = mix(sky[1], "#8d99ae", 0.4)
        for _ in range(2):
            gx, gw, gh = rng.randint(100, 860), rng.randint(36, 52), rng.randint(50, 75)
            arch_up(c, gx, 455 - gh, gw, gh, fill=lin(0, gc, darken(gc, 0.3)))
        details.append("gravestones")
    # foreground ground
    c.path(hill(rng, 470, 25, 2), fill=lin(90, sil, darken(sil, 0.4)))
    # pumpkins
    np_ = rng.choice([1, 1, 2, 2, 3])
    spots = sorted(rng.sample([170, 330, 480, 630, 790], np_))
    ncarved = 0
    for i, px in enumerate(spots):
        w = rng.randint(130, 180) if np_ == 1 else rng.randint(95, 150)
        carved = (i == 0) or (np_ == 2 and rng.random() < 0.4)
        ncarved += carved
        pumpkin(c, rng, px + rng.randint(-30, 30), 512 + rng.randint(-8, 8), w, carved)
    if np_ == 1:
        details.append("a glowing jack-o'-lantern")
    else:
        details.append({2: "two pumpkins", 3: "three pumpkins"}[np_] +
                       (", all carved with glowing faces" if ncarved == np_ else ", one carved into a glowing jack-o'-lantern"
                        if ncarved == 1 else ", two of them glowing jack-o'-lanterns"))
    # bats
    nb = rng.randint(2, 3)
    for _ in range(nb):
        s = rng.randint(26, 44)
        a = rng.uniform(0, 6.28)
        bx = mx + math.cos(a) * rng.uniform(mr * 1.1, mr * 2.8)
        by_ = my + math.sin(a) * rng.uniform(mr * 0.6, mr * 1.4)
        bat(c, bx, max(30, by_), s, "#140d1f")
    details.append("flying bats")
    subj = rng.choice(["Halloween night scene", "spooky Halloween scene", "Halloween scene with pumpkins under the moon" if np_ > 1 else "Halloween scene with a pumpkin under the moon",
                       "Halloween landscape"])
    style = rng.choice(["flat vector", "cartoon", None, "flat"])
    return make_prompt(rng, subj, details + [f"a {pal} sky" if pal != "orange" else "an orange and purple sky"], style,
                       "halloween night"), c.dsl()


FW_COLS = ["#ff4d6d", "#ffd166", "#4cc9f0", "#b5179e", "#80ffdb", "#ff9e00", "#f72585", "#ffffff", "#a0ff6a"]


def burst_lines(c, rng, cx, cy, r, col, n):
    halo(c, cx, cy, r * 1.4, col, 30)
    off = rng.uniform(0, 6.28)
    for i in range(n):
        a = off + 6.283 * i / n
        r0 = r * 0.22
        r1 = r * rng.uniform(0.85, 1.0)
        c.line(cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a),
               color=col, width=3)
    c.circle(cx, cy, 5, fill="#ffffff", glow=(10, A(col, 80)))


def burst_star(c, rng, cx, cy, r, col, col2):
    c.shape_c("star12", cx, cy, 2 * r, 2 * r, fill=rad(lighten(col, 0.6), col), adj=rng.randint(4, 8), glow=(10, A(col, 70)))
    c.shape_c("star12", cx, cy, 1.25 * r, 1.25 * r, fill=rad("#ffffff", col2), adj=rng.randint(5, 10), rot=15, glow=(6, A(col2, 70)))


def burst_ring(c, rng, cx, cy, r, col):
    halo(c, cx, cy, r * 1.3, col, 30)
    n = rng.randint(6, 8)
    for i in range(n):
        a = 6.283 * i / n
        c.circle(cx + r * math.cos(a), cy + r * math.sin(a), 5, fill=lighten(col, 0.45))
    c.shape_c("star8", cx, cy, r, r, fill=A(col, 80), adj=6)


@register("season_fireworks", weight=1.1)
def gen_fireworks(rng):
    c = Canvas()
    c.bg(lin(90, hsl(rng.uniform(230, 255), 0.6, 0.05), hsl(rng.uniform(240, 265), 0.5, 0.2)))
    stars(c, rng, rng.randint(3, 6), 300)
    details = []
    setting = pick(rng, ["river", "city", "hills"], [3, 3, 2])
    horizon = rng.randint(400, 450)
    nb = rng.choice([3, 3, 4])
    cols = rng.sample(FW_COLS, nb + 1)
    bursts = []
    xs = [int(120 + (720 * (i + 0.5) / nb)) + rng.randint(-50, 50) for i in range(nb)]
    nline = 0
    for i, x in enumerate(xs):
        r = rng.randint(70, 125)
        y = rng.randint(70 + r // 2, max(71 + r // 2, horizon - r - 70))
        kind = pick(rng, ["lines", "star", "ring"], [2, 5, 2]) if nline < 1 and nb == 3 else pick(rng, ["star", "ring"], [3, 1])
        if kind == "lines":
            nline += 1
        bursts.append((x + rng.randint(-25, 25), y, r, cols[i], kind))
    for (x, y, r, col, kind) in bursts:
        if rng.random() < 0.35:
            c.line(x + rng.randint(-15, 15), horizon - 10, x, y + r * 0.9, color=A(col, 35), width=2)
    for (x, y, r, col, kind) in bursts:
        if kind == "lines":
            burst_lines(c, rng, x, y, r, col, rng.randint(8, 10))
        elif kind == "star":
            burst_star(c, rng, x, y, r, col, rng.choice(cols))
        else:
            burst_ring(c, rng, x, y, r, col)
    names = list(dict.fromkeys(color_name(b[3]) for b in bursts))
    details.append(f"{join_list(names[:4])} bursts")
    sil = hsl(240, 0.4, 0.08)
    if setting in ("river", "city"):
        pts, x = [(-5, horizon + 1)], -5
        while x < 965:
            bw = rng.randint(70, 140)
            top = horizon - rng.randint(30, 130)
            pts += [(x, top), (x + bw, top)]
            x += bw
        pts.append((965, horizon + 1))
        c.poly(pts, fill=lin(90, hsl(245, 0.3, 0.22), sil))
        for _ in range(rng.randint(3, 6)):
            c.rect(rng.randint(10, 940), horizon - rng.randint(15, 100), 6, 8, fill=A("#ffd27a", rng.randint(60, 95)))
        details.append("a city skyline silhouette")
    else:
        c.path(hill(rng, horizon + 10, 50, 3), fill=lin(90, hsl(240, 0.3, 0.14), sil))
        details.append("dark hills")
    if setting == "river":
        c.rect(0, horizon, 960, 540 - horizon, fill=lin(90, hsl(240, 0.45, 0.14), hsl(240, 0.5, 0.05)))
        for (x, y, r, col, kind) in bursts:
            ry = horizon + (horizon - y) * 0.45
            c.ell(x, ry, r * 0.5, r * 0.35, fill=rad(A(col, 45), A(col, 0)), soft=8)
            for _ in range(1):
                yy = rng.randint(horizon + 10, 530)
                c.line(x - rng.randint(10, 40), yy, x + rng.randint(10, 40), yy, color=A(col, 60), width=2)
        details.append("reflections on the river")
    elif setting == "city":
        c.rect(0, horizon, 960, 540 - horizon, fill=sil)
    subj = rng.choice(["fireworks display over the city" if setting == "city" else "fireworks display over the hills",
                       "fireworks show at night", "New Year's Eve fireworks display",
                       "night sky full of fireworks"]) if setting != "river" else \
        rng.choice(["fireworks display over a river", "river at night with fireworks above the city",
                    "fireworks show reflected in the river"])
    style = rng.choice(["flat vector", "glowing", "festive", None, "vibrant"])
    return make_prompt(rng, subj, details, style, "fireworks"), c.dsl()


RAINBOW = ["#ff595e", "#ff924c", "#ffca3a", "#8ac926", "#1982c4", "#4267ac", "#6a4c93"]
RAINBOW_SOFT = ["#ffadad", "#ffd6a5", "#fdffb6", "#caffbf", "#9bf6ff", "#a0c4ff", "#bdb2ff"]


@register("season_rainbow", weight=1.0)
def gen_rainbow(rng):
    c = Canvas()
    soft = rng.random() < 0.4
    cols = RAINBOW_SOFT if soft else RAINBOW
    nb = rng.choice([5, 6, 7])
    if nb < 7:
        cols = [cols[i] for i in sorted(rng.sample(range(7), nb))]
    c.bg(lin(90, hsl(rng.uniform(195, 210), 0.55, 0.7), hsl(190, 0.45, 0.92)))
    details = []
    sx = rng.choice([110, 850])
    if rng.random() < 0.5:
        c.circle(sx, 90, 40, fill="#fff3c4", glow=(30, "#fff3c4@60"))
        details.append("the sun peeking out")
    cx = rng.randint(380, 580)
    base = rng.randint(400, 440)
    R = rng.randint(260, 330)
    band = R * rng.uniform(0.07, 0.1)
    for i, col in enumerate(cols):
        r = R - i * band
        c.shape("blkarc", cx - r, base - r, 2 * r, 2 * r, adj=[180, 0, (band + 1) / (2 * r) * 100], fill=col)
    # clouds at feet
    cc = "#ffffff"
    for fx in (cx - R + band * nb / 2, cx + R - band * nb / 2):
        w = rng.randint(170, 230)
        c.circle(fx - w * 0.18, base - 6, w * 0.2, fill=cc)
        c.circle(fx + w * 0.12, base - 14, w * 0.26, fill=cc)
        c.shape("rrect", fx - w / 2, base - 12, w, w * 0.28, fill=lin(90, cc, "#e3ecf5"), adj=50)
    # rain cloud still raining?
    if rng.random() < 0.4:
        rx = 960 - sx
        flat_cloud(c, rx, 150, 170, "#c9d3e0", "#9aa8bd")
        for k in range(5):
            c.shape_c("tear", rx - 60 + k * 30, 180 + (k % 2) * 22, 12, 12, fill="#6fa8dc", rot=315)
        details.append("a last rain cloud with drops")
    # hills
    c.path(hill(rng, 450, 40, 3), fill=lin(90, hsl(110, 0.45, 0.55), hsl(120, 0.45, 0.42)))
    c.path(hill(rng, 495, 30, 2), fill=lin(90, hsl(125, 0.5, 0.42), hsl(135, 0.5, 0.3)))
    if rng.random() < 0.5:
        fc = rng.choice(["#ffffff", "#ffd166", "#ff8fab"])
        for _ in range(rng.randint(5, 8)):
            fx, fy = rng.randint(20, 940), rng.randint(505, 530)
            c.circle(fx, fy, 5, fill=fc)
            c.circle(fx, fy, 2, fill="#ffb703")
        details.append("little flowers")
    else:
        px = rng.randint(200, 760)
        c.ell(px, 515, 70, 12, fill=lin(0, "#bfe3ff", "#7fb5e6"))
        details.append("a puddle")
    details += ["white clouds", "green hills"]
    subj = rng.choice([f"{'pastel ' if soft else ''}rainbow after the rain", f"{'soft pastel' if soft else 'bright'} rainbow over green hills",
                       "rainbow arching between two clouds", "sunny landscape with a rainbow"])
    style = rng.choice(["flat vector", "cute", "flat", None, "children's book"])
    return make_prompt(rng, subj, details, style, "rainbow"), c.dsl()


# ------------------------------------------------------------------ weather icons
def w_icon(c, rng, kind, cx, cy, s, night_bg=False):
    """Weather icon roughly within a box of size 2s centred at (cx, cy)."""
    sun_c = "#ffc93c"
    cl = "#ffffff" if not night_bg else "#e9edf5"
    if kind == "sun":
        c.shape_c("sun", cx, cy, s * 1.9, s * 1.9, fill=lin(90, "#ffe17a", "#ffa62b"), adj=25,
                  glow=(s * 0.08, A(sun_c, 45)))
        return
    if kind == "moon":
        c.shape_c("moon", cx - s * 0.1, cy, s * 0.9, s * 1.6, fill=lin(0, "#fff6c9", "#ffd56b"), adj=40, rot=-20,
                  glow=(s * 0.1, "#ffe9a8@50"))
        c.shape_c("star4", cx + s * 0.6, cy - s * 0.55, s * 0.3, s * 0.3, fill="#fff3c4", adj=18)
        return
    if kind in ("partly", "night_cloud"):
        if kind == "partly":
            c.circle(cx + s * 0.3, cy - s * 0.3, s * 0.55, fill=lin(90, "#ffe17a", "#ffa62b"), glow=(s * 0.15, A(sun_c, 45)))
        else:
            c.shape_c("moon", cx + s * 0.25, cy - s * 0.35, s * 0.55, s * 1.0, fill="#ffe08a", adj=40, rot=-20)
        flat_cloud(c, cx - s * 0.1, cy + s * 0.5, s * 1.6, cl, "#d5deea")
        return
    grey = kind in ("rain", "storm", "snow")
    ccol = {"rain": "#dfe6f0", "storm": "#9aa5b8", "snow": "#f2f6fb"}.get(kind, cl)
    shade = {"rain": "#aebdd2", "storm": "#6b778c", "snow": "#c3d2e6"}.get(kind, "#c3d0e0")
    if kind == "storm":
        c.shape_c("bolt", cx + s * 0.05, cy + s * 0.55, s * 0.6, s * 0.95, fill=lin(90, "#ffe066", "#ffb000"),
                  glow=(s * 0.12, "#ffd60a@60"))
    flat_cloud(c, cx, cy + s * 0.15, s * 1.8, ccol, shade)
    if kind == "rain":
        for k in range(3):
            c.shape_c("tear", cx - s * 0.45 + k * s * 0.45, cy + s * 0.5 + (k % 2) * s * 0.25, s * 0.22, s * 0.22,
                      fill=lin(90, "#7cc6fe", "#3a86ff"), rot=315)
    if kind == "snow":
        for k in range(3):
            c.shape_c("star6", cx - s * 0.45 + k * s * 0.45, cy + s * 0.6 + (k % 2) * s * 0.25, s * 0.34, s * 0.34,
                      fill="#7fb8ff", adj=26)
    return grey


W_NAMES = {"sun": "sunny", "moon": "clear night", "partly": "partly cloudy", "night_cloud": "cloudy night",
           "rain": "rainy", "storm": "thunderstorm", "snow": "snowy", "cloud": "cloudy"}


@register("season_weather", weight=1.0)
def gen_weather(rng):
    c = Canvas()
    layout = pick(rng, ["single", "row"], [1, 1])
    kinds_all = ["sun", "partly", "rain", "storm", "snow", "cloud", "moon", "night_cloud"]
    if layout == "single":
        kind = rng.choice(kinds_all)
        night = kind in ("moon", "night_cloud")
        if night:
            c.bg(lin(90, "#141e46", "#2c3f7a"))
            stars(c, rng, 8, 520)
        else:
            bgc = {"sun": ("#ffe8c2", "#ffb88c"), "partly": ("#bde0fe", "#e7f4ff"), "rain": ("#a7b8d6", "#dce6f2"),
                   "storm": ("#3d4a63", "#6c7a96"), "snow": ("#d7e9ff", "#f6fbff"), "cloud": ("#9ad0f5", "#e0f2ff")}[kind]
            c.bg(lin(90, *bgc))
        cx = rng.choice([480, 480, rng.randint(330, 630)])
        c.circle(cx, 270, 235, fill=A("#ffffff", 10))
        c.circle(cx, 270, 185, fill=A("#ffffff", 16))
        extra = []
        deco = "#ffffff" if kind not in ("sun",) else "#fff3c4"
        if kind in ("rain", "storm"):
            for _ in range(rng.randint(5, 7)):
                c.shape_c("tear", rng.randint(40, 920), rng.randint(40, 500), 12, 12, fill=A("#9ccfff", 60), rot=315)
            extra.append("raindrops falling in the background")
        elif kind == "snow":
            for _ in range(rng.randint(5, 7)):
                sz = rng.randint(14, 26)
                c.shape_c("star6", rng.randint(40, 920), rng.randint(40, 500), sz, sz, fill=A("#ffffff", 75), adj=20)
            extra.append("little snowflakes all around")
        elif kind in ("cloud", "partly"):
            for _ in range(2):
                cloud(c, rng.choice([rng.randint(90, 240), rng.randint(720, 870)]), rng.randint(80, 460),
                      rng.randint(110, 170), "#ffffff", 55)
            extra.append("faint clouds drifting behind")
        elif kind == "sun":
            for _ in range(rng.randint(3, 5)):
                sz = rng.randint(16, 30)
                c.shape_c("star4", rng.randint(60, 900), rng.randint(50, 490), sz, sz, fill=A(deco, 85), adj=18)
            extra.append("little sparkles")
        c.ell(cx, 470, 120, 14, fill=A("#000000", 12), soft=6)
        w_icon(c, rng, kind, cx, 250, rng.randint(140, 170), night)
        name = W_NAMES[kind]
        prompt = make_prompt(rng, f"{name} weather icon",
                             [rng.choice(["a soft gradient background", "a glossy flat look"]), "soft circular backdrop"] + extra,
                             rng.choice(["flat", "app-style", "minimal", None]), f"{name} icon")
        return prompt, c.dsl()
    n = rng.choice([3, 3, 4])
    kinds = [rng.choice(kinds_all[:6]) for _ in range(n)]
    dark = rng.random() < 0.4
    if dark:
        c.bg(lin(90, "#1b2a4a", "#3a2f63"))
        card, cstroke = A("#ffffff", 12), A("#ffffff", 25)
    else:
        bgp = rng.choice([("#a1c4fd", "#c2e9fb"), ("#fbc2eb", "#a6c1ee"), ("#84fab0", "#8fd3f4"), ("#fddb92", "#d1fdff")])
        c.bg(lin(rng.choice([0, 45, 90]), *bgp))
        card, cstroke = A("#ffffff", 30), A("#ffffff", 85)
    cw = 225 if n == 3 else 185
    gap = 45 if n == 3 else 32
    x0 = (960 - (n * cw + (n - 1) * gap)) / 2
    ch = cw * 1.4
    y0 = 270 - ch / 2
    for i, k in enumerate(kinds):
        x = x0 + i * (cw + gap)
        c.shape("rrect", x, y0, cw, ch, fill=card, stroke=cstroke, sw=2, adj=14,
                shadow=(18, 6, A("#000000", 18)))
        w_icon(c, rng, k, x + cw / 2, y0 + ch * 0.42, cw * 0.36, dark)
        c.shape("rrect", x + cw * 0.25, y0 + ch * 0.8, cw * 0.5, 8, fill=A("#ffffff", 70 if dark else 85), adj=50)
    names = [W_NAMES[k] for k in kinds]
    subj = rng.choice([f"set of {n} weather forecast cards", f"row of {n} weather icons on cards", "weather forecast widget"])
    prompt = make_prompt(rng, subj, [f"icons for {join_list(list(dict.fromkeys(names)))} weather",
                                     "a dark gradient background" if dark else "a pastel gradient background",
                                     "frosted glass cards"], rng.choice(["glassmorphism", "flat", "app UI", None]),
                         "weather forecast icons")
    return prompt, c.dsl()


# ------------------------------------------------------------------ party
PARTY = ["#ff595e", "#ffca3a", "#8ac926", "#1982c4", "#6a4c93", "#ff8fab", "#4cc9f0", "#f15bb5", "#ff924c"]


def balloon(c, x, y, r, col, sx, sy):
    hgt = r * 1.2
    c.path(f"M{P(x, y + hgt)} Q{P((x + sx) / 2 + 25, (y + hgt + sy) / 2)} {P(sx, sy)}", fill="none",
           stroke=A("#ffffff", 80) if False else "#8d99ae", sw=2)
    c.shape_c("tri", x, y + hgt + 4, 14, 10, fill=darken(col, 0.15))
    c.ell(x, y, r, hgt, fill=rad(lighten(col, 0.35), col, darken(col, 0.12)))
    c.ell(x - r * 0.4, y - hgt * 0.42, r * 0.17, hgt * 0.24, fill=A("#ffffff", 55), rot=25)


def confetti(c, rng, n, cols, ymax=540):
    for _ in range(n):
        col = rng.choice(cols)
        x, y = rng.randint(10, 950), rng.randint(10, ymax)
        k = rng.random()
        if k < 0.55:
            c.rect(x, y, rng.randint(6, 9), rng.randint(12, 16), fill=col, rot=rng.randint(0, 179))
        elif k < 0.85:
            c.circle(x, y, rng.randint(4, 6), fill=col)
        else:
            c.shape_c("star5", x, y, 16, 16, fill=col, rot=rng.randint(0, 70))


@register("season_party", weight=1.0)
def gen_party(rng):
    c = Canvas()
    dark = rng.random() < 0.35
    if dark:
        c.bg(lin(90, hsl(250, 0.45, 0.14), hsl(275, 0.4, 0.28)))
    else:
        c.bg(lin(90, *rng.choice([("#fff1e6", "#fde2e4"), ("#e0fbfc", "#fdf0d5"), ("#fef9ef", "#ffe5ec"),
                                  ("#f1f7ff", "#e8f7ee")])))
    cols = rng.sample(PARTY, 5)
    layout = pick(rng, ["balloons", "cake", "both"], [2, 2, 2])
    details = []
    # bunting
    if layout != "balloons" or rng.random() < 0.5:
        y0, sag = rng.randint(10, 40), rng.randint(40, 80)
        c.path(f"M{P(-10, y0)} Q{P(480, y0 + 2 * sag)} {P(970, y0)}", fill="none", stroke="#8d99ae", sw=2)
        nf = rng.randint(6, 8)
        for i in range(nf):
            t = (i + 0.5) / nf
            x = (1 - t) ** 2 * -10 + 2 * (1 - t) * t * 480 + t * t * 970
            y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * (y0 + 2 * sag) + t * t * y0
            dy = 2 * (1 - t) * (2 * sag) + 2 * t * (-2 * sag)
            dx = 2 * (1 - t) * 490 + 2 * t * 490
            ang = math.degrees(math.atan2(dy, dx))
            c.shape("tri", x - 18, y - 2, 36, 44, fill=cols[i % len(cols)], flip="v", rot=ang)
        details.append("colourful bunting")
    if layout in ("cake", "both"):
        cx = 480 if layout == "cake" else rng.choice([300, 660])
        base = 470
        c.ell(cx, base + 6, 190, 18, fill=A("#000000", 12))
        c.shape("rrect", cx - 180, base - 8, 360, 16, fill="#e9ecef", adj=50)
        tiers = rng.randint(1, 2)
        frost = rng.choice(["#ffffff", "#ffc8dd", "#bde0fe", "#fff3b0"])
        cake = rng.choice(["#f4a261", "#7f5539", "#ffafcc", "#cdb4db"])
        tops = []
        y = base - 8
        for t in range(tiers):
            w = 280 - t * 90
            h = 100 - t * 15
            y -= h
            c.shape("rrect", cx - w / 2, y, w, h, fill=lin(0, lighten(cake, 0.1), darken(cake, 0.12)), adj=10)
            c.path(f"M{P(cx - w / 2, y + 6)} L{P(cx + w / 2, y + 6)} L{P(cx + w / 2, y + 28)} "
                   f"Q{P(cx + w / 4, y + 46)} {P(cx, y + 26)} Q{P(cx - w / 4, y + 46)} {P(cx - w / 2, y + 28)} Z", fill=frost)
            c.shape("rrect", cx - w / 2, y, w, 12, fill=frost, adj=50)
            tops.append((y, w))
        ty, tw = tops[-1]
        nc = rng.randint(3, 5) if tiers == 1 else rng.randint(1, 3)
        for k in range(nc):
            kx = cx - tw * 0.3 + (tw * 0.6) * (k / max(1, nc - 1)) if nc > 1 else cx
            ccol = rng.choice(cols)
            c.rect(kx - 5, ty - 44, 10, 46, fill=lin(0, lighten(ccol, 0.3), ccol))
            c.shape_c("tear", kx, ty - 58, 16, 16, fill=rad("#fff7cc", "#ffb703"), rot=315, glow=(8, "#ffb703@60"))
        details.append(f"a {'two-tier ' if tiers == 2 else ''}birthday cake with {nc} lit candle{'s' if nc > 1 else ''}")
    if layout in ("balloons", "both"):
        nbal = rng.randint(3, 5) if layout == "balloons" else rng.randint(2, 3)
        if layout == "balloons":
            gx = rng.choice([480, rng.randint(300, 660)])
            xs = [gx + (i - (nbal - 1) / 2) * 95 + rng.randint(-15, 15) for i in range(nbal)]
            ys = [rng.randint(150, 260) for _ in range(nbal)]
            knot = (gx, 500)
        else:
            gx = 780 if cx < 480 else 180
            xs = [gx + (i - (nbal - 1) / 2) * 85 for i in range(nbal)]
            ys = [rng.randint(130, 230) for _ in range(nbal)]
            knot = (gx, 450)
        bcols = rng.sample(cols, nbal)
        for x, y, col in zip(xs, ys, bcols):
            balloon(c, x, y, rng.randint(52, 64), col, *knot)
        details.append(f"{join_list([color_name(b) for b in bcols])} balloons")
        if layout == "balloons" and rng.random() < 0.6:
            for k, (px, pw) in enumerate([(knot[0] - 170, 90), (knot[0] + 90, 80)]):
                present(c, rng, px, 540 - 80, pw, 70)
            details.append("gift boxes")
    confetti(c, rng, rng.randint(6, 9), cols)
    details.append("confetti")
    subj = rng.choice({
        "balloons": ["birthday balloons party scene", "balloon-filled birthday celebration", "festive balloon party",
                     "happy birthday balloons illustration"],
        "cake": ["birthday cake party scene", "birthday cake celebration", "happy birthday cake illustration"],
        "both": ["birthday party scene with cake and balloons", "cake-and-balloons birthday party",
                 "birthday celebration, cake and balloons"]}[layout])
    if dark:
        details.append("a dark purple background")
    style = rng.choice(["flat vector", "fun flat", "cheerful", None, "playful"])
    return make_prompt(rng, subj, details, style, "birthday party"), c.dsl()
