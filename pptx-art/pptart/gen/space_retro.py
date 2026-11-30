"""Space + retro/synthwave generators.

planets, nebulae/galaxies, rockets, moonscapes, orbit diagrams, UFOs, meteor
showers, synthwave sunsets, vaporwave scenes and 70s retro sunsets/rainbows.
"""
from __future__ import annotations

import math

from .common import (A, Canvas, P, article, clamp, color_name, darken, hill_path, hsl, lighten, lin,
                     make_prompt, mix, rad, register, ridge_points, shift_hue, smooth_path,
                     to_rgb)

W, H = 960, 540


# ------------------------------------------------------------------ helpers
def grad_at(stops, t):
    """Colour at t (0-1) of a list of (colour, pos 0-100) stops."""
    t *= 100
    if t <= stops[0][1]:
        return stops[0][0]
    for (c0, p0), (c1, p1) in zip(stops, stops[1:]):
        if t <= p1:
            return mix(c0, c1, (t - p0) / max(1e-6, p1 - p0))
    return stops[-1][0]


def lum(c):
    r, g, b = to_rgb(c)
    return 0.3 * r + 0.59 * g + 0.11 * b


def rot_pt(x, y, ang):
    a = math.radians(ang)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def seg_str(segs):
    out = []
    for cmd, pts in segs:
        out.append(cmd + " ".join(P(x, y) for x, y in pts) if pts else cmd)
    return " ".join(out)


def star_dots(c, rng, n, box=(0, 0, W, H), col="#ffffff", w=3, avoid=(), op=100):
    """Many tiny stars as one stroked path of near-zero-length segments (cheap)."""
    x0, y0, x1, y1 = box
    segs = []
    tries = 0
    while len(segs) < n and tries < n * 6:
        tries += 1
        x, y = rng.uniform(x0 + 4, x1 - 4), rng.uniform(y0 + 4, y1 - 4)
        if any((x - ax) ** 2 + (y - ay) ** 2 < (ar + 6) ** 2 for ax, ay, ar in avoid):
            continue
        segs.append(f"M{P(x, y)} L{P(x + 1, y)}")
    if segs:
        c.path(" ".join(segs), fill="none", stroke=A(col, op), sw=w)


def starfield(c, rng, n=18, box=(0, 0, W, H), avoid=(), sparkles=3, tint="#ffffff", glowc=None):
    star_dots(c, rng, int(n * 0.6), box, col=tint, w=2, avoid=avoid, op=75)
    star_dots(c, rng, n - int(n * 0.6), box, col="#ffffff", w=3.5, avoid=avoid)
    x0, y0, x1, y1 = box
    glowc = glowc or tint
    for _ in range(sparkles):
        for _t in range(20):
            x, y = rng.uniform(x0 + 20, x1 - 20), rng.uniform(y0 + 15, y1 - 15)
            if not any((x - ax) ** 2 + (y - ay) ** 2 < (ar + 20) ** 2 for ax, ay, ar in avoid):
                break
        s = rng.uniform(10, 24)
        c.shape_c("star4", x, y, s, s, fill="#ffffff", adj=rng.choice([8, 10, 12]),
                  glow=(s * 0.35, A(glowc, 55)))


def space_bg(rng):
    h = rng.choice([230, 240, 250, 260, 270, 280, 210, 200, 300, 320])
    top = hsl(h, rng.uniform(0.45, 0.7), rng.uniform(0.03, 0.06))
    bot = hsl(h + rng.uniform(-25, 25), rng.uniform(0.45, 0.7), rng.uniform(0.12, 0.2))
    return h, top, bot


def glow_blob(c, x, y, rx, ry, col, op=45, rot=0):
    """Soft radial glow. soft edge hides the hard rim renderers leave on elongated blobs."""
    c.ell(x, y, rx, ry, fill=rad(A(col, op), (A(col, 0), 70)), rot=rot, soft=min(rx, ry) * 0.35)


def band_path(cx, cy, r, y1, y2, tilt):
    """Region of a circle between local heights y1 < y2 (|y| < r), rotated by tilt."""
    def edge(y, side):
        th = math.asin(clamp(y / r, -0.999, 0.999))
        return (side * r * math.cos(th), y), th

    (r1, t1), (r2, t2) = edge(y1, 1), edge(y2, 1)
    mid, half = (t1 + t2) / 2, (t2 - t1) / 2
    k = r / math.cos(half)
    cr = (k * math.cos(mid), k * math.sin(mid))
    cl = (-cr[0], cr[1])
    l1, l2 = (-r1[0], y1), (-r2[0], y2)

    def T(p):
        x, y = rot_pt(p[0], p[1], tilt)
        return cx + x, cy + y
    return seg_str([("M", [T(r1)]), ("Q", [T(cr), T(r2)]), ("L", [T(l2)]), ("Q", [T(cl), T(l1)]), ("Z", [])])


def ring_half(c, cx, cy, rr, flat, th, rc, tilt, front):
    c.shape("blkarc", cx - rr, cy - rr * flat, 2 * rr, 2 * rr * flat,
            fill=lin(0, rc, lighten(rc, 0.3), darken(rc, 0.3)), adj=[0, 180, th] if front else [180, 0, th], rot=tilt)


def planet(c, rng, cx, cy, r, base, light, bands=0, ring=None, atmo=True, tilt=0,
           craters=0, highlight=True, band_cols=None, ring2=False):
    """Shaded planet. light = gradient angle from lit side to dark side.
    ring = (radius, flatness, thickness %, colour); ring2 adds a thin outer ring."""
    lit, dark = lighten(base, 0.35), darken(base, 0.35)
    if ring:
        rr, flat, th, rc = ring
        rc2 = mix(rc, base, 0.4)
        if ring2:
            ring_half(c, cx, cy, rr * 1.16, flat, th * 0.35, rc2, tilt, False)
        ring_half(c, cx, cy, rr, flat, th, rc, tilt, False)
    kw = {"glow": (max(4, r * 0.12), A(lighten(base, 0.2), 40))} if atmo else {}
    c.circle(cx, cy, r, fill=lin(light, lit, base), **kw)
    if bands:
        cols = band_cols or [shift_hue(base, rng.uniform(-20, 20), 0, rng.choice([-0.12, 0.1, 0.16]))
                             for _ in range(bands)]
        ys = sorted(rng.uniform(-0.8, 0.8) for _ in range(bands))
        for y, col in zip(ys, cols):
            hw = rng.uniform(0.05, 0.14)
            c.path(band_path(cx, cy, r, (y - hw) * r, (y + hw) * r, tilt), fill=A(col, rng.randint(60, 90)))
    for _ in range(craters):
        a, d = rng.uniform(0, 6.28), rng.uniform(0, 0.65) * r
        cr = rng.uniform(0.06, 0.13) * r
        c.ell(cx + d * math.cos(a), cy + d * math.sin(a), cr, cr * 0.85, fill=A(darken(base, 0.25), 50))
    c.circle(cx, cy, r, fill=lin(light, (A(dark, 0), 35), (A(darken(base, 0.7), 90), 100)))
    if highlight and r > 30:
        la = math.radians(light + 180)
        c.ell(cx + 0.42 * r * math.cos(la), cy + 0.42 * r * math.sin(la), 0.3 * r, 0.24 * r,
              fill=A("#ffffff", 22), soft=0.14 * r)
    if ring:
        ring_half(c, cx, cy, rr, flat, th, rc, tilt, True)
        if ring2:
            ring_half(c, cx, cy, rr * 1.16, flat, th * 0.35, rc2, tilt, True)


def small_body(c, cx, cy, r, base, light, glow=None):
    kw = {"glow": glow} if glow else {}
    c.circle(cx, cy, r, fill=lin(light, lighten(base, 0.3), base, darken(base, 0.6)), **kw)


class Rig:
    """Place locally-defined parts with a common rotation about (ox, oy)."""

    def __init__(self, c, ox, oy, ang=0.0, s=1.0):
        self.c, self.ox, self.oy, self.ang, self.s = c, ox, oy, ang, s

    def pt(self, x, y):
        x, y = rot_pt(x * self.s, y * self.s, self.ang)
        return self.ox + x, self.oy + y

    def _kw(self, kw):
        kw = dict(kw)
        kw["rot"] = self.ang + kw.get("rot", 0)
        return kw

    def path(self, segs, **kw):
        pts = [p for _, ps in segs for p in ps]
        bx = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        by = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        ax, ay = self.pt(bx, by)
        s = self.s
        out = [(cmd, [(ax + (x - bx) * s, ay + (y - by) * s) for x, y in ps]) for cmd, ps in segs]
        self.c.path(seg_str(out), **self._kw(kw))

    def poly(self, pts, **kw):
        segs = [("M", [pts[0]])] + [("L", [p]) for p in pts[1:]] + [("Z", [])]
        self.path(segs, **kw)

    def ell(self, x, y, rx, ry=None, **kw):
        ry = rx if ry is None else ry
        ax, ay = self.pt(x, y)
        self.c.ell(ax, ay, rx * self.s, ry * self.s, **self._kw(kw))

    def shape(self, preset, x, y, w, h, **kw):
        ax, ay = self.pt(x + w / 2, y + h / 2)
        self.c.shape_c(preset, ax, ay, w * self.s, h * self.s, **self._kw(kw))


def split_cubic(p0, p1, p2, p3, t):
    def L(a, b):
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    a, b, cc = L(p0, p1), L(p1, p2), L(p2, p3)
    d, e = L(a, b), L(b, cc)
    return a, d, L(d, e)


def hill(rng, base_y, amp, n=3, bottom=545):
    """Smooth hill filled to the bottom -> (path, y_at(x)) so things can stand on it."""
    pts = [(-10 + 980 * i / n, base_y - amp * rng.uniform(0.2, 1.0)) for i in range(n + 1)]

    def y_at(x):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                t = (x - x0) / (x1 - x0)
                t = t * t * (3 - 2 * t)
                return y0 + (y1 - y0) * t
        return pts[-1][1]
    return smooth_path(pts) + f" L{P(970, bottom)} L{P(-10, bottom)} Z", y_at


def persp_grid(c, vx, hz, spacing, nv, nh, col, sw=1.5, glow=None, conv=0.08, power=2.1):
    """Perspective floor grid as two stroked multi-segment paths (clipped to the canvas)."""
    vs = []
    for k in range(-nv, nv + 1):
        bx = vx + k * spacing
        xt = vx + (bx - vx) * conv
        ex, ey = bx, H
        for edge in (-5, 965):
            if (bx < edge < xt) or (xt < edge < bx):
                ex, ey = edge, hz + (H - hz) * (edge - xt) / (bx - xt)
        vs.append(f"M{P(xt, hz)} L{P(ex, ey)}")
    hs = [f"M{P(-5, hz + (H - hz) * (k / nh) ** power)} L{P(965, hz + (H - hz) * (k / nh) ** power)}"
          for k in range(1, nh + 1)]
    kw = {"glow": glow} if glow else {}
    c.path(" ".join(vs + hs), fill="none", stroke=col, sw=sw, **kw)


def an(word):
    return f"{article(word)} {word}"


def mp(rng, subj, det, styles, short=None):
    """make_prompt with a style whose words don't already appear in the subject."""
    words = set(subj.lower().replace(",", " ").split())
    ok = [st for st in styles if not (set(st.lower().split()) & words)] or [None]
    return make_prompt(rng, subj, det, rng.choice(ok), short)


def pick(rng, items):
    return rng.choice(items)


# ------------------------------------------------------------------ planets
PLANET_STYLES = ["flat vector", "minimalist", "digital illustration", "flat", "modern vector",
                 "clean vector", "stylized"]


def planet_base(rng):
    lo, hi = rng.choice([(5, 45), (15, 40), (160, 200), (195, 230), (230, 280), (270, 300), (300, 345), (85, 140)])
    h = rng.uniform(lo, hi)
    return hsl(h, rng.uniform(0.45, 0.75), rng.uniform(0.5, 0.64))


@register("space_planets", weight=1.2)
def gen_planets(rng):
    c = Canvas()
    hb, top, bot = space_bg(rng)
    c.bg(lin(rng.choice([60, 90, 120, 135, 45]), top, bot))
    light = rng.choice([30, 45, 60, 120, 135, 150, -20, 200])
    neb = rng.random() < 0.6
    neb_col = hsl(hb + rng.choice([-60, -30, 40, 80]), 0.7, 0.45)
    if neb:
        for _ in range(rng.randint(1, 2)):
            glow_blob(c, rng.uniform(0, W), rng.uniform(0, H), rng.uniform(180, 320), rng.uniform(110, 200),
                      neb_col if rng.random() < 0.7 else shift_hue(neb_col, 40), op=rng.randint(30, 45),
                      rot=rng.uniform(-30, 30))
    # light source glow at the edge the light comes from
    sun = rng.random() < 0.45
    sun_col = pick(rng, ["#ffd27a", "#fff1c1", "#ffb38a", "#bfe3ff"])
    if sun:
        la = math.radians(light + 180)
        sx, sy = W / 2 + 560 * math.cos(la), H / 2 + 420 * math.sin(la)
        glow_blob(c, sx, sy, 380, 380, sun_col, op=55)
    # main planet
    big = rng.random() < 0.25
    r = rng.uniform(150, 230) if big else rng.uniform(85, 145)
    if big:
        cx, cy = pick(rng, [(rng.uniform(150, 810), H + r * rng.uniform(0.1, 0.45)),
                            (-r * 0.25, rng.uniform(150, 390)), (W + r * 0.25, rng.uniform(150, 390))])
    else:
        cx, cy = rng.uniform(260, 700), rng.uniform(190, 350)
    base = planet_base(rng)
    has_ring = rng.random() < 0.6 and not big
    tilt = rng.uniform(-28, 28)
    ring = None
    ring_col = None
    if has_ring:
        ring_col = pick(rng, [lighten(base, 0.45), shift_hue(base, 35, 0, 0.12), "#f1e3c6", "#cfe8ff",
                              shift_hue(base, -35, 0, 0.12)])
        ring = (r * rng.uniform(1.75, 2.2), rng.uniform(0.2, 0.32), rng.randint(22, 34), ring_col)
    bands = rng.choice([0, 3, 4, 5]) if rng.random() < 0.75 else 0
    ring2 = ring is not None and rng.random() < 0.5
    avoid = [(cx, cy, r * (2.2 if ring else 1.1))]
    # moons and distant planet
    moons = []
    for _ in range(rng.choice([0, 1, 1, 2, 3])):
        for _t in range(30):
            mr = rng.uniform(8, 26)
            mx, my = rng.uniform(40, W - 40), rng.uniform(40, H - 40)
            if all((mx - ax) ** 2 + (my - ay) ** 2 > (ar + mr + 25) ** 2 for ax, ay, ar in avoid):
                moons.append((mx, my, mr))
                avoid.append((mx, my, mr))
                break
    far = None
    if rng.random() < 0.35:
        for _t in range(30):
            fr = rng.uniform(28, 48)
            fx, fy = rng.uniform(60, W - 60), rng.uniform(60, H - 60)
            if all((fx - ax) ** 2 + (fy - ay) ** 2 > (ar + fr + 30) ** 2 for ax, ay, ar in avoid):
                far = (fx, fy, fr, planet_base(rng))
                avoid.append((fx, fy, fr))
                break
    starfield(c, rng, rng.randint(13, 19), avoid=avoid, sparkles=rng.randint(1, 3))
    if far:
        small_body(c, far[0], far[1], far[2], far[3], light, glow=(5, A(lighten(far[3], 0.2), 40)))
    planet(c, rng, cx, cy, r, base, light, bands=bands, ring=ring, tilt=tilt,
           craters=0 if bands else rng.choice([3, 4, 5]) if not ring else rng.choice([0, 3]), ring2=ring2)
    moon_col = pick(rng, ["#cfcfd6", "#d9c7b0", "#b8c4d6", lighten(base, 0.3)])
    for mx, my, mr in moons:
        small_body(c, mx, my, mr, moon_col, light)
    # prompt
    bname = color_name(base)
    subj = pick(rng, [f"{bname} ringed planet" if ring else f"{bname} planet",
                      f"{'ringed ' if ring else ''}{'gas giant' if bands else 'planet'} in {bname} tones"])
    subj += pick(rng, [" in deep space", " floating in space", " against a starry sky", ""])
    det = []
    if ring:
        det.append(f"{'double ' if ring2 else ''}{color_name(ring_col)} rings")
    if bands:
        det.append("soft cloud bands")
    if moons:
        det.append({1: "a small moon", 2: "two small moons", 3: "three little moons"}[len(moons)])
    if far:
        det.append(f"a distant {color_name(far[3])} planet")
    if neb:
        det.append(f"a faint {color_name(neb_col)} nebula glow")
    if sun:
        det.append("light from a distant star")
    det.append(pick(rng, ["twinkling stars", "a starfield", "sparkling stars"]))
    short = pick(rng, ["ringed planet in space" if ring else "planet in space", "space scene",
                       f"{bname} planet"])
    return mp(rng, subj, det, PLANET_STYLES, short), c.dsl()


# ------------------------------------------------------------------ nebula / galaxy
NEBULA_PALS = [
    (["#ff3cac", "#784ba0", "#2b86c5"], "magenta, purple and blue"),
    (["#f72585", "#7209b7", "#4cc9f0"], "pink, violet and cyan"),
    (["#ff9e00", "#ff4d6d", "#9d4edd"], "orange, pink and purple"),
    (["#00f5d4", "#00bbf9", "#9b5de5"], "aqua, blue and violet"),
    (["#ff006e", "#fb5607", "#ffbe0b"], "hot pink, orange and gold"),
    (["#48cae4", "#0077b6", "#e0aaff"], "cyan, blue and lilac"),
    (["#e63946", "#ff8fab", "#4361ee"], "red, pink and blue"),
    (["#06d6a0", "#118ab2", "#ef476f"], "teal, blue and rose"),
]


@register("space_nebula", weight=1.0)
def gen_nebula(rng):
    c = Canvas()
    hb, top, bot = space_bg(rng)
    c.bg(lin(rng.choice([45, 90, 135]), top, bot))
    mode = rng.choice(["nebula", "nebula", "galaxy"])
    cols, names = pick(rng, NEBULA_PALS)
    cols = list(cols)
    if mode == "nebula":
        x0, y0 = rng.uniform(-40, 200), rng.uniform(150, 390)
        x1, y1 = rng.uniform(760, 1000), rng.uniform(150, 390)
        bend = rng.uniform(-110, 110)

        def C(t, j=50):
            return (x0 + (x1 - x0) * t + rng.uniform(-j, j),
                    y0 + (y1 - y0) * t + bend * math.sin(math.pi * t) + rng.uniform(-j, j))
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        n = rng.randint(6, 8)
        for i in range(n):
            x, y = C(i / (n - 1))
            col = cols[min(len(cols) - 1, int(3 * i / n))] if rng.random() < 0.75 else rng.choice(cols)
            glow_blob(c, x, y, rng.uniform(190, 300), rng.uniform(120, 190), col, op=rng.randint(60, 80),
                      rot=ang + rng.uniform(-30, 30))
        starfield(c, rng, rng.randint(14, 18), sparkles=0)
        for i in range(rng.randint(3, 4)):
            x, y = C(rng.uniform(0.15, 0.85), 70)
            col = lighten(rng.choice(cols), 0.2)
            w = rng.uniform(220, 320)
            c.shape_c("cloud", x, y, w, w * rng.uniform(0.5, 0.7), fill=A(col, rng.randint(35, 50)),
                      soft=w * 0.1, rot=ang + rng.uniform(-25, 25))
        if rng.random() < 0.5:
            x, y = C(rng.uniform(0.3, 0.7), 20)
            ry = rng.uniform(26, 38)
            c.ell(x, y, rng.uniform(150, 220), ry, fill=A(top, 55), soft=ry * 0.7,
                  rot=ang + rng.uniform(-25, 25))
            dust = True
        else:
            dust = False
        cx_, cy_ = C(rng.uniform(0.35, 0.65), 30)
        core = lighten(cols[1], 0.6)
        glow_blob(c, cx_, cy_, rng.uniform(120, 170), rng.uniform(90, 120), core, op=85, rot=ang)
        for _ in range(rng.randint(3, 5)):
            x, y = C(rng.uniform(0.05, 0.95), 110)
            s = rng.uniform(14, 30)
            c.shape_c("star4", x, y, s, s, fill="#ffffff", adj=10, glow=(s * 0.4, A(lighten(cols[0], 0.3), 70)))
        subj = pick(rng, ["colorful nebula", "glowing space nebula", "cosmic nebula", "nebula cloud",
                          "swirling interstellar gas cloud"])
        det = [f"{names} gas clouds", "a bright glowing core", "sparkling stars", "soft hazy edges"]
        if dust:
            det.append("a dark dust lane")
        style = pick(rng, ["dreamy", "luminous", "soft-focus", "ethereal", "digital art"])
        return make_prompt(rng, subj, det, style, "nebula"), c.dsl()

    # spiral galaxy
    gx, gy = rng.uniform(380, 580), rng.uniform(220, 320)
    R = rng.uniform(190, 250)
    squash = rng.uniform(0.45, 0.85)
    rot = rng.uniform(-35, 35)
    arms = rng.choice([2, 2, 3])
    spin = rng.choice([1, -1])
    turns = rng.uniform(2.6, 3.4)
    starfield(c, rng, rng.randint(12, 16), sparkles=rng.randint(1, 2), avoid=[(gx, gy, R * 0.9)])

    def G(x, y):
        x, y = rot_pt(x, y * squash, rot)
        return gx + x, gy + y
    glow_blob(c, gx, gy, R * 1.25, R * 1.25 * squash, cols[2], op=45, rot=rot)
    arm_col = cols[0]
    dots = []
    for a in range(arms):
        off = 2 * math.pi * a / arms
        pts = []
        npt = 5 if arms == 2 else 4
        for k in range(npt):
            t = k / (npt - 1)
            th = off + spin * t * turns
            rr = R * (0.12 + 0.88 * t)
            pts.append(G(rr * math.cos(th), rr * math.sin(th)))
        c.path(smooth_path(pts), fill="none", stroke=A(arm_col, 40), sw=rng.randint(20, 28),
               glow=(14, A(cols[1], 35)), soft=6)
        for k in range(rng.randint(7, 9) if arms == 2 else rng.randint(5, 6)):
            t = rng.uniform(0.1, 1.0)
            th = off + spin * t * turns + rng.uniform(-0.15, 0.15)
            rr = R * (0.12 + 0.88 * t) + rng.uniform(-14, 14)
            dots.append(G(rr * math.cos(th), rr * math.sin(th)))
    c.path(" ".join(f"M{P(x, y)} L{P(x + 1, y)}" for x, y in dots), fill="none", stroke="#ffffff", sw=3.5,
           glow=(5, A(lighten(arm_col, 0.4), 80)))
    core = lighten(cols[1], 0.65)
    c.ell(gx, gy, R * 0.38, R * 0.38 * squash, fill=rad("#ffffff", (A(core, 85), 30), (A(cols[1], 0), 70)), rot=rot,
          soft=R * 0.1)
    c.ell(gx, gy, R * 0.07, R * 0.07 * squash + 2, fill="#ffffff", glow=(R * 0.15, A(core, 80)), rot=rot)
    subj = pick(rng, ["spiral galaxy", "glowing spiral galaxy", "swirling galaxy", "galaxy in deep space"])
    det = [f"{arms} sweeping spiral arms dotted with stars", "a bright white core",
           f"{names} glow", "a starry background"]
    style = pick(rng, ["flat vector", "luminous", "dreamy", "minimal", "digital illustration"])
    return make_prompt(rng, subj, det, style, "spiral galaxy"), c.dsl()


def join2(names):
    names = names[:2]
    return " and ".join(names)


# ------------------------------------------------------------------ rocket
ROCKET_BODY = [("#f4f1ea", "white"), ("#eef2f7", "white"), ("#e5e7eb", "silver"),
               ("#ffd166", "yellow"), ("#8ecae6", "light blue"), ("#f7c5cc", "pink")]
ROCKET_ACC = [("#e63946", "red"), ("#ef476f", "pink"), ("#2a9d8f", "teal"), ("#3a86ff", "blue"),
              ("#fb8500", "orange"), ("#7b2cbf", "purple"), ("#264653", "navy")]


def draw_rocket(rig, rng, body, acc, flame_len, stripe=True):
    glass = pick(rng, ["#4cc9f0", "#90e0ef", "#5e60ce", "#48cae4"])
    fl = flame_len
    # flame (behind everything else)
    rig.path([("M", [(-22, 72)]), ("C", [(-30, 72 + 0.35 * fl), (-10, 72 + 0.72 * fl), (0, 72 + fl)]),
              ("C", [(10, 72 + 0.72 * fl), (30, 72 + 0.35 * fl), (22, 72)]), ("Z", [])],
             fill=lin(90, "#ffd166", "#ff7b00", A("#e63946", 80)), glow=(14, A("#ff8c1a", 45)))
    rig.path([("M", [(-11, 72)]), ("C", [(-15, 72 + 0.3 * fl), (-5, 72 + 0.5 * fl), (0, 72 + 0.62 * fl)]),
              ("C", [(5, 72 + 0.5 * fl), (15, 72 + 0.3 * fl), (11, 72)]), ("Z", [])], fill="#fff6d5")
    # fins
    fins = []
    for sx in (-1, 1):
        fins += [("M", [(sx * 33, -2)]), ("C", [(sx * 52, 12), (sx * 64, 40), (sx * 62, 76)]),
                 ("L", [(sx * 30, 58)]), ("Z", [])]
    rig.path(fins, fill=lin(0, acc, darken(acc, 0.25)))
    rig.poly([(-20, 58), (20, 58), (25, 72), (-25, 72)], fill="#495057")
    # body
    p0, p1, p2, p3 = (0, -110), (26, -92), (34, -60), (34, -20)
    rig.path([("M", [p0]), ("C", [p1, p2, p3]), ("L", [(30, 62)]), ("L", [(-30, 62)]), ("L", [(-34, -20)]),
              ("C", [(-34, -60), (-26, -92), (0, -110)]), ("Z", [])],
             fill=lin(0, lighten(body, 0.5), body, darken(body, 0.28)))
    # nose cone
    a, d, m = split_cubic(p0, p1, p2, p3, 0.45)
    rig.path([("M", [p0]), ("C", [a, d, m]), ("Q", [(0, m[1] + 9), (-m[0], m[1])]),
              ("C", [(-d[0], d[1]), (-a[0], a[1]), p0]), ("Z", [])], fill=lin(0, lighten(acc, 0.25), darken(acc, 0.25)))
    if stripe:
        rig.poly([(-32.5, 30), (32.5, 30), (32, 40), (-32, 40)], fill=acc)
    # porthole
    rig.ell(0, -30, 12, 12, fill=lin(45, lighten(glass, 0.5), darken(glass, 0.3)), stroke="#ced4da", sw=4)


def puff(c, x, y, r, col, op=100, shade=None):
    if shade:
        c.circle(x, y, r, fill=lin(90, col, shade))
    else:
        c.circle(x, y, r, fill=A(col, op))


@register("space_rocket", weight=1.1)
def gen_rocket(rng):
    c = Canvas()
    (body, bname), (acc, aname) = pick(rng, ROCKET_BODY), pick(rng, ROCKET_ACC)
    mode = rng.choice(["space", "space", "launch"])
    det = []
    if mode == "space":
        hb, top, bot = space_bg(rng)
        c.bg(lin(rng.choice([60, 90, 120]), top, bot))
        ang = rng.choice([1, -1]) * rng.uniform(25, 55)
        s = rng.uniform(0.95, 1.3)
        ox, oy = W / 2 + rng.uniform(-100, 100) + ang * 1.5, H / 2 + rng.uniform(-50, 10)
        rig = Rig(c, ox, oy, ang, s)
        pl = None
        if rng.random() < 0.6:
            pr = rng.uniform(120, 190)
            # put the planet in a bottom corner away from the exhaust trail
            px = W - rng.uniform(80, 220) if ang > 0 else rng.uniform(80, 220)
            pl = (px, H + pr * rng.uniform(0.15, 0.45), pr, planet_base(rng))
        avoid = [(ox, oy, 150 * s)] + ([pl[:3]] if pl else [])
        starfield(c, rng, rng.randint(8, 12), avoid=avoid, sparkles=rng.randint(1, 2))
        if pl:
            planet(c, rng, pl[0], pl[1], pl[2], pl[3], rng.choice([60, 120]))
            det.append(f"{an(color_name(pl[3]))} planet below")
        fl = rng.uniform(70, 110)
        smoke = pick(rng, ["#ffffff", "#e9ecef", "#e0d7ff"])
        n = rng.randint(4, 5)
        for k in range(n, 0, -1):
            x, y = rig.pt(rng.uniform(-8, 8), 72 + fl * 0.75 + k * 36)
            puff(c, x, y, (14 + k * 6) * s, smoke, op=int(85 - k * 11))
        if rng.random() < 0.4:
            a = math.radians(ang + 90)
            for k in range(3):
                x0, y0 = rig.pt((-1) ** k * rng.uniform(55, 85), rng.uniform(-70, 40))
                ln = rng.uniform(60, 120)
                c.line(x0, y0, x0 + ln * math.cos(a), y0 + ln * math.sin(a), color=A("#ffffff", 45), width=2)
            det.append("speed lines")
        stripe = rng.random() < 0.5
        draw_rocket(rig, rng, body, acc, fl, stripe=stripe)
        subj = pick(rng, ["rocket flying through space", "cartoon rocket soaring through the stars",
                          "rocket ship zooming across space", "spaceship blasting through space"])
        det += [f"a {bname} body with {aname} fins and nose cone", "a fiery orange flame",
                "puffs of exhaust smoke", "twinkling stars"]
        short = pick(rng, ["rocket in space", "space rocket", "rocket ship"])
        return mp(rng, subj, det, ["flat vector", "playful", "kid-friendly", "modern"],
                           short), c.dsl()

    # launch scene
    tod = rng.choice(["day", "dusk", "night"])
    sky = {"day": ("#4ea8de", "#cde9ff"), "dusk": ("#3a2e6e", "#ff9e7a"), "night": ("#0b1026", "#2b2d63")}[tod]
    c.bg(lin(90, sky[0], sky[1]))
    if tod == "night":
        starfield(c, rng, 10, box=(0, 0, W, 300), sparkles=1)
        det.append("a starry night sky")
    elif tod == "dusk":
        glow_blob(c, rng.uniform(100, 860), 470, 420, 200, "#ffcf8a", op=60)
        det.append("a pink and purple dusk sky")
    else:
        for _ in range(rng.randint(2, 3)):
            cw = rng.uniform(120, 200)
            c.shape_c("cloud", rng.uniform(80, 880), rng.uniform(50, 200), cw, cw * 0.5, fill=A("#ffffff", 85))
        det.append("a bright blue sky with fluffy clouds")
    gy = rng.uniform(455, 480)
    ground = {"day": "#7cb36b", "dusk": "#4a3f6b", "night": "#1d2340"}[tod]
    c.path(hill_path(rng, gy, 14, n=3), fill=lin(90, ground, darken(ground, 0.3)))
    ox = rng.uniform(380, 580)
    s = rng.uniform(0.82, 0.98)
    fl = rng.uniform(80, 120)
    cloud_top = gy - 75
    flame_end = cloud_top - rng.uniform(30, 110)
    oy = flame_end - (72 + fl) * s
    ang = rng.uniform(-5, 5)
    rig = Rig(c, ox, oy, ang, s)
    tx = ox + pick(rng, [-1, 1]) * rng.uniform(110, 150)
    tc = {"day": "#6c757d", "dusk": "#2e2650", "night": "#0f1328"}[tod]
    c.rect(tx - 9, gy - 300, 18, 300, fill=tc)
    c.path(" ".join(f"M{P(tx - 9, gy - 300 + 50 * k)} L{P(tx + 9, gy - 250 + 50 * k)}" for k in range(6)),
           fill="none", stroke=lighten(tc, 0.25), sw=2)
    smoke = {"day": "#ffffff", "dusk": "#ffe8e0", "night": "#d8dcf0"}[tod]
    shade = {"day": "#cfd8e3", "dusk": "#c9a7c7", "night": "#8f95b8"}[tod]
    y, k = flame_end - 10, 0
    while y < cloud_top + 10:
        puff(c, ox + rng.uniform(-10, 10), y, 16 + k * 10, smoke)
        y += 30
        k += 1
    xs = sorted(ox + rng.uniform(-250, 250) for _ in range(rng.randint(4, 6)))
    for x in xs:
        r = rng.uniform(45, 75) * (1.25 - abs(x - ox) / 360)
        puff(c, x, gy - r * 0.3 + rng.uniform(-6, 6), r, smoke, shade=shade)
    draw_rocket(rig, rng, body, acc, fl, stripe=rng.random() < 0.5)
    subj = pick(rng, ["rocket launch", "rocket lifting off", "rocket blasting off from a launch pad",
                      "space rocket launching"])
    subj += {"day": pick(rng, [" on a sunny day", " in daylight"]), "dusk": pick(rng, [" at dusk", " at sunset"]),
             "night": pick(rng, [" at night", " under the night sky"])}[tod]
    det += [f"a {bname} rocket with {aname} accents", "billowing smoke clouds", "a launch tower",
            "a bright flame"]
    return mp(rng, subj, det, ["flat vector", "cartoon", "illustrated", "playful"],
                       "rocket launch"), c.dsl()


# ------------------------------------------------------------------ moonscape
@register("space_moonscape", weight=1.0)
def gen_moonscape(rng):
    c = Canvas()
    alien = rng.random() < 0.35
    hb, top, bot = space_bg(rng)
    if not alien:
        top, bot = "#020309", hsl(rng.choice([220, 230, 240]), 0.5, rng.uniform(0.08, 0.14))
    c.bg(lin(90, top, bot))
    light = rng.choice([30, 45, 135, 150])
    hz = rng.uniform(330, 400)
    # rising body position
    er = rng.uniform(55, 115) if not alien else rng.uniform(80, 140)
    ex = rng.uniform(180, 780)
    low = rng.random() < 0.55
    ey = hz - er * rng.uniform(0.2, 0.6) if low else rng.uniform(110, hz - er - 20)
    avoid = [(ex, ey, er * (2.1 if alien else 1.2))]
    starfield(c, rng, rng.randint(10, 13), box=(0, 0, W, hz), avoid=avoid, sparkles=rng.randint(1, 3))
    det = []
    if alien:
        base = planet_base(rng)
        rc = pick(rng, [lighten(base, 0.45), "#f1e3c6", shift_hue(base, 50, 0, 0.1)])
        ring = (er * rng.uniform(1.8, 2.1), rng.uniform(0.2, 0.3), 28, rc) if rng.random() < 0.7 else None
        planet(c, rng, ex, ey, er, base, light, bands=rng.choice([2, 3]), ring=ring, tilt=rng.uniform(-20, 20))
        ground = hsl(rng.uniform(0, 360), rng.uniform(0.25, 0.5), rng.uniform(0.35, 0.5))
        if rng.random() < 0.5:
            mr = rng.uniform(12, 24)
            mx = ex + pick(rng, [-1, 1]) * rng.uniform(er * 2.3, er * 2.8)
            mx = clamp(mx, 40, W - 40)
            small_body(c, mx, rng.uniform(60, 150), mr, "#d9d4cc", light)
            det.append("a small moon")
        body_name = f"{'ringed ' if ring else ''}{color_name(base)} gas giant"
    else:
        ocean = pick(rng, ["#1e88e5", "#1976d2", "#2196f3", "#1565c0"])
        c.circle(ex, ey, er, fill=lin(light, lighten(ocean, 0.35), ocean),
                 glow=(er * 0.14, A("#7cc8ff", 45)))
        land = pick(rng, ["#5fae5a", "#6aa84f", "#7cb342", "#4f9a5c"])
        for _ in range(rng.randint(3, 5)):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.1, 0.55) * er
            rx = rng.uniform(0.18, 0.32) * er
            c.ell(ex + d * math.cos(a), ey + d * math.sin(a), rx, rx * rng.uniform(0.45, 0.8),
                  fill=pick(rng, [land, land, "#c2a878"]), rot=rng.uniform(0, 180))
        for _ in range(rng.randint(2, 3)):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.1, 0.6) * er
            c.ell(ex + d * math.cos(a), ey + d * math.sin(a), rng.uniform(0.2, 0.35) * er, er * 0.06,
                  fill=A("#ffffff", 75), soft=3, rot=rng.uniform(-25, 25))
        c.circle(ex, ey, er, fill=lin(light, (A("#000814", 0), 40), (A("#000814", 90), 100)))
        ground = pick(rng, ["#9a9aa3", "#a39e97", "#8f97a3", "#a6a6ad"])
        body_name = "Earth"
    # terrain: far ridge and near ground
    far = darken(ground, 0.35)
    c.path(hill_path(rng, hz + 10, 40, n=3), fill=lin(90, far, darken(far, 0.3)))
    near_pts = [(-10 + 980 * i / 3, hz + rng.uniform(40, 80)) for i in range(4)]
    c.path(smooth_path(near_pts) + f" L{P(970, 545)} L{P(-10, 545)} Z",
           fill=lin(90, lighten(ground, 0.15), darken(ground, 0.35)))

    def ground_y(x):
        for (x0, y0), (x1, y1) in zip(near_pts, near_pts[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return near_pts[-1][1]
    craters = []
    for _ in range(rng.randint(3, 5)):
        for _t in range(20):
            x = rng.uniform(40, 920)
            y = rng.uniform(ground_y(x) + 30, 520)
            rx = (8 + (y - hz) * 0.35) * rng.uniform(0.7, 1.3)
            if all(abs(x - a) > rx + b + 10 or abs(y - yy) > 30 for a, yy, b in craters):
                craters.append((x, y, rx))
                break
    for x, y, rx in craters:
        ry = rx * 0.32
        c.ell(x, y, rx, ry, fill=lighten(ground, 0.28))
        c.ell(x + rx * 0.06, y + ry * 0.15, rx * 0.86, ry * 0.75, fill=darken(ground, 0.3))
    extra = rng.random()
    if extra < 0.35:
        fx = rng.uniform(150, 810)
        fy = ground_y(fx) + rng.uniform(25, 50)
        fc = pick(rng, ["#e63946", "#ffb703", "#3a86ff", "#ffffff", "#2a9d8f"])
        c.line(fx, fy, fx, fy - 90, color="#dee2e6", width=3)
        c.shape("wave", fx, fy - 90, 56, 34, fill=fc, adj=[8, 0])
        det.append(f"{an(color_name(fc))} flag planted in the ground")
    elif extra < 0.55 and not alien:
        lx = rng.uniform(150, 810)
        ly = ground_y(lx) + rng.uniform(30, 50)
        for sx in (-1, 1):
            c.line(lx + sx * 18, ly - 30, lx + sx * 36, ly, color="#ced4da", width=3)
        c.rect(lx - 26, ly - 50, 52, 26, fill=lin(0, "#ffd166", "#e0a800"))
        c.shape_c("oct", lx, ly - 64, 40, 30, fill=lin(0, "#f1f3f5", "#adb5bd"))
        c.circle(lx, ly - 65, 6, fill="#264653")
        det.append("a small lunar lander")
    if alien:
        gname = color_name(ground)
        subj = pick(rng, [f"alien planet surface with a {body_name} on the horizon",
                          f"{body_name} rising over a cratered alien world",
                          f"view from {article(gname)} {gname} moon of a huge {body_name}"] if low else
                    [f"alien moonscape with a huge {body_name} in the sky",
                     f"{body_name} looming over a cratered alien world",
                     f"view from {article(gname)} {gname} moon of a huge {body_name}"])
        det += ["craters", f"{color_name(ground)} rocky ground", "a starry sky"]
        short = "alien planet landscape"
    else:
        subj = pick(rng, ["Earthrise over the lunar surface", "Earth rising above the Moon's horizon",
                          "view of Earth peeking over the lunar horizon"] if low else
                    ["view of Earth from the surface of the Moon", "cratered moon landscape with Earth in the sky",
                     "Earth hanging in the black sky above the Moon"])
        det += ["grey cratered ground", "a blue and green Earth", "a black starry sky"]
        short = "earthrise" if low else "earth from the moon"
    return mp(rng, subj, det, ["flat vector", "minimalist", "illustrated", "clean vector"],
                       short), c.dsl()


# ------------------------------------------------------------------ orbits
@register("space_orbits", weight=0.9)
def gen_orbits(rng):
    c = Canvas()
    paper = rng.random() < 0.3
    if paper:
        bgc = pick(rng, ["#f4ecd8", "#efe6d2", "#f6efe3"])
        c.bg(bgc)
        ink = pick(rng, ["#2b2d42", "#3d2c2e", "#1d3557"])
        orbit_col = A(ink, 45)
        pal = pick(rng, [["#e76f51", "#2a9d8f", "#e9c46a", "#264653", "#f4a261", "#8d5a97"],
                         ["#d62828", "#f77f00", "#fcbf49", "#003049", "#669bbc", "#8a5a44"]])
    else:
        hb, top, bot = space_bg(rng)
        c.bg(rad(bot, top) if rng.random() < 0.5 else lin(90, top, bot))
        orbit_col = A(pick(rng, ["#ffffff", "#9ad1ff", "#e0c3fc"]), 35)
        pal = pick(rng, [["#f4a261", "#2a9d8f", "#e76f51", "#8ecae6", "#ffb4a2", "#b5838d", "#90be6d"],
                         ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a29bfe", "#74b9ff", "#fd79a8", "#55efc4"],
                         ["#e07a5f", "#81b29a", "#f2cc8f", "#3d85c6", "#c77dff", "#f4978e", "#9ad1d4"]])
    pal = list(pal)
    rng.shuffle(pal)
    sun_c = pick(rng, [("#fff3b0", "#ffb703"), ("#ffe8a3", "#ff8800"), ("#fff7d6", "#f9a03f")])
    mode = rng.choice(["tilted", "tilted", "lineup"])
    det = []
    if not paper:
        starfield(c, rng, rng.randint(10, 14), sparkles=rng.randint(0, 2))
    if mode == "tilted":
        cx, cy = rng.uniform(440, 520), rng.uniform(250, 290)
        sr = rng.uniform(38, 56)
        tilt = rng.uniform(0.34, 0.5)
        n = rng.randint(4, 6)
        rxs = [sr + 50 + (440 - sr - 50) * ((k + 1) / n) ** 0.9 for k in range(n)]
        for rx in rxs:
            c.ell(cx, cy, rx, rx * tilt, fill="none", stroke=orbit_col, sw=1.5)
        bodies = []
        for k, rx in enumerate(rxs):
            phi = rng.uniform(0, 2 * math.pi)
            x, y = cx + rx * math.cos(phi), cy + rx * tilt * math.sin(phi)
            pr = rng.uniform(9, 14) + k * rng.uniform(1.5, 4)
            bodies.append((math.sin(phi), x, y, pr, pal[k % len(pal)], k))
        belt = rng.random() < 0.4 and n >= 5
        if belt:
            kb = rng.randint(1, n - 2)
            br = (rxs[kb] + rxs[kb + 1]) / 2
            segs = []
            for i in range(16):
                phi = rng.uniform(0, 2 * math.pi)
                rr = br + rng.uniform(-10, 10)
                x, y = cx + rr * math.cos(phi), cy + rr * tilt * math.sin(phi)
                segs.append(f"M{P(x, y)} L{P(x + 1, y)}")
            c.path(" ".join(segs), fill="none", stroke=A(ink if paper else "#c9c3b8", 70), sw=3)
            det.append("an asteroid belt")
        ring_k = rng.randint(2, n - 1) if rng.random() < 0.7 else -1

        def draw(b):
            _, x, y, pr, col, k = b
            la = math.degrees(math.atan2(y - cy, x - cx))
            ring = (pr * 2, 0.35, 30, lighten(col, 0.4)) if k == ring_k else None
            if paper:
                if ring:
                    c.ell(x, y, pr * 2, pr * 0.7, fill="none", stroke=ink, sw=2, rot=-15)
                c.circle(x, y, pr, fill=col, stroke=ink, sw=2)
            elif ring:
                planet(c, rng, x, y, pr, col, la, ring=ring, tilt=-15, atmo=False, highlight=False)
            else:
                small_body(c, x, y, pr, col, la)
        for b in sorted([b for b in bodies if b[0] < 0]):
            draw(b)
        if paper:
            c.circle(cx, cy, sr * 1.5, fill=A(sun_c[1], 30))
            c.circle(cx, cy, sr, fill=sun_c[1], stroke=ink, sw=2)
        else:
            glow_blob(c, cx, cy, sr * 2.4, sr * 2.4, sun_c[1], op=60)
            c.circle(cx, cy, sr, fill=rad(sun_c[0], sun_c[1]), glow=(sr * 0.25, A(sun_c[1], 60)))
        for b in sorted([b for b in bodies if b[0] >= 0]):
            draw(b)
        if ring_k >= 0:
            det.append("one ringed planet")
        subj = pick(rng, ["solar system", "solar system diagram", "planets orbiting a star", "orbit diagram"])
        det = [f"{n} planets on tilted elliptical orbits", "a sun in the centre" if paper else "a glowing sun in the centre"] + det
    else:
        sr = rng.uniform(170, 250)
        cy = rng.uniform(250, 290)
        cx = -sr * rng.uniform(0.35, 0.6)
        n = rng.randint(5, 7)
        span = W - 40 - (cx + sr)
        xs = [cx + sr + span * ((k + 0.6) / n) for k in range(n)]
        for x in xs:
            R = x - cx
            c.ell(cx, cy, R, R, fill="none", stroke=orbit_col, sw=1.5)
        if paper:
            c.circle(cx, cy, sr * 1.12, fill=A(sun_c[1], 30))
            c.circle(cx, cy, sr, fill=sun_c[1], stroke=ink, sw=2)
        else:
            c.circle(cx, cy, sr, fill=rad(sun_c[0], (sun_c[1], 70)), glow=(40, A(sun_c[1], 50)))
        ring_k = rng.randint(2, n - 1) if rng.random() < 0.7 else -1
        maxr = (span / n) * 0.42
        for k, x in enumerate(xs):
            R = x - cx
            phi = rng.uniform(-0.12, 0.12) * (380 / R)
            px, py = cx + R * math.cos(phi), cy + R * math.sin(phi)
            pr = min(maxr, rng.uniform(10, 18) + (k in (n // 2, n // 2 + 1)) * rng.uniform(8, 16))
            col = pal[k % len(pal)]
            if paper:
                if k == ring_k:
                    c.ell(px, py, pr * 2, pr * 0.7, fill="none", stroke=ink, sw=2, rot=-15)
                c.circle(px, py, pr, fill=col, stroke=ink, sw=2)
            elif k == ring_k:
                planet(c, rng, px, py, pr, col, 0, ring=(pr * 2, 0.35, 30, lighten(col, 0.4)), tilt=-15,
                       atmo=False, highlight=False)
            else:
                small_body(c, px, py, pr, col, 0)
        subj = pick(rng, ["solar system lineup", "planets lined up beside a giant sun", "solar system diagram"])
        det = [f"{n} colorful planets in a row", "a huge sun on the left", "circular orbit lines"]
        if ring_k >= 0:
            det.append("a ringed planet")
    style = pick(rng, ["retro poster", "vintage print", "flat infographic"]) if paper else pick(
        rng, ["flat vector", "minimal", "infographic", "clean"])
    if paper:
        det.append("a cream paper background")
    return make_prompt(rng, subj, det, style, "solar system"), c.dsl()


# ------------------------------------------------------------------ ufo
@register("space_ufo", weight=1.0)
def gen_ufo(rng):
    c = Canvas()
    sky = pick(rng, [("#0b1d3a", "#2e4a7d", "deep blue"), ("#1a1033", "#4b2f6e", "purple"),
                     ("#071a1f", "#1f4f55", "teal"), ("#10142b", "#3c3f72", "indigo")])
    c.bg(lin(90, sky[0], sky[1]))
    beam_col = pick(rng, [("#b8ff6b", "green"), ("#7df9ff", "cyan"), ("#fff3a0", "yellow"), ("#ff9de2", "pink")])
    det = []
    moon = rng.random() < 0.7
    ux, uy = rng.uniform(300, 660), rng.uniform(140, 210)
    mx, my = (rng.uniform(70, 200) if ux > 480 else rng.uniform(760, 890)), rng.uniform(70, 150)
    starfield(c, rng, rng.randint(10, 14), box=(0, 0, W, 330), avoid=[(mx, my, 60)] if moon else (),
              sparkles=rng.randint(1, 3))
    if moon:
        mr = rng.uniform(28, 44)
        if rng.random() < 0.5:
            c.circle(mx, my, mr, fill=lin(45, "#fffbe6", "#f1e3b0"), glow=(mr * 0.6, A("#fff4c2", 35)))
            det.append("a full moon")
        else:
            c.shape_c("moon", mx, my, mr * 1.2, mr * 2, fill="#fff2c4", adj=rng.choice([40, 50]),
                      glow=(mr * 0.4, A("#fff4c2", 40)), flip="h" if rng.random() < 0.5 else None)
            det.append("a crescent moon")
    # hills
    hc = pick(rng, ["#1f3b2d", "#24324f", "#2d2547", "#1e3a3a"])
    hz = rng.uniform(340, 380)
    d, y_at = hill(rng, hz, 50)
    c.path(d, fill=lighten(hc, 0.12))
    trees = rng.random() < 0.5
    if trees:
        for _ in range(rng.randint(3, 6)):
            tx = rng.uniform(30, 930)
            th = rng.uniform(40, 70)
            c.shape("tri", tx - th * 0.22, y_at(tx) + 8 - th, th * 0.44, th, fill=darken(hc, 0.25))
        det.append("pine tree silhouettes")
    c.path(hill_path(rng, hz + 70, 40, n=3), fill=lin(90, hc, darken(hc, 0.4)))
    s = rng.uniform(0.95, 1.3)
    gy = rng.uniform(470, 505)
    barn = rng.random() < 0.4
    if barn:
        bx = ux + pick(rng, [-1, 1]) * rng.uniform(190, 300)
        bc = darken(hc, 0.45)
        c.poly([(bx - 45, gy + 5), (bx - 45, gy - 50), (bx, gy - 85), (bx + 45, gy - 50), (bx + 45, gy + 5)], fill=bc)
        c.rect(bx - 9, gy - 50, 18, 18, fill="#ffd27a", glow=(8, A("#ffb84d", 60)))
        det.append("a farmhouse with a glowing window")
    # beam
    top_w, bot_w = 34 * s, rng.uniform(110, 150) * s
    c.poly([(ux - top_w, uy + 16 * s), (ux + top_w, uy + 16 * s), (ux + bot_w, gy), (ux - bot_w, gy)],
           fill=lin(90, A(beam_col[0], 70), A(beam_col[0], 15)))
    c.ell(ux, gy, bot_w * 1.05, 16, fill=A(beam_col[0], 45), soft=8)
    cow = rng.random() < 0.4
    if cow:
        cy_ = uy + (gy - uy) * rng.uniform(0.5, 0.65)
        cr = Rig(c, ux + rng.uniform(-15, 15), cy_, rng.uniform(-25, 25), s * 1.3)
        legs = []
        for lx in (-14, -7, 8, 15):
            legs += [("M", [(lx, 4)]), ("L", [(lx, 19)])]
        cr.path(legs, fill="none", stroke="#2b2b2b", sw=round(6 * s))
        cr.ell(0, 0, 22, 13, fill="#ffffff")
        cr.ell(-6, -3, 8, 6, fill="#2b2b2b", rot=20)
        cr.ell(24, -8, 9, 7, fill="#f5f5f5")
        cr.ell(31, -6, 4, 3.5, fill="#f4a6a6")
        det.append("a cow being beamed up")
    # saucer
    tilt = rng.uniform(-12, 12)
    rig = Rig(c, ux, uy, tilt, s)
    metal = pick(rng, [("#e9ecef", "#868e96", "silver"), ("#d8f3dc", "#52796f", "mint"),
                       ("#e0c3fc", "#7b5ea7", "lavender"), ("#ffd6a5", "#c97c3a", "copper")])
    glass = pick(rng, ["#9ef0ff", "#c3f9b8", "#ffd6f6"])
    rig.ell(0, -12, 34, 30, fill=lin(90, A(lighten(glass, 0.5), 90), A(glass, 75)))
    rig.ell(-10, -26, 9, 6, fill=A("#ffffff", 70), rot=-25)
    rig.ell(0, 2, 92, 22, fill=lin(90, metal[0], metal[1]), shadow=(14, 4, A("#000000", 35)))
    rig.ell(0, 8, 66, 9, fill=darken(metal[1], 0.35))
    lc = pick(rng, ["#ffe066", beam_col[0], "#ff6b6b"])
    dots = [rig.pt(-56 + 28 * k, 2 - abs(k - 2) * 1.5) for k in range(5)]
    c.path(" ".join(f"M{P(x, y)} L{P(x + 1, y)}" for x, y in dots), fill="none", stroke="#ffffff", sw=8,
           glow=(6, A(lc, 80)))
    subj = pick(rng, ["hovering UFO over the countryside at night", "flying saucer above rolling hills",
                      "alien spaceship beaming light onto a field", "classic UFO abduction scene"])
    det += [f"a {metal[2]} flying saucer", f"a {beam_col[1]} tractor beam", "glowing lights", "a starry sky"]
    return mp(rng, subj, det, ["flat vector", "retro", "cartoon", "whimsical"],
                       "ufo at night"), c.dsl()


# ------------------------------------------------------------------ meteors / comet
@register("space_meteors", weight=1.0)
def gen_meteors(rng):
    c = Canvas()
    pal = pick(rng, [("#060b26", "#1b2a6b", "#6a4c93", "a navy and violet night sky"),
                     ("#04111f", "#0f3b57", "#1f7a8c", "a deep teal night sky"),
                     ("#0b0620", "#3a1450", "#c0396b", "a purple night sky fading to magenta"),
                     ("#050816", "#14215a", "#e07a5f", "a dark blue sky with a warm glow on the horizon")])
    land = rng.choice(["mountains", "hills", "lake"])
    over = {"mountains": "the mountains", "hills": "the hills", "lake": "a lake"}[land]
    hz = rng.uniform(380, 450)
    c.bg(lin(90, (pal[0], 0), (pal[1], hz / H * 70), (pal[2], hz / H * 100)))
    mode = "comet" if rng.random() < 0.35 else "shower"
    starfield(c, rng, rng.randint(15, 20), box=(0, 0, W, hz), sparkles=rng.randint(1, 3))
    ang = rng.uniform(20, 45) * pick(rng, [1, -1])  # direction of travel: down-right or down-left
    dirx = math.cos(math.radians(ang if ang > 0 else 180 + ang))
    diry = abs(math.sin(math.radians(ang)))
    det = []
    if mode == "shower":
        head_col = pick(rng, [("#ffffff", "white"), ("#bde0fe", "pale blue"), ("#ffe5a8", "golden")])
        n = rng.randint(5, 8)
        for _ in range(n):
            L = rng.uniform(90, 230)
            hx, hy = rng.uniform(80, 880), rng.uniform(40, hz - 60)
            tx, ty = hx - dirx * L, hy - diry * L
            w = rng.uniform(1.4, 2.6) * (L / 160)
            nx, ny = -diry, dirx
            gang = math.degrees(math.atan2(diry, dirx))
            c.poly([(tx, ty), (hx + nx * w, hy + ny * w), (hx + dirx * w, hy + diry * w), (hx - nx * w, hy - ny * w)],
                   fill=lin(gang, A(head_col[0], 0), head_col[0]))
        det += [f"{n} {head_col[1]} shooting stars streaking across the sky"]
        subj = pick(rng, ["meteor shower", f"meteor shower over {over}", "night scene with shooting stars over a quiet landscape",
                          "night sky full of falling stars"])
        short = "meteor shower"
    else:
        tail = pick(rng, [("#7df9ff", "cyan"), ("#b5f5c8", "mint green"), ("#ffd6a5", "golden"), ("#c8b6ff", "lavender")])
        hx, hy = rng.uniform(560, 800) if dirx > 0 else rng.uniform(160, 400), rng.uniform(150, 260)
        L = min(rng.uniform(380, 520), (hy + 20) / diry)
        tx, ty = hx - dirx * L, hy - diry * L
        nx, ny = -diry, dirx
        bend = rng.uniform(30, 70)
        glow_blob(c, hx, hy, 70, 70, tail[0], op=50)
        for k, (wd, op, sf) in enumerate([(80, 50, 12), (40, 65, 7), (14, 90, 3)]):
            mxp, myp = (hx + tx) / 2 + nx * bend * (1 - k * 0.2), (hy + ty) / 2 + ny * bend * (1 - k * 0.2)
            pts = [(hx + nx * wd * 0.25, hy + ny * wd * 0.25), (mxp + nx * wd * 0.6, myp + ny * wd * 0.6),
                   (tx + nx * wd, ty + ny * wd)]
            pts2 = [(tx - nx * wd * 0.3, ty - ny * wd * 0.3), (mxp - nx * wd * 0.3, myp - ny * wd * 0.3),
                    (hx - nx * wd * 0.25, hy - ny * wd * 0.25)]
            gang = math.degrees(math.atan2(diry, dirx))
            col = tail[0] if k < 2 else lighten(tail[0], 0.6)
            c.path(smooth_path(pts) + " L" + smooth_path(pts2)[1:] + " Z",
                   fill=lin(gang, A(col, 0), A(col, op)), soft=sf)
        c.circle(hx, hy, 9, fill="#ffffff", glow=(22, A(tail[0], 70)))
        det.append(f"a long glowing {tail[1]} tail")
        if rng.random() < 0.5:
            for _ in range(2):
                L2 = rng.uniform(60, 120)
                x, y = rng.uniform(80, 880), rng.uniform(40, hz - 80)
                c.line(x, y, x - dirx * L2, y - diry * L2, color=A("#ffffff", 60), width=1.5)
            det.append("a couple of faint shooting stars")
        subj = pick(rng, ["bright comet streaking across the night sky", f"glowing comet over {over}",
                          "comet streaking through a starry sky"])
        short = "comet"
    # landscape
    sil = darken(pal[0], 0.3)
    if land == "mountains":
        pts = ridge_points(rng, hz + 40, rng.uniform(80, 140), n=8, jag=0.6)
        c.poly(pts + [(970, 545), (-10, 545)], fill=lin(90, mix(pal[1], "#000000", 0.4), sil))
        c.path(hill_path(rng, hz + 100, 30, n=3), fill=sil)
        det.append("dark mountain silhouettes")
    elif land == "hills":
        c.path(hill_path(rng, hz + 20, 40, n=3), fill=mix(pal[1], "#000000", 0.5))
        d, y_at = hill(rng, hz + 80, 45)
        c.path(d, fill=sil)
        for _ in range(rng.randint(3, 6)):
            tx = rng.uniform(20, 940)
            th = rng.uniform(55, 100)
            c.shape("tri", tx - th * 0.2, y_at(tx) + 12 - th, th * 0.4, th, fill=sil)
        det.append("rolling hills with pine trees")
    else:
        c.rect(-5, hz + 30, 970, H - hz, fill=lin(90, mix(pal[2], pal[0], 0.5), pal[0]))
        c.path(hill_path(rng, hz + 30, 50, n=5, bottom=hz + 31), fill=sil)
        for _ in range(4):
            y = rng.uniform(hz + 50, 520)
            x = rng.uniform(100, 760)
            c.line(x, y, x + rng.uniform(60, 160), y, color=A("#ffffff", 25), width=2)
        det.append("a calm lake reflecting the sky")
    det.append(pal[3])
    return mp(rng, subj, det, ["flat vector", "dreamy", "minimal", "serene"], short), c.dsl()


# ------------------------------------------------------------------ synthwave
def palm(c, rng, x, base_y, h, col, lean, fronds=6):
    tx, ty = x + lean * h * 0.35, base_y - h
    w0, w1 = h * 0.045, h * 0.022
    mx = x + lean * h * 0.08
    c.path(f"M{P(x - w0, base_y)} Q{P(mx - w0, base_y - h * 0.5)} {P(tx - w1, ty)} L{P(tx + w1, ty)} "
           f"Q{P(mx + w0, base_y - h * 0.5)} {P(x + w0, base_y)} Z", fill=col)
    segs = []
    nl = fronds // 2 + (fronds % 2 if rng.random() < 0.5 else 0)
    nr = fronds - nl
    angs = [-172 + 62 * k / max(1, nl - 1) for k in range(nl)] + [-72 + 62 * k / max(1, nr - 1) for k in range(nr)]
    for a in angs:
        a = math.radians(a + rng.uniform(-8, 8))
        L = h * rng.uniform(0.4, 0.52)
        ex = tx + L * math.cos(a)
        ey = ty + L * math.sin(a) * 0.55 + L * (0.42 - 0.25 * abs(math.sin(a)))
        dx, dy = ex - tx, ey - ty
        dl = math.hypot(dx, dy)
        nx, ny = -dy / dl, dx / dl
        if ny > 0:
            nx, ny = -nx, -ny
        mxp, myp = (tx + ex) / 2, (ty + ey) / 2 - L * 0.3
        wd = L * 0.16
        segs.append(f"M{P(tx, ty)} Q{P(mxp + nx * wd, myp + ny * wd)} {P(ex, ey)} "
                    f"Q{P(mxp - nx * wd, myp - ny * wd)} {P(tx, ty)} Z")
    c.path(" ".join(segs), fill=col)


SYNTH_SKIES = [
    (["#0b0221", "#3b0a5a", "#b8236b", "#ff7a59"], "purple to orange"),
    (["#05011a", "#1a0b4a", "#6b1f8a", "#ff3c8e"], "indigo to hot pink"),
    (["#020024", "#16045c", "#5b1a9e", "#e2468f"], "deep violet to magenta"),
    (["#0d0221", "#241734", "#2e2157", "#fd3777"], "dark purple to pink"),
    (["#00010f", "#04265c", "#0a6c8f", "#40e0d0"], "midnight blue to teal"),
]
SUN_GRADS = [(["#fff35c", "#ff9f1c", "#ff2d75"], "yellow-to-pink"),
             (["#ffe66d", "#ff6f59", "#d62f9b"], "yellow-to-magenta"),
             (["#fefefe", "#ffd1f2", "#f72585"], "white-to-pink"),
             (["#f9f871", "#ffc75f", "#ff6f91"], "golden-to-rose"),
             (["#8ff7ff", "#7b8cff", "#d042ff"], "cyan-to-purple")]
NEON = [("#ff2fd5", "magenta"), ("#2de2e6", "cyan"), ("#ff6ec7", "pink"), ("#9d4dff", "violet"),
        ("#00f5d4", "aqua")]


@register("retro_synthwave", weight=1.3)
def gen_synthwave(rng):
    c = Canvas()
    sky, sky_name = pick(rng, SYNTH_SKIES)
    hz = rng.uniform(300, 345)
    ph = hz / H * 100
    stops = [(sky[0], 0), (sky[1], ph * 0.35), (sky[2], ph * 0.7), (sky[3], ph)]
    c.bg(lin(90, *stops))
    det = []
    palms = rng.random() < 0.45
    palm_sides = pick(rng, [[-1], [1], [-1, 1]]) if palms else []
    starfield(c, rng, rng.randint(8, 11), box=(0, 0, W, hz * 0.6), sparkles=rng.randint(0, 1))
    sun_g, sun_name = pick(rng, SUN_GRADS)
    sr = rng.uniform(105, 160)
    sx = rng.uniform(380, 580) if rng.random() < 0.75 else rng.uniform(220, 740)
    sy = hz - sr * rng.uniform(0.25, 0.55)
    glow_blob(c, sx, sy, sr * 2.1, sr * 1.7, sun_g[2], op=55)
    c.circle(sx, sy, sr, fill=lin(90, sun_g[0], (sun_g[1], 50), sun_g[2]))
    # stripes cut through the lower half of the sun, thicker toward the horizon
    nb = rng.randint(4, 6)
    y = sy + sr * rng.uniform(-0.05, 0.15)
    gap = rng.uniform(4, 6)
    th = 2.5
    for k in range(nb):
        if y > hz:
            break
        dy = y - sy
        if abs(dy) < sr:
            half = math.sqrt(sr * sr - dy * dy) + 3
            col = grad_at(stops, (y + th / 2) / H)
            c.rect(sx - half, y, 2 * half, th, fill=col)
        y += th + gap
        th *= 1.35
        gap *= 1.05
    neon, neon_name = pick(rng, NEON)
    # mountains
    mt = rng.choice(["wire", "wire", "solid", "none"])
    if mt != "none":
        mcol = darken(sky[1], 0.4)
        sides = pick(rng, [(-1, 1), (-1, 1), (-1,), (1,)] if len(palm_sides) < 2 else [(-1,), (1,)])
        for side in sides:
            x_in = sx + side * (sr * rng.uniform(0.4, 1.1))
            x_out = -20 if side < 0 else 980
            n = rng.randint(3, 4)
            pts = [(x_out, hz + 2)]
            for k in range(n):
                t = (k + 0.5) / n
                xx = x_out + (x_in - x_out) * t
                pts.append((xx, hz - rng.uniform(50, 140) * (1.15 - t * 0.5)))
                if k < n - 1:
                    pts.append((x_out + (x_in - x_out) * (t + 0.5 / n), hz - rng.uniform(15, 50)))
            pts.append((x_in + side * 0 + (x_in - x_out) * 0.08, hz + 2))
            if mt == "wire":
                c.poly(pts, fill=lin(90, mcol, darken(mcol, 0.5)), stroke=neon, sw=2, glow=(5, A(neon, 55)))
            else:
                c.poly(pts, fill=lin(90, lighten(sky[1], 0.15), darken(sky[1], 0.5)))
        det.append(f"{neon_name} neon wireframe mountains" if mt == "wire" else
                   f"{color_name(lighten(sky[1], 0.15)).replace('dark ', '')} mountain silhouettes")
    # floor + grid
    floor = darken(sky[1], 0.55)
    c.rect(-5, hz, 970, H - hz + 5, fill=lin(90, darken(sky[2], 0.35), floor))
    c.line(-5, hz, 965, hz, color=lighten(neon, 0.4), width=2, glow=(8, A(neon, 70)))
    persp_grid(c, sx + rng.uniform(-30, 30), hz, rng.uniform(165, 200), 5, 6,
               A(neon, 85), glow=(4, A(neon, 50)), conv=rng.uniform(0.06, 0.12))
    if palms:
        pc = darken(sky[0], 0.4)
        sides = palm_sides
        for sd in sides:
            x = rng.uniform(70, 190) if sd < 0 else rng.uniform(770, 890)
            palm(c, rng, x, H + 5, rng.uniform(260, 340), pc, -sd * rng.uniform(0.1, 0.35),
                 fronds=5 if len(sides) > 1 else rng.randint(5, 7))
        det.append("palm tree silhouettes" if len(sides) > 1 else "a palm tree silhouette")
    subj = pick(rng, ["synthwave sunset", "retrowave landscape", "outrun sunset in 80s style", "synthwave scene",
                      "neon retro sunset", "80s retro sunset"])
    det = [f"a striped {sun_name} sun", f"a glowing {neon_name} perspective grid",
           f"{article(sky_name)} {sky_name} sky"] + det
    return mp(rng, subj, det, ["neon", "retro", "vaporwave-inspired", "outrun", "retrowave"],
                       pick(rng, ["synthwave sunset", "retrowave", "outrun grid"])), c.dsl()


# ------------------------------------------------------------------ vaporwave
VAPOR_SKIES = [(["#ff9de2", "#c89bff", "#8ee8ff"], "pink, lilac and cyan"),
               (["#2b1055", "#d16ba5", "#ffd3a5"], "purple, pink and peach"),
               (["#7ee8fa", "#eec0c6", "#ffb3d9"], "aqua and pink"),
               (["#5f2c82", "#ef6ea8", "#ffc3a0"], "violet and coral"),
               (["#a18cd1", "#fbc2eb", "#fad0c4"], "lavender and blush")]


def column(c, x, base_y, h, w, col):
    shade = darken(col, 0.22)
    c.rect(x - w * 0.75, base_y - h * 0.06, w * 1.5, h * 0.06, fill=shade)
    c.rect(x - w / 2, base_y - h * 0.94, w, h * 0.88, fill=lin(0, shade, lighten(col, 0.6), col, shade))
    c.path(" ".join(f"M{P(x + w * f, base_y - h * 0.9)} L{P(x + w * f, base_y - h * 0.1)}" for f in (-0.2, 0.2)),
           fill="none", stroke=A(shade, 60), sw=2)
    c.rect(x - w * 0.7, base_y - h * 1.0, w * 1.4, h * 0.06, fill=lin(90, lighten(col, 0.4), shade))


@register("retro_vaporwave", weight=1.0)
def gen_vaporwave(rng):
    c = Canvas()
    sky, sky_name = pick(rng, VAPOR_SKIES)
    hz = rng.uniform(320, 370)
    ph = hz / H * 100
    stops = [(sky[0], 0), (sky[1], ph * 0.55), (sky[2], ph)]
    c.bg(lin(90, *stops))
    det = []
    sun_g = pick(rng, [("#fff6a8", "#ff71ce"), ("#fffbd6", "#ff9a8b"), ("#ffe29f", "#ff719a")])
    sr = rng.uniform(100, 150)
    sx, sy = rng.uniform(330, 630), hz - sr * rng.uniform(0.3, 0.7)
    c.circle(sx, sy, sr, fill=lin(90, sun_g[0], sun_g[1]), glow=(30, A(sun_g[1], 40)))
    if rng.random() < 0.6:
        y, th = sy + sr * 0.1, 3
        for _ in range(5):
            dy = y - sy
            if y > hz or abs(dy) >= sr:
                break
            half = math.sqrt(sr * sr - dy * dy) + 2
            c.rect(sx - half, y, 2 * half, th, fill=grad_at(stops, (y + th / 2) / H))
            y += th + 7
            th *= 1.5
        det.append("a striped gradient sun")
    else:
        det.append("a big gradient sun")
    floor_c = pick(rng, [("#3d1e6d", "#ff71ce"), ("#241e4e", "#01cdfe"), ("#4a1c5c", "#b967ff")])
    if rng.random() < 0.65:
        c.rect(-5, hz, 970, H - hz + 5, fill=lin(90, lighten(floor_c[0], 0.15), darken(floor_c[0], 0.3)))
        persp_grid(c, sx, hz, rng.uniform(170, 200), 5, rng.randint(5, 6), A(floor_c[1], 80), conv=0.12, power=2)
        det.append(f"{an(color_name(floor_c[1]))} grid floor")
    else:
        sea = pick(rng, ["#7a5cc4", "#5f7fd8", "#c46bb0"])
        c.rect(-5, hz, 970, H - hz + 5, fill=lin(90, lighten(sea, 0.25), darken(sea, 0.35)))
        for k in range(rng.randint(4, 6)):
            y = hz + 10 + k * (H - hz) / 6.5
            wdt = sr * (1.7 - k * 0.2) * rng.uniform(0.85, 1.1)
            c.shape("rrect", sx - wdt / 2 + rng.uniform(-15, 15), y, wdt, 5 + k * 1.5,
                    fill=A(sun_g[0], 80 - k * 10), adj=50)
        det.append("a glassy pastel sea reflecting the sun")
    # columns
    ncol = rng.choice([0, 1, 2, 2])
    col_c = pick(rng, ["#f1eef6", "#e8e0f0", "#f4ece6"])
    xs = []
    if ncol:
        sides = [-1, 1] if ncol == 2 else [pick(rng, [-1, 1])]
        for sd in sides:
            x = rng.uniform(90, 190) if sd < 0 else rng.uniform(770, 870)
            hh = rng.uniform(250, 340)
            column(c, x, hz + rng.uniform(40, 90), hh, rng.uniform(34, 46), col_c)
            xs.append(x)
        det.append("white Greek columns" if ncol == 2 else "a white Greek column")
    if rng.random() < 0.5:
        pc = pick(rng, ["#5b2a86", "#3a1c71", "#7a3b8f"])
        x = pick(rng, [rng.uniform(40, 110), rng.uniform(850, 920)]) if not xs else (
            rng.uniform(250, 330) if xs[0] > 480 and len(xs) == 1 else rng.uniform(40, 90))
        palm(c, rng, x, H + 5, rng.uniform(240, 300), pc, rng.uniform(-0.3, 0.3), fronds=6)
        det.append("a purple palm tree")
    # floating shapes
    kinds = rng.sample(["sphere", "cube", "pyramid", "torus"], rng.randint(2, 3))
    slots = [(rng.uniform(230, 320), rng.uniform(90, 180), 1.0), (rng.uniform(640, 730), rng.uniform(90, 180), 1.0),
             (rng.uniform(300, 400) if sx > 480 else rng.uniform(560, 660), rng.uniform(430, 470), 1.25)]
    rng.shuffle(slots)
    accents = rng.sample([("#01cdfe", "cyan"), ("#ff71ce", "pink"), ("#b967ff", "purple"), ("#05ffa1", "mint"),
                          ("#fffb96", "pale yellow")], len(kinds))
    sh = (14, 12, A("#2b1055", 30))
    names = []
    for kind, (x, y, k), (col, cname) in zip(kinds, slots, accents):
        sz = rng.uniform(70, 100) * k
        if k > 1:
            c.ell(x, y + sz * 0.55, sz * 0.5, sz * 0.1, fill=A("#1a0b2e", 35), soft=6)
        if kind == "sphere":
            c.circle(x, y, sz * 0.5, fill=lin(45, "#ffffff", col, darken(col, 0.45)), shadow=sh)
        elif kind == "cube":
            c.shape_c("cube", x, y, sz, sz, fill=lin(45, lighten(col, 0.5), col), adj=28, shadow=sh)
        elif kind == "pyramid":
            c.shape_c("tri", x, y, sz * 1.1, sz, fill=lin(0, lighten(col, 0.55), col, darken(col, 0.4)), shadow=sh)
        else:
            c.shape_c("donut", x, y, sz * 1.25, sz * 0.8, fill=lin(90, lighten(col, 0.6), col, darken(col, 0.4)),
                      adj=26, shadow=sh, rot=rng.uniform(-25, 25))
        names.append(f"{'glossy ' if kind == 'sphere' else ''}{cname} {kind}")
    det.append("a floating " + ", ".join(names[:-1]) + " and " + names[-1])
    for _ in range(rng.randint(2, 3)):
        ss = rng.uniform(12, 22)
        c.shape_c("star4", rng.uniform(40, 920), rng.uniform(30, hz - 40), ss, ss, fill="#ffffff", adj=10,
                  glow=(5, A("#ffffff", 60)))
    subj = pick(rng, ["vaporwave scene", "vaporwave aesthetic composition", "dreamy vaporwave landscape",
                      "retro vaporwave sunset"])
    det.append(f"a pastel {sky_name} sky")
    return mp(rng, subj, det, ["pastel", "90s", "aesthetic", "dreamy"], "vaporwave aesthetic"), c.dsl()


# ------------------------------------------------------------------ 70s retro
RETRO_BANDS = [
    (["#9c2c2c", "#d9622b", "#e8a33d", "#f2d27a"], "rust, orange and mustard"),
    (["#264653", "#2a9d8f", "#e9c46a", "#f4a261", "#e76f51"], "teal, mustard and terracotta"),
    (["#5f0f40", "#9a031e", "#e36414", "#fb8b24"], "maroon, red and orange"),
    (["#3d405b", "#e07a5f", "#f2cc8f", "#81b29a"], "slate, coral, sand and sage"),
    (["#6b2d5c", "#c94b4b", "#f0803c", "#ffc56e"], "plum, red, orange and gold"),
    (["#7f4f24", "#b6763b", "#dda15e", "#e9c46a"], "brown, caramel and mustard"),
]
RETRO_BG = [("#f3e6cf", "cream"), ("#f6ead2", "cream"), ("#efe2c6", "beige"), ("#2b1d16", "dark brown"),
            ("#fbe3d0", "peach"), ("#1f2a44", "navy")]


def retro_cloud(c, x, y, s, col, shade):
    c.rect(x - 60 * s, y - 14 * s, 120 * s, 28 * s, fill=col)
    c.circle(x - 32 * s, y - 14 * s, 24 * s, fill=col)
    c.circle(x + 6 * s, y - 24 * s, 32 * s, fill=col)
    c.circle(x + 40 * s, y - 10 * s, 20 * s, fill=col)
    c.shape("rrect", x - 72 * s, y - 2 * s, 144 * s, 18 * s, fill=col, adj=50, shadow=(0, 4, A(shade, 30)))


def sunburst(c, cx, cy, n, R, col, rot0=0.0):
    """Alternating wedge rays around (cx, cy) as a single freeform."""
    segs = []
    for k in range(n):
        a0 = math.radians(rot0 + 360 * k / n)
        a1 = a0 + math.pi / n
        segs.append(f"M{P(cx, cy)} L{P(cx + R * math.cos(a0), cy + R * math.sin(a0))} "
                    f"L{P(cx + R * math.cos(a1), cy + R * math.sin(a1))} Z")
    c.path(" ".join(segs), fill=col)


def wavy_band(y, amp, wl, phase, bottom=545):
    pts, x, k = [], -10.0, 0
    while x < 970 + wl / 2:
        pts.append((x, y + amp * math.sin(phase + math.pi * k)))
        x += wl / 2
        k += 1
    return smooth_path(pts) + f" L{P(pts[-1][0], bottom)} L{P(-10, bottom)} Z"


@register("retro_70s", weight=1.1)
def gen_70s(rng):
    c = Canvas()
    bands, band_name = pick(rng, RETRO_BANDS)
    bgc, bg_name = pick(rng, RETRO_BG)
    dark_bg = lum(bgc) < 0.4
    mode = rng.choice(["rainbow", "rainbow", "sunset", "waves"])
    det = []
    burst_col = lighten(bgc, 0.08) if dark_bg else darken(bgc, 0.05)
    if mode == "rainbow":
        c.bg(bgc)
        cx = rng.uniform(380, 580)
        base = rng.uniform(390, 470)
        R = rng.uniform(250, 320)
        if rng.random() < 0.4:
            sunburst(c, cx, base, rng.choice([16, 20, 24]), 900, burst_col, rng.uniform(0, 20))
            det.append("a subtle sunburst behind it")
        seq = list(bands) if rng.random() < 0.5 else list(reversed(bands))
        t = R * rng.uniform(0.45, 0.6) / len(seq)
        if rng.random() < 0.5:
            sc = bands[-1] if dark_bg else bands[0]
            for k in range(rng.randint(5, 9)):
                ss = rng.uniform(14, 26)
                c.shape_c("star4", rng.uniform(30, 930), rng.uniform(30, base - 60), ss, ss, fill=sc, adj=15)
            det.append("little sparkles")
        for k, col in enumerate(seq):
            r = R - k * t
            c.shape("pie", cx - r, base - r, 2 * r, 2 * r, fill=col, adj=[180, 0])
        r = R - len(seq) * t
        c.shape("pie", cx - r, base - r, 2 * r, 2 * r, fill=bgc, adj=[180, 0])
        if rng.random() < 0.5:
            sc = pick(rng, ["#ffc94a", "#f4a261", "#ffd56b"])
            c.shape("pie", cx - r * 0.6, base - r * 0.6, 1.2 * r, 1.2 * r, fill=sc, adj=[180, 0])
            det.append(f"{article(color_name(sc))} {color_name(sc)} half-sun in the middle")
        if rng.random() < 0.5:
            grd = darken(bgc, 0.12) if not dark_bg else lighten(bgc, 0.1)
            c.rect(-5, base, 970, H - base + 5, fill=grd)
            if rng.random() < 0.6:
                cc = "#fffaf0" if not dark_bg else "#f3e6cf"
                for sd in (-1, 1):
                    retro_cloud(c, cx + sd * (R - t * len(seq) / 2), base, rng.uniform(0.75, 1.0), cc, "#000000")
                det.append("puffy clouds at both ends")
        else:
            hc = [mix(bands[0], bgc, 0.35), bands[0]]
            for k, col in enumerate(hc):
                c.path(wavy_band(base - 10 + k * 45, rng.uniform(12, 22), rng.uniform(500, 800),
                                 rng.uniform(0, 6.28)), fill=col)
            det.append("rolling hills in front")
        subj = pick(rng, ["70s rainbow", "retro rainbow arch", "groovy rainbow", "vintage rainbow"])
        det = [f"{len(seq)} thick {band_name} bands", f"{article(bg_name)} {bg_name} background"] + det
        short = "retro rainbow"
    elif mode == "sunset":
        c.bg(lin(90, bgc, mix(bgc, bands[-1], 0.5)))
        hz = rng.uniform(330, 390)
        cx = rng.uniform(300, 660)
        if rng.random() < 0.4:
            sunburst(c, cx, hz, rng.choice([18, 24]), 900, A(bands[-1], 25), rng.uniform(0, 20))
            det.append("sunburst rays")
        R = rng.uniform(220, 300)
        seq = list(bands)
        t = R * 0.5 / len(seq)
        for k, col in enumerate(seq):
            c.circle(cx, hz, R - k * t, fill=col)
        sr = R - len(seq) * t
        sc = pick(rng, ["#ffd56b", "#fff1c1", "#ffc94a"])
        c.circle(cx, hz, sr, fill=sc)
        if rng.random() < 0.5:
            c.rect(-5, hz, 970, H - hz + 5, fill=lin(90, bands[0], darken(bands[0], 0.35)))
            for k in range(rng.randint(5, 7)):
                y = hz + 12 + k * (H - hz) / 7
                wdt = sr * (1.6 - k * 0.15) * rng.uniform(0.8, 1.1)
                c.shape("rrect", cx - wdt / 2 + rng.uniform(-20, 20), y, wdt, 6 + k, fill=A(sc, 85 - k * 8), adj=50)
            det.append("a calm sea with sun reflections")
        else:
            for k, col in enumerate(bands[:3]):
                c.path(wavy_band(hz + 5 + k * 55, rng.uniform(15, 30), rng.uniform(450, 750), rng.uniform(0, 6.28)),
                       fill=darken(col, 0.1 * k))
            det.append("layered rolling hills")
        if rng.random() < 0.5:
            segs = []
            for _ in range(rng.randint(2, 4)):
                bx, by, bs = rng.uniform(150, 810), rng.uniform(50, hz - R - 10), rng.uniform(10, 18)
                segs.append(f"M{P(bx - bs, by - bs * 0.4)} Q{P(bx - bs * 0.4, by - bs * 0.6)} {P(bx, by)} "
                            f"Q{P(bx + bs * 0.4, by - bs * 0.6)} {P(bx + bs, by - bs * 0.4)}")
            c.path(" ".join(segs), fill="none", stroke=darken(bands[0], 0.3), sw=3)
            det.append("a few birds")
        subj = pick(rng, ["retro 70s sunset", "vintage sunset", "groovy sunset", "70s style sunset"])
        det = [f"a sun with concentric {band_name} rings", f"{article(bg_name)} {bg_name} sky"] + det
        short = "retro sunset"
    else:
        c.bg(bgc)
        seq = list(bands) + list(bands)[: rng.randint(0, 2)]
        if rng.random() < 0.6:
            sx, sy = rng.uniform(150, 810), rng.uniform(80, 140)
            sr = rng.uniform(45, 70)
            for k, col in enumerate(reversed(bands[-3:])):
                c.circle(sx, sy, sr + (3 - k) * 16, fill=col)
            c.circle(sx, sy, sr, fill=pick(rng, ["#ffd56b", "#fff1c1"]))
            det.append("a ringed retro sun")
        n = len(seq)
        y0 = rng.uniform(230, 270)
        wl = rng.uniform(420, 640)
        amp = rng.uniform(22, 40)
        ph = rng.uniform(0, 6.28)
        for k, col in enumerate(seq):
            c.path(wavy_band(y0 + k * (H - y0) / n, amp, wl, ph + k * 0.3), fill=col)
        subj = pick(rng, ["groovy 70s wavy stripes", "retro wave pattern", "70s style flowing bands"])
        det = [f"{n} wavy {band_name} stripes", f"{article(bg_name)} {bg_name} background"] + det
        short = "groovy waves"
    return mp(rng, subj, det, ["retro", "70s", "vintage", "flat vector", "groovy", "mid-century"], short), c.dsl()
