"""Famous art as native PowerPoint shape homages.

A) Public-domain masterpieces (Van Gogh, Hokusai, Hiroshige, Munch, Mondrian,
   Kandinsky, Malevich, Klimt, Monet, Seurat, Vermeer, Leonardo), each with
   composition jitter and optional "reimagined" colourways named in the prompt.
B) Art-movement styles applied to varied subjects (Starry-Night skies over other
   subjects, pop-art panels, colour field, art deco, paper cut-outs, pointillism).

Still-copyrighted modern artists are never named: only the movement/style is.
Numbers cost tokens (Qwen splits digits), so paths use few points and
quadratic midpoint smoothing (`_qpath`) instead of cubic splines.
"""
import math

from .common import (A, Canvas, P, darken, lighten, lin, mix, rad, register, shift_hue)

W, H = 960, 540


# ====================================================================== helpers
def _cap(rng, p):
    r = rng.random()
    if r < 0.12:
        p = p.lower()
    else:
        p = p[0].upper() + p[1:]
    if rng.random() < 0.22:
        p += "."
    return p


def _qpath(pts, closed=False):
    """Smooth curve through pts using quadratic beziers between midpoints (cheap)."""
    n = len(pts)
    if n == 2:
        return f"M{P(*pts[0])} L{P(*pts[1])}"
    if closed:
        m = lambda i: ((pts[i % n][0] + pts[(i + 1) % n][0]) / 2, (pts[i % n][1] + pts[(i + 1) % n][1]) / 2)
        d = f"M{P(*m(n - 1))}"
        for i in range(n):
            d += f" Q{P(*pts[i])} {P(*m(i))}"
        return d + " Z"
    d = f"M{P(*pts[0])}"
    for i in range(1, n - 1):
        end = pts[-1] if i == n - 2 else ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
        d += f" Q{P(*pts[i])} {P(*end)}"
    return d


def _f(v):
    v = round(v, 1)
    return str(int(v)) if v == int(v) else str(v)


def _arc(c, cx, cy, r, a0, a1, thick, fill, **kw):
    """Block arc (outer radius r, band thickness thick) from angle a0 to a1 clockwise (0 = 3 o'clock)."""
    thick = min(thick, r)
    c.add(f"blkarc {round(cx - r)} {round(cy - r)} {round(2 * r)} {round(2 * r)} fill={fill} "
          f"adj={round(a0) % 360},{round(a1) % 360},{_f(thick / (2 * r) * 100)}" + Canvas._attrs(**kw))


def _way(rng, ways, classic_p=0.55):
    """Pick a colourway dict; 'classic' with probability classic_p."""
    if rng.random() < classic_p:
        return "classic", ways["classic"]
    k = rng.choice([k for k in ways if k != "classic"])
    return k, ways[k]


def _with_way(rng, base, words):
    """Attach a colourway phrase (or nothing for the classic palette)."""
    if not words:
        return base
    return rng.choice([
        f"{base} in {words}", f"{base}, reimagined in {words}", f"{base} but in {words}",
        f"{base} recoloured in {words}", f"{base}, {words} version",
    ])


def _jit(rng, v, d):
    return v + rng.uniform(-d, d)


# ====================================================================== 1. Starry Night
SN_WAYS = {
    "classic": dict(sky=["#0a1a46", "#1c3f8c", "#3567b0"], swirl=["#9cc3ec", "#d8e9f7", "#6f9fdc", "#f1ecb8"],
                    star="#fff6cc", halo="#f3d34a", moon="#f7b52c", hill=["#4670b0", "#1f3c78"],
                    town="#233462", win="#f6d24e", cyp=["#0d1710", "#2f4326"], cypl="#587a43", words=None),
    "pink": dict(sky=["#1c1040", "#4a2a7a", "#2f8f9d"], swirl=["#ff9ccf", "#ffe0f0", "#5fe0d0", "#fff1b8"],
                 star="#fff2fa", halo="#ff7ac1", moon="#ffd166", hill=["#2a9d8f", "#164e63"],
                 town="#2b1b4a", win="#ffd166", cyp=["#1a0f2e", "#40245e"], cypl="#c86fb5", words="pink and teal"),
    "neon": dict(sky=["#05010f", "#1a0638", "#2b0b5c"], swirl=["#2de2e6", "#f6019d", "#7d5cff", "#fdf500"],
                 star="#ffffff", halo="#2de2e6", moon="#ff3864", hill=["#3b0a6b", "#16032e"],
                 town="#0d0221", win="#fdf500", cyp=["#05010f", "#22094a"], cypl="#f6019d", words="neon colours"),
    "pastel": dict(sky=["#8fa8e0", "#b7c4ef", "#e4d5f3"], swirl=["#ffffff", "#fbd3e9", "#c7f0e8", "#fff3b0"],
                   star="#fffdf2", halo="#ffe08a", moon="#ffb6a3", hill=["#a3c9a8", "#7fa7c9"],
                   town="#6d7fb3", win="#fff3b0", cyp=["#5b6c9c", "#8a9ac9"], cypl="#c6d4f2", words="soft pastels"),
    "sunset": dict(sky=["#2a0f3d", "#7a2860", "#d9584a"], swirl=["#ffb86b", "#ffe3a8", "#f27a5e", "#fff4d6"],
                   star="#fff4d6", halo="#ffb347", moon="#ffe066", hill=["#6b2a5c", "#3a1640"],
                   town="#2a1030", win="#ffd166", cyp=["#14081c", "#3e1a3a"], cypl="#a8466a",
                   words="sunset oranges and purples"),
    "gold": dict(sky=["#050505", "#141414", "#262420"], swirl=["#d4af37", "#f3e2a0", "#9c7a2b", "#fff6d5"],
                 star="#fff6d5", halo="#d4af37", moon="#f0c75e", hill=["#3a3428", "#1c1a15"],
                 town="#0d0d0b", win="#f0c75e", cyp=["#000000", "#1d1a12"], cypl="#8a6d2a", words="black and gold"),
    "mono": dict(sky=["#020b1f", "#0b2552", "#1a4480"], swirl=["#7fb2f0", "#cfe4ff", "#3d7bd1", "#eaf4ff"],
                 star="#ffffff", halo="#8ec5ff", moon="#dceeff", hill=["#22508f", "#0d2a5a"],
                 town="#081a3a", win="#cfe4ff", cyp=["#020814", "#0d2244"], cypl="#2f5f9f", words="monochrome blues"),
}


def _sn_sky(c, rng, w, top=0, bottom=420, swirl_main=True, n_stars=None):
    """Starry-Night sky: wind strokes, double swirl, star halos, crescent moon."""
    sk, sw = w["sky"], w["swirl"]
    c.bg(lin(90, sk[0], (sk[1], 55), sk[2]))
    # broad wind strokes
    for k in range(2):
        y0 = top + 55 + k * (bottom - top) * 0.5 + rng.uniform(-15, 15)
        amp = rng.uniform(18, 30) * (1 if k else -1)
        pts = [(-30, y0), (300, y0 - amp), (640, y0 + amp), (990, y0 - amp * 0.5)]
        c.path(_qpath(pts), fill="none", stroke=A(sw[k], rng.randint(40, 55)), sw=rng.randint(14, 22))
    info = {}
    if swirl_main:
        sx, sy = rng.uniform(380, 500), rng.uniform(top + 160, top + 200)
        R = rng.uniform(62, 74)
        # rolling wave flowing into the big swirl
        c.path(_qpath([(-20, sy + 100), (sx - 210, sy + 90), (sx - 150, sy - R), (sx, sy - R + 6)]),
               fill="none", stroke=A(sw[1], 60), sw=15)
        _arc(c, sx, sy, R, 140, 30, R * 0.22, A(sw[0], 85))
        _arc(c, sx + 6, sy + 4, R * 0.66, 290, 190, R * 0.17, A(sw[1], 90))
        _arc(c, sx + 2, sy + 6, R * 0.36, 80, 320, R * 0.14, A(sw[3], 95))
        c.circle(sx + 4, sy + 6, R * 0.12, fill=sw[3], glow=(8, A(sw[3], 50)))
        # smaller counter swirl to the right
        tx, ty, r2 = sx + R * 1.95, sy + rng.uniform(-5, 20), R * 0.58
        _arc(c, tx, ty, r2, 330, 220, r2 * 0.26, A(sw[2], 85))
        if rng.random() < 0.5:
            _arc(c, tx - 4, ty + 2, r2 * 0.55, 120, 20, r2 * 0.24, A(sw[1], 85))
        info["swirl"] = (sx, sy, R)
    # little comma-like brush swirls
    for _ in range(1 if swirl_main else 2):
        r = rng.uniform(26, 44)
        a0 = rng.choice([150, 200, 330, 20])
        _arc(c, rng.uniform(60, 760), top + rng.uniform(60, bottom - 110), r, a0, a0 + rng.uniform(140, 200), r * 0.22,
             A(rng.choice(sw[:3]), 55))
    # moon
    mx, my = rng.uniform(800, 870), rng.uniform(top + 70, top + 95)
    c.circle(mx, my, 64, fill=rad((lighten(w["halo"], 0.5), 0), (A(w["halo"], 70), 40), (A(w["halo"], 0), 100)))
    c.shape_c("moon", mx + 6, my, 34, 64, fill=w["moon"], adj=rng.randint(40, 55), rot=rng.randint(-25, 5),
              flip="h", glow=(10, A(w["moon"], 60)))
    # stars with halos
    spots = [(90, 70), (250, 45), (330, 130), (600, 60), (700, 150), (210, 215), (780, 250), (60, 260),
             (560, 300), (900, 230)]
    rng.shuffle(spots)
    n = n_stars or rng.randint(5, 6)
    placed = 0
    for x, y in spots:
        if placed >= n:
            break
        x, y = _jit(rng, x, 25), top + _jit(rng, y, 18)
        if math.hypot(x - mx, y - my) < 110 or y > bottom - 50:
            continue
        if "swirl" in info and math.hypot(x - info["swirl"][0], y - info["swirl"][1]) < info["swirl"][2] + 30:
            continue
        r = rng.uniform(7, 10)
        if placed < 2:
            c.circle(x, y, r * 3.2, fill=rad((A(w["halo"], 60), 0), (A(sw[1], 35), 60), (A(sw[0], 0), 100)))
        c.circle(x, y, r, fill=w["star"], glow=(r * 1.6, A(w["halo"], 80)))
        placed += 1
    return info


def _cypress(c, rng, w, x, base, top, width):
    """Flame-like cypress: jagged polygon of upward-licking tongues plus inner strokes."""
    hw = width / 2
    hh = base - top
    left, right = [], []
    n = 5
    for i in range(n):
        t = (i + 0.3) / n
        wd = hw * (1 - t * 0.9) ** 0.7
        y = base - hh * t
        left += [(x - wd * 1.05 + rng.uniform(-8, 8), y - hh / n * 0.2), (x - wd * 0.5, y - hh / n * 0.6)]
        right += [(x + wd + rng.uniform(-8, 8), y - hh / n * 0.5), (x + wd * 0.45, y - hh / n * 0.95)]
    pts = [(x - hw * 0.7, base + 10)] + left + [(x + rng.uniform(-8, 8), top)] + right[::-1] + [(x + hw * 0.7, base + 10)]
    c.poly(pts, fill=lin(0, w["cyp"][0], w["cyp"][1], w["cyp"][0]))
    k = rng.choice([-1, 1])
    c.path(_qpath([(x + k * hw * 0.25, base), (x - k * hw * 0.25, base - hh * 0.45), (x + k * hw * 0.1, top + hh * 0.18)]),
           fill="none", stroke=A(w["cypl"], 70), sw=4)


def _sn_village(c, rng, w, x0, x1, ground, n=None):
    """Little houses with lit windows and a church spire."""
    n = n or 3
    church = rng.uniform(x0 + (x1 - x0) * 0.35, x0 + (x1 - x0) * 0.6)
    c.shape("tri", church - 9, ground - 118, 18, 82, fill=darken(w["town"], 0.2))
    c.rect(church - 14, ground - 40, 28, 40, fill=w["town"])
    xs = [x0 + (x1 - x0) * (k + 0.5) / n + rng.uniform(-20, 20) for k in range(n)]
    for k, x in enumerate(xs):
        if abs(x - church) < 45:
            x = church + (50 if x > church else -50)
        hw, hh = rng.uniform(30, 44), rng.uniform(20, 30)
        col = w["town"]
        c.rect(x - hw / 2, ground - hh, hw, hh + 4, fill=col)
        c.shape("tri", x - hw / 2 - 3, ground - hh - 14, hw + 6, 15, fill=darken(col, 0.25))
        if k % 2 == 0:
            c.rect(x - 3, ground - hh * 0.65, 6, 6, fill=w["win"], glow=(4, w["win"]))


def _sn_hills(c, rng, w, y_back, y_front):
    h0, h1 = w["hill"]
    pts = [(-20, y_back + 10), (240, y_back - 30), (620, y_back + 15), (980, y_back - 20)]
    c.path(_qpath(pts) + " L980 545 L-20 545 Z", fill=lin(90, h0, h1), stroke=A(w["swirl"][0], 50), sw=4)
    pts2 = [(-20, y_front), (420, y_front - 20), (980, y_front + 5)]
    c.path(_qpath(pts2) + " L980 545 L-20 545 Z", fill=lin(90, mix(h1, h0, 0.3), darken(h1, 0.35)))


@register("famous_starry_night", weight=1.5)
def gen_starry_night(rng):
    way, w = _way(rng, SN_WAYS)
    c = Canvas()
    _sn_sky(c, rng, w, bottom=400)
    _sn_hills(c, rng, w, rng.uniform(385, 405), rng.uniform(470, 485))
    _sn_village(c, rng, w, rng.uniform(300, 360), rng.uniform(760, 840), rng.uniform(478, 492))
    left = rng.random() < 0.8
    cx = rng.uniform(120, 220) if left else rng.uniform(760, 850)
    _cypress(c, rng, w, cx, 545, rng.uniform(20, 70), rng.uniform(110, 140))
    base = rng.choice([
        "The Starry Night by Van Gogh", "Van Gogh's The Starry Night", "Van Gogh's Starry Night in PowerPoint shapes",
        "recreate The Starry Night by Vincent van Gogh", "Starry Night (Van Gogh, 1889) as shape art",
        "a Starry Night homage after Van Gogh", "Vincent van Gogh's Starry Night, flat vector",
        "the starry night painting by van gogh", "Make Van Gogh's Starry Night",
    ])
    if rng.random() < 0.45:
        base += rng.choice([
            " with a swirling sky, crescent moon, glowing stars, cypress tree and sleepy village",
            ": swirling blue sky, halo stars, a yellow crescent moon and a dark cypress",
            " with swirls, star halos, a church spire and rolling hills",
            ", swirling night sky over a little village",
        ])
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 2. The Great Wave
GW_WAYS = {
    "classic": dict(sky=["#9d9480", "#ddd1b3", "#f0e6cc"], deep="#1b3765", mid="#2f5f92", light="#86abc8",
                    foam="#f6f0e2", fuji="#2c3f63", boat="#d9c896", words=None),
    "pink": dict(sky=["#f2a7c3", "#fbd3e0", "#fff0f5"], deep="#5b2a86", mid="#a14ea8", light="#e6a3d4",
                 foam="#fff7fb", fuji="#6d3b8f", boat="#ffd6a5", words="pink and purple"),
    "neon": dict(sky=["#0b0221", "#2a0b4f", "#4a1170"], deep="#06233f", mid="#0a6f8f", light="#2de2e6",
                 foam="#e8ffff", fuji="#f6019d", boat="#fdf500", words="neon colours"),
    "pastel": dict(sky=["#cde7f0", "#f6e7d8", "#fdf6ee"], deep="#6f9fc8", mid="#9fc3df", light="#cfe4f2",
                   foam="#ffffff", fuji="#b7a6d8", boat="#ffd8b1", words="soft pastels"),
    "sunset": dict(sky=["#c2412d", "#f08a3c", "#ffd08a"], deep="#1b1a4a", mid="#3a3a7a", light="#8a7fc0",
                   foam="#fff1dc", fuji="#5a2a4a", boat="#ffcf70", words="sunset colours"),
    "teal": dict(sky=["#d9cfae", "#eee5cb", "#f7f0dd"], deep="#0d4a4a", mid="#1f7a72", light="#7cc6b8",
                 foam="#f8f5e9", fuji="#2e5a57", boat="#e2c58f", words="teal and cream"),
    "red": dict(sky=["#3a0d0d", "#7a1d1d", "#b8432f"], deep="#120f14", mid="#3b2f3a", light="#9a8a8f",
                foam="#f3e9dc", fuji="#d9a441", boat="#d9a441", words="a dramatic red sky"),
}


def _claw(c, x, y, ang, s, col):
    c.shape_c("moon", x, y, s * 0.6, s, fill=col, adj=62, rot=ang)


def _boat(c, x0, y0, x1, y1, w, crew=True):
    """Long slim oshiokuri boat from (x0,y0) to (x1,y1) with a crouching crew."""
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    nx, ny = -dy / L * 7, dx / L * 7
    c.poly([(x0, y0), (x1, y1), (x1 - dx * 0.04 + nx, y1 - dy * 0.04 + ny), (x0 + dx * 0.06 + nx, y0 + dy * 0.06 + ny)],
           fill=w["boat"], stroke=w["deep"], sw=2)
    if crew:
        for t in (0.3, 0.5, 0.7):
            c.circle(x0 + dx * t - nx * 0.9, y0 + dy * t - ny * 0.9, 5, fill=w["deep"])


@register("famous_great_wave", weight=1.5)
def gen_great_wave(rng):
    way, w = _way(rng, GW_WAYS)
    c = Canvas()
    sk = w["sky"]
    c.bg(lin(90, sk[0], (sk[1], 30), sk[2]))
    if way == "neon":
        for _ in range(5):
            c.circle(rng.uniform(620, 940), rng.uniform(20, 200), rng.uniform(1.5, 3), fill="#ffffff")
    dx, dy = rng.uniform(-25, 25), rng.uniform(-10, 15)
    s = rng.uniform(0.95, 1.05)
    X = lambda x: x * s + dx
    Y = lambda y: (y - 300) * s + 300 + dy
    # Mount Fuji in the trough
    fx, fy = rng.uniform(640, 700), 430
    c.poly([(fx - 95, fy), (fx - 14, fy - 52), (fx + 14, fy - 52), (fx + 95, fy)], fill=w["fuji"])
    c.poly([(fx - 33, fy - 31), (fx - 14, fy - 52), (fx + 14, fy - 52), (fx + 33, fy - 31), (fx + 12, fy - 36),
            (fx, fy - 30), (fx - 12, fy - 37)], fill=w["foam"])
    # sea behind
    c.rect(-10, fy - 4, 980, 140, fill=lin(90, w["mid"], w["deep"]))
    # the great wave
    d = (f"M-10 545 L-10 {round(Y(330))} Q{P(X(50), Y(190))} {P(X(200), Y(115))} Q{P(X(300), Y(58))} {P(X(410), Y(52))} "
         f"Q{P(X(520), Y(46))} {P(X(580), Y(112))} Q{P(X(612), Y(172))} {P(X(560), Y(200))} "
         f"Q{P(X(535), Y(160))} {P(X(480), Y(152))} Q{P(X(425), Y(150))} {P(X(415), Y(225))} "
         f"Q{P(X(425), Y(350))} {P(X(560), Y(440))} Q{P(X(620), Y(475))} {P(X(720), Y(485))} L{round(X(720))} 545 Z")
    c.path(d, fill=lin(20, w["deep"], (w["mid"], 75), w["light"]))
    # pale blue band under the crest
    c.path(_qpath([(X(140), Y(200)), (X(300), Y(96)), (X(470), Y(84)), (X(545), Y(130))]), fill="none",
           stroke=A(w["light"], 60), sw=30, soft=10)
    # foam veins along the back
    for k in range(3):
        o = 40 + k * 40
        c.path(_qpath([(X(-10 + o * 0.3), Y(340 + o * 1.1)), (X(100 + o * 0.6), Y(170 + o)), (X(330 + o * 0.3), Y(80 + o))]),
               fill="none", stroke=A(w["foam"], 85 - k * 15), sw=5 - k)
    # white crest along the top of the lip
    c.path(_qpath([(X(200), Y(130)), (X(320), Y(58)), (X(500), Y(50)), (X(590), Y(118)), (X(562), Y(190))]),
           fill="none", stroke=w["foam"], sw=12)
    # claw-like foam fingers hanging from the lip
    lip = [(X(330), Y(64), 200), (X(395), Y(56), 185), (X(460), Y(55), 170), (X(520), Y(66), 150),
           (X(570), Y(100), 125), (X(588), Y(145), 95), (X(565), Y(185), 65), (X(525), Y(170), 35),
           (X(482), Y(160), 20), (X(445), Y(165), 10)]
    for x, y, a in lip:
        if rng.random() < 0.85:
            _claw(c, x, y + 12, a + rng.uniform(-8, 8), rng.uniform(36, 46), w["foam"])
    # spray falling toward Fuji
    for _ in range(rng.randint(4, 6)):
        c.circle(X(rng.uniform(600, 780)), Y(rng.uniform(120, 300)), rng.uniform(3, 6), fill=A(w["foam"], 90))
    # right-hand swell with a boat climbing it
    c.path(_qpath([(460, 545), (560, 455), (760, 420), (980, 330)]) + " L980 545 Z",
           fill=lin(90, w["mid"], w["deep"]))
    c.path(_qpath([(600, 450), (760, 418), (980, 335)]), fill="none", stroke=A(w["foam"], 85), sw=6)
    c.path(_qpath([(640, 480), (790, 450), (980, 380)]), fill="none", stroke=A(w["light"], 70), sw=4)
    _boat(c, X(735), 440, X(925), 372, w, crew=False)
    # boat in the trough beneath the wave
    _boat(c, X(460), Y(452), X(700), Y(478), w)
    # small foreground wave echoing Fuji
    bx = X(rng.uniform(300, 360))
    c.path(_qpath([(bx - 170, 545), (bx - 60, 480), (bx, 420), (bx + 70, 480), (bx + 180, 545)]),
           fill=lin(90, w["light"], w["mid"], w["deep"]))
    c.poly([(bx - 48, 452), (bx - 22, 428), (bx, 420), (bx + 25, 428), (bx + 52, 452), (bx + 30, 444), (bx + 14, 456),
            (bx, 442), (bx - 14, 456), (bx - 30, 444)], fill=w["foam"])
    base = rng.choice([
        "The Great Wave off Kanagawa by Hokusai", "Hokusai's Great Wave off Kanagawa",
        "recreate the great wave off kanagawa", "Hokusai great wave, flat vector",
        "The Great Wave (Katsushika Hokusai) in PowerPoint shapes", "a Great Wave off Kanagawa homage",
        "Make Hokusai's The Great Wave", "the great wave by hokusai as shape art",
        "Katsushika Hokusai's Great Wave woodblock print",
    ])
    if rng.random() < 0.45:
        base += rng.choice([
            " with clawing white foam, boats and a tiny Mount Fuji",
            ": a towering wave curling over rowing boats, Mt Fuji in the distance",
            ", giant curling wave with foam fingers and snowy Fuji",
            " with fishing boats in the trough",
        ])
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 3. The Scream
SC_WAYS = {
    "classic": dict(sky=["#c8372d", "#f2b84b", "#e5642e", "#f6d06e", "#b8322a"], bg=["#d9532c", "#f0a046"],
                    water=["#1f3e66", "#3f6d9c"], land="#2f4a3c", deck=["#a4552a", "#d48344"], rail="#5e2f1c",
                    rail2="#38608f", body=["#241f2c", "#3e3444"], skin=["#e6d6a6", "#c4ab72"], dark="#231a14",
                    words=None),
    "neon": dict(sky=["#f6019d", "#2de2e6", "#ff3864", "#fdf500", "#7d1fd8"], bg=["#2b0b5c", "#f6019d"],
                 water=["#0d0221", "#261447"], land="#140a2e", deck=["#3b0f6b", "#7d1fd8"], rail="#2de2e6",
                 rail2="#f6019d", body=["#05010f", "#1a0638"], skin=["#c9fbff", "#7ff3f7"], dark="#0d0221",
                 words="neon colours"),
    "pastel": dict(sky=["#f7a8b8", "#fde2a7", "#f9c4d2", "#c3e4f0", "#f4b6c2"], bg=["#f8c8d4", "#fde9c0"],
                   water=["#8fb3d9", "#c3d9ef"], land="#9cc5a1", deck=["#e9b7a0", "#f3d3c2"], rail="#b07c8c",
                   rail2="#8fb3d9", body=["#6d6a8f", "#8f8bb3"], skin=["#fff4dc", "#f1dcb0"], dark="#4a4560",
                   words="soft pastels"),
    "blue": dict(sky=["#1d3c78", "#6fa3d8", "#2b5ea8", "#a9cdf0", "#16305f"], bg=["#1a3466", "#5c8fca"],
                 water=["#0b1a33", "#203c66"], land="#0f2240", deck=["#2a4a7a", "#4c74aa"], rail="#0a1830",
                 rail2="#a9cdf0", body=["#070d1a", "#152542"], skin=["#e3eefb", "#a9c2e0"], dark="#070d1a",
                 words="cool blues"),
    "green": dict(sky=["#2f6b3a", "#c8e07a", "#5a9a48", "#e9f2a0", "#24502c"], bg=["#3b7a42", "#b5d66a"],
                  water=["#3a2a5c", "#5a4a8a"], land="#1f2f22", deck=["#8a6a3a", "#b5905a"], rail="#3d2a14",
                  rail2="#5a4a8a", body=["#1a1424", "#2e2440"], skin=["#f0e6c0", "#cdbd8a"], dark="#1a1424",
                  words="acid greens and violet"),
}


@register("famous_scream", weight=1.5)
def gen_scream(rng):
    way, w = _way(rng, SC_WAYS)
    c = Canvas()
    c.bg(lin(90, w["bg"][0], w["bg"][1]))
    # swirling blood-red sky bands
    n = rng.randint(5, 6)
    for k in range(n):
        y0 = 25 + k * 200 / n + rng.uniform(-6, 6)
        amp = rng.uniform(14, 26)
        ph = rng.uniform(0, 3)
        pts = [(-40 + i * 345, y0 + i * 8 + amp * math.sin(ph + i * 2.2)) for i in range(4)]
        c.path(_qpath(pts), fill="none", stroke=w["sky"][k % 5], sw=rng.randint(32, 44))
    # dark land on the right, fjord water in the middle
    hz = rng.uniform(235, 255)
    c.path(_qpath([(380, hz + 30), (560, hz - 25), (760, hz - 55), (980, hz - 30)]) + f" L980 {round(hz + 230)} L380 {round(hz + 200)} Z",
           fill=w["land"])
    c.path(_qpath([(-20, hz), (250, hz - 8), (420, hz + 25), (620, hz + 60), (980, hz + 90)]) + " L980 545 L-20 545 Z",
           fill=lin(90, w["water"][0], w["water"][1]))
    for k in range(2):
        yy = hz + 40 + k * 45
        c.path(_qpath([(60 + k * 80, yy), (300, yy - 20), (520, yy + 25), (780, yy + 60)]), fill="none",
               stroke=A(w["water"][1], 80), sw=10)
    c.path(_qpath([(-20, hz - 12), (90, hz - 34), (220, hz - 6)]) + " Z", fill=darken(w["land"], 0.15))
    # the bridge: deck, railing, two distant figures
    r0, r1 = rng.uniform(265, 285), rng.uniform(495, 515)
    c.poly([(-10, r0), (980, r1), (980, 545), (-10, 545)], fill=lin(90, w["deck"][0], w["deck"][1]))
    c.line(-10, r0 + 40, 980, 545 + 60, color=A(w["rail"], 55), width=5)
    c.line(-10, r0 + 18, 980, r1 + 30, color=w["rail2"], width=6)
    c.line(-10, r0, 980, r1, color=w["rail"], width=10)
    fx = rng.uniform(55, 120)
    for k, ox in enumerate((0, 24)):
        x = fx + ox
        y = r0 + (r1 - r0) * (x + 10) / 990
        c.shape("rrect", x - 7, y - 62, 14, 58, fill=w["dark"], adj=40)
        c.circle(x, y - 68, 7, fill=w["dark"])
    # the screaming figure
    cx = rng.uniform(560, 640)
    hy = rng.uniform(290, 310)
    c.path(_qpath([(cx - 30, hy + 50), (cx - 70, hy + 140), (cx - 40, 560), (cx + 75, 560), (cx + 50, hy + 150),
                   (cx + 24, hy + 50)], closed=True), fill=lin(0, w["body"][0], w["body"][1], w["body"][0]))
    c.path(_qpath([(cx - 10, hy + 70), (cx - 30, hy + 160), (cx + 5, 545)]), fill="none",
           stroke=A(w["body"][1], 90), sw=8)
    for k in (-1, 1):
        c.path(_qpath([(cx + k * 38, hy + 25), (cx + k * 46, hy + 75), (cx + k * 14, hy + 100)]), fill="none",
               stroke=w["body"][0], sw=16)
    c.ell(cx, hy, 34, 47, fill=lin(90, w["skin"][0], w["skin"][1]))
    for k in (-1, 1):
        c.ell(cx + k * 13, hy - 8, 7, 10, fill=w["dark"])
    c.ell(cx, hy + 27, 7, 13, fill=w["dark"])
    for k in (-1, 1):
        c.ell(cx + k * 37, hy + 5, 9, 31, fill=w["skin"][1], rot=-k * 10)
    base = rng.choice([
        "The Scream by Edvard Munch", "Munch's The Scream", "Edvard Munch's The Scream in PowerPoint shapes",
        "recreate the scream by munch", "The Scream (Munch, 1893), flat vector", "a homage to Munch's Scream",
        "Make Edvard Munch's The Scream", "the scream painting as shape art",
    ])
    if rng.random() < 0.45:
        base += rng.choice([
            " with a swirling orange sky, dark fjord, diagonal bridge and the screaming figure",
            ": a pale figure clutching its face on a bridge under a blood-red sky",
            ", wavy red and orange sky over a blue fjord",
        ] if way == "classic" else [
            " with a swirling banded sky, dark fjord, diagonal bridge and the screaming figure",
            ": a figure clutching its face on a bridge under a wavy sky",
        ])
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 4. Mondrian
MON_WAYS = {
    "classic": dict(bg="#f3f0e7", line="#111111", cols=["#d62a1e", "#1f4e9c", "#f3c614"], white="#f3f0e7",
                    grey="#d9d6cc", words=None),
    "pastel": dict(bg="#fbf7f0", line="#4a4a5a", cols=["#f4a7b9", "#a7c7e7", "#fde68a"], white="#fbf7f0",
                   grey="#e7e2f3", words="pastel colours"),
    "neon": dict(bg="#0b0b12", line="#0b0b12", cols=["#ff2a6d", "#05d9e8", "#f9f871"], white="#1d1d2b",
                 grey="#2b2b3d", words="neon on black"),
    "earth": dict(bg="#efe6d6", line="#2b2420", cols=["#b5482f", "#2f5d62", "#e0a526"], white="#efe6d6",
                  grey="#cdbfa8", words="muted earth tones"),
    "pinkteal": dict(bg="#fff6f8", line="#1d1d1b", cols=["#ff5d8f", "#00a6a6", "#ffd23f"], white="#fff6f8",
                     grey="#f0dfe6", words="pink, teal and yellow"),
}


def _msplit(rng, x, y, w, h, depth, out, minw=70, maxd=4):
    if depth > maxd or (w < minw * 2 and h < minw * 2) or (depth >= 2 and rng.random() < 0.28):
        out.append((x, y, w, h))
        return
    vert = (w > h * rng.uniform(0.7, 1.3)) if (w >= minw * 2 and h >= minw * 2) else w >= minw * 2
    t = rng.choice([0.22, 0.3, 0.38, 0.62, 0.7, 0.78])
    if vert:
        a = max(minw, min(w - minw, w * t))
        _msplit(rng, x, y, a, h, depth + 1, out, minw, maxd)
        _msplit(rng, x + a, y, w - a, h, depth + 1, out, minw, maxd)
    else:
        a = max(minw, min(h - minw, h * t))
        _msplit(rng, x, y, w, a, depth + 1, out, minw, maxd)
        _msplit(rng, x, y + a, w, h - a, depth + 1, out, minw, maxd)


def _mpaint(c, rng, w, X0, Y0, PW, PH, lw, minw=70, big_red=True, open_edges=True, maxd=4):
    cells = []
    _msplit(rng, X0, Y0, PW, PH, 0, cells, minw, maxd)
    cells.sort(key=lambda b: -b[2] * b[3])
    fills = [w["white"]] * len(cells)
    red, blue, yel = w["cols"]
    if big_red and rng.random() < 0.7:
        fills[0] = red
        rest = list(range(1, len(cells)))
    else:
        rest = list(range(len(cells)))
        fills[rng.choice(rest[:3])] = rng.choice([red, blue])
    rng.shuffle(rest)
    for col in [blue, yel] + rng.sample([red, blue, yel, w["line"], w["grey"]], rng.randint(0, 2)):
        for i in rest:
            if fills[i] == w["white"] and cells[i][2] * cells[i][3] < PW * PH * 0.2:
                fills[i] = col
                break
    c.rect(X0, Y0, PW, PH, fill=w["line"])
    e = lw / 2
    for (x, y, cw, ch), f in zip(cells, fills):
        x0 = x - 2 if (open_edges and x <= X0) else x + e
        y0 = y - 2 if (open_edges and y <= Y0) else y + e
        x1 = x + cw + 2 if (open_edges and x + cw >= X0 + PW - 0.5) else x + cw - e
        y1 = y + ch + 2 if (open_edges and y + ch >= Y0 + PH - 0.5) else y + ch - e
        c.rect(x0, y0, x1 - x0, y1 - y0, fill=f)


@register("famous_mondrian", weight=1.5)
def gen_mondrian(rng):
    way, w = _way(rng, MON_WAYS, 0.6)
    c = Canvas()
    mode = rng.choice(["full", "framed", "framed", "boogie", "city"])
    title = rng.choice(["Composition with Red, Blue and Yellow", "Composition II in Red, Blue and Yellow",
                        "Composition with Large Red Plane"])
    if mode in ("full", "framed"):
        lw = rng.choice([10, 12, 14, 16])
        if mode == "full":
            c.bg(w["line"])
            _mpaint(c, rng, w, 0, 0, 960, 540, lw, minw=90)
            what = "full-bleed grid of thick black lines and primary colour blocks"
        else:
            wall = rng.choice(["#e9e6df", "#d8d4cb", "#c9ced6", "#ece4d8", "#3a3d44"])
            c.bg(lin(90, lighten(wall, 0.15), wall))
            c.rect(-10, 470, 980, 80, fill=darken(wall, 0.12))
            S = rng.randint(400, 440)
            X0, Y0 = 480 - S / 2 + rng.randint(-60, 60), 250 - S / 2
            c.rect(X0, Y0, S, S, fill=w["white"], shadow=(18, 8, A("#000000", 35)))
            _mpaint(c, rng, w, X0, Y0, S, S, lw * 0.8, minw=60, open_edges=False)
            c.rect(X0, Y0, S, S, fill="none", stroke=w["line"], sw=4)
            what = "square canvas hanging on a gallery wall"
        base = rng.choice([
            f"Mondrian's {title}", f"a Piet Mondrian {title}", "Make a Mondrian-style composition",
            "Piet Mondrian composition with red, blue and yellow", "a Mondrian painting in PowerPoint shapes",
            "mondrian style grid art", "De Stijl composition after Mondrian", f"{title} by Piet Mondrian",
        ])
        if rng.random() < 0.4:
            base += ", " + what
    elif mode == "boogie":
        bgc = w["white"] if way != "neon" else "#111118"
        c.bg(bgc)
        yl = w["cols"][2]
        def spaced(lo, hi, n, gap):
            out = []
            for _ in range(200):
                if len(out) >= n:
                    break
                v = rng.randrange(lo, hi, 20)
                if all(abs(v - o) >= gap for o in out):
                    out.append(v)
            return sorted(out)
        xs = spaced(40, 920, rng.randint(5, 6), 90)
        ys = spaced(30, 510, rng.randint(4, 5), 70)
        lw = 13
        for y in ys:
            c.rect(-10, y, 980, lw, fill=yl)
        for x in xs:
            c.rect(x, -10, lw, 560, fill=yl)
        # a few larger blocks between lines
        for _ in range(rng.randint(2, 3)):
            bx, by = rng.choice(xs[:-1]), rng.choice(ys[:-1])
            bw, bh = rng.randint(50, 90), rng.randint(40, 70)
            col = rng.choice(w["cols"][:2])
            c.rect(bx + 30, by + 30, bw, bh, fill=col)
            c.rect(bx + 30 + bw * 0.3, by + 30 + bh * 0.3, bw * 0.4, bh * 0.4, fill=rng.choice([yl, w["grey"]]))
        # little squares studding the yellow lines
        for _ in range(rng.randint(28, 34)):
            if rng.random() < 0.5:
                y, x = rng.choice(ys), rng.randint(0, 46) * 20
            else:
                x, y = rng.choice(xs), rng.randint(0, 26) * 20
            c.rect(x, y, lw, lw, fill=rng.choice([w["cols"][0], w["cols"][1], w["grey"], w["cols"][0]]))
        base = rng.choice([
            "Mondrian's Broadway Boogie Woogie", "Broadway Boogie Woogie by Piet Mondrian",
            "a Broadway Boogie Woogie homage", "mondrian boogie woogie city grid",
            "Make Piet Mondrian's Broadway Boogie Woogie",
        ])
        if rng.random() < 0.4:
            base += ": yellow street grid dotted with little red, blue and grey squares"
    else:
        c.bg(lin(90, w["white"], lighten(w["white"], 0.3) if way != "neon" else "#24243a"))
        c.rect(rng.randint(60, 820), rng.randint(40, 90), 70, 70, fill=w["cols"][2])
        x = rng.randint(-30, 10)
        while x < 960:
            bw = rng.randint(120, 190)
            bh = rng.randint(170, 400)
            _mpaint(c, rng, w, x, 520 - bh, bw, bh, 8, minw=50, big_red=False, open_edges=False, maxd=2)
            c.rect(x, 520 - bh, bw, bh, fill="none", stroke=w["line"], sw=8)
            x += bw + rng.randint(-4, 24)
        c.rect(-10, 516, 980, 30, fill=w["line"])
        base = rng.choice([
            "a city skyline in Mondrian style", "a Mondrian-inspired city", "skyscrapers made of Mondrian grids",
            "a city in the style of Piet Mondrian", "mondrian style city buildings",
            "De Stijl skyline of primary-colour blocks after Mondrian",
        ])
        if rng.random() < 0.4:
            base += ", with a square yellow sun"
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 5. Red Fuji
RF_WAYS = {
    "classic": dict(sky=["#163f80", "#3f78b8", "#9cc6e2"], cloud="#ffffff", mtn=["#5c2018", "#b23a26", "#d9643c"],
                    top="#3b2a2a", snow="#ffffff", forest=["#1f4a32", "#3d7a4a"], words=None,
                    title="Red Fuji"),
    "dawn": dict(sky=["#f2a3b5", "#f8c9b0", "#fde9c6"], cloud="#fff8f0", mtn=["#7a3f6a", "#c45c7a", "#e98b8b"],
                 top="#4a2a4a", snow="#ffffff", forest=["#3d4a6a", "#5a6f8f"], words="pink dawn colours",
                 title="Red Fuji"),
    "night": dict(sky=["#050b24", "#14285a", "#2f4f8a"], cloud="#c9d6f2", mtn=["#0f1a3a", "#24386b", "#3b5694"],
                  top="#0a1128", snow="#e8f0ff", forest=["#061226", "#10244a"], words="a moonlit night palette",
                  title="Fuji"),
    "autumn": dict(sky=["#1d5f6e", "#5aa0a0", "#d9e6c8"], cloud="#fffbea", mtn=["#6e2a0c", "#c6561c", "#f09a3a"],
                   top="#3a1d0e", snow="#fff6e0", forest=["#5a3a12", "#a8641c"], words="autumn oranges and teal",
                   title="Red Fuji"),
    "mono": dict(sky=["#2a2a2a", "#6a6a6a", "#c8c8c8"], cloud="#ffffff", mtn=["#1a1a1a", "#4a4a4a", "#7a7a7a"],
                 top="#0d0d0d", snow="#ffffff", forest=["#111111", "#2c2c2c"], words="black and white ink",
                 title="Red Fuji"),
}


@register("famous_red_fuji", weight=1.0)
def gen_red_fuji(rng):
    way, w = _way(rng, RF_WAYS)
    c = Canvas()
    c.bg(lin(90, *w["sky"]))
    # rows of small mackerel clouds
    rows = rng.randint(2, 3)
    for r in range(rows):
        y0 = rng.uniform(40, 70) + r * rng.uniform(45, 60)
        x = rng.uniform(-20, 40)
        while x < 980:
            if not (430 < x < 680 and y0 > 95):
                cw = rng.uniform(26, 44)
                c.ell(x, y0 + 14 * math.sin(x / 140 + r), cw, cw * 0.2, fill=A(w["cloud"], rng.randint(75, 95)))
            x += rng.uniform(85, 130)
    if way == "night":
        c.circle(rng.uniform(760, 880), 80, 26, fill="#f6f1d0", glow=(18, A("#f6f1d0", 45)))
    px = rng.uniform(520, 600)
    py = rng.uniform(105, 130)
    pw = rng.uniform(26, 40)
    m = w["mtn"]
    c.path(f"M-10 545 L-10 {round(rng.uniform(470, 520))} Q{P(px - 260, 430)} {P(px - 110, 240)} "
           f"Q{P(px - 50, py + 10)} {P(px - pw, py)} L{P(px + pw, py)} Q{P(px + 70, py + 25)} {P(px + 160, 280)} "
           f"Q{P(px + 260, 420)} 980 470 L980 545 Z",
           fill=lin(90, (m[0], 8), (m[1], 40), (m[2], 100)))
    # dark summit with snow gullies
    c.path(f"M{P(px - pw - 2, py)} L{P(px + pw + 2, py)} Q{P(px + 60, py + 25)} {P(px + 95, py + 80)} "
           f"Q{P(px, py + 60)} {P(px - 130, py + 95)} Q{P(px - 70, py + 30)} {P(px - pw - 2, py)} Z", fill=w["top"])
    for k in range(rng.randint(5, 7)):
        t = k / 6
        x0 = px - pw * 1.3 + 2.6 * pw * t
        ln = rng.uniform(25, 70)
        x1 = x0 + (t - 0.5) * 70
        y0 = py + 3 + abs(t - 0.5) * 20
        c.line(x0, y0, x1, y0 + ln, color=w["snow"], width=rng.choice([3, 4, 6]))
    # forest at the foot
    c.path(_qpath([(-20, 470), (120, 448), (260, 480), (380, 500), (520, 545)]) + " L-20 545 Z",
           fill=lin(90, w["forest"][1], w["forest"][0]))
    for k in range(rng.randint(6, 9)):
        x = rng.uniform(0, 380)
        y = 470 + x * 0.06 + rng.uniform(5, 50)
        c.ell(x, y, rng.uniform(10, 18), rng.uniform(5, 8), fill=A(darken(w["forest"][0], 0.3), 80))
    base = rng.choice([
        "Hokusai's Red Fuji (Fine Wind, Clear Morning)", "Fine Wind, Clear Morning by Hokusai",
        "Red Fuji by Katsushika Hokusai", "recreate hokusai's red fuji", "Hokusai's Red Fuji in PowerPoint shapes",
        "Thirty-six Views of Mount Fuji: Red Fuji",
    ] + (["a red Mount Fuji under mackerel clouds, after Hokusai"] if way == "classic" else []))
    if rng.random() < 0.4:
        base += rng.choice([": a towering Mount Fuji with snow streaks under rows of small white clouds",
                            " with mackerel clouds and a green forest at its foot"])
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 6. Kandinsky
@register("famous_kandinsky", weight=1.0)
def gen_kandinsky(rng):
    c = Canvas()
    mode = rng.choice(["circles", "circles", "comp8"])
    if mode == "circles":
        dark = rng.choice(["#0b0b10", "#101418", "#14101c"])
        c.bg(rad(("#2a2a35", 0), (dark, 100)))
        bx, by, br = rng.uniform(380, 520), rng.uniform(220, 300), rng.uniform(140, 175)
        c.circle(bx, by, br, fill=A("#8a7fd0", 22), soft=br * 0.3)
        c.circle(bx, by, br * 0.72, fill="#141c3a", glow=(30, A("#6a5acd", 55)))
        c.circle(bx - 12, by - 10, br * 0.45, fill="#0a0d1c")
        c.circle(bx + br * 0.32, by - br * 0.3, br * 0.16, fill=A("#3a4fbf", 90))
        palette = ["#e8b84a", "#c8323c", "#2aa6a0", "#e07a7a", "#3f6fd1", "#e88a2c", "#7d4fb5", "#7cc47f",
                   "#c94f9a", "#f0d65a", "#3aa0d8", "#f2efe6", "#1d1d2b"]
        n = rng.randint(14, 19)
        for k in range(n):
            ang = rng.uniform(0, 2 * math.pi)
            dist = rng.uniform(0.2, 1.3) * br * (1.7 if k % 3 == 0 else 1)
            x, y = bx + math.cos(ang) * dist * 1.8, by + math.sin(ang) * dist * 1.2
            x, y = max(30, min(930, x)), max(30, min(510, y))
            r = rng.choice([8, 10, 14, 18, 24, 30, 40, 55]) * rng.uniform(0.8, 1.2)
            col = rng.choice(palette)
            kw = {"glow": (r * 0.35, A(col, 45))} if rng.random() < 0.5 else {}
            c.circle(x, y, r, fill=A(col, rng.randint(60, 90)), **kw)
            if r > 20 and rng.random() < 0.4:
                c.circle(x + r * 0.2, y - r * 0.15, r * 0.45, fill=A(rng.choice(palette), 85))
        base = rng.choice([
            "Kandinsky's Several Circles", "Several Circles by Wassily Kandinsky", "a Kandinsky Several Circles homage",
            "glowing overlapping circles on black, after Kandinsky's Several Circles",
            "recreate kandinsky several circles", "Wassily Kandinsky circles painting in PowerPoint shapes",
        ])
        if rng.random() < 0.35:
            base += ", translucent coloured circles glowing on a dark ground"
    else:
        c.bg(lin(90, "#efe6cf", "#e6d9b8"))
        # large circle top-left
        cx, cy, r = rng.uniform(150, 240), rng.uniform(120, 170), rng.uniform(80, 100)
        c.circle(cx, cy, r * 1.3, fill=A("#e8a0b4", 70), soft=r * 0.2)
        c.circle(cx, cy, r, fill="#4b2f6b", stroke="#111111", sw=8)
        c.circle(cx + 5, cy - 3, r * 0.55, fill="#d64f6a")
        # fans of crossing straight lines
        for _ in range(rng.randint(2, 3)):
            ax, ay = rng.uniform(300, 880), rng.uniform(60, 480)
            a0 = rng.uniform(0, 360)
            for k in range(rng.randint(2, 4)):
                a = math.radians(a0 + k * rng.uniform(8, 25))
                L = rng.uniform(140, 330)
                c.line(ax, ay, ax + math.cos(a) * L, ay + math.sin(a) * L, color="#111111", width=rng.choice([2, 3, 4]))
        # target circles
        for _ in range(rng.randint(1, 2)):
            tr = rng.uniform(25, 45)
            tx, ty = rng.uniform(330, 880), rng.uniform(70, 470)
            c.circle(tx, ty, tr, fill=rng.choice(["#3a6ea5", "#f2c14e", "#2a9d8f"]), stroke="#111111", sw=3)
            c.circle(tx, ty, tr * 0.45, fill=rng.choice(["#e63946", "#111111", "#7b2cbf"]))
        # triangles, semicircles, arcs
        for _ in range(rng.randint(2, 3)):
            s = rng.uniform(60, 130)
            c.shape("tri", rng.uniform(300, 820), rng.uniform(150, 420), s, s * rng.uniform(0.8, 1.3),
                    fill=A(rng.choice(["#f2c14e", "#3a6ea5", "#e63946", "#2a9d8f"]), 85), rot=rng.uniform(-40, 40),
                    stroke="#111111", sw=2)
        for _ in range(rng.randint(2, 3)):
            s = rng.uniform(50, 110)
            a0 = rng.choice([0, 90, 180, 270])
            c.shape("pie", rng.uniform(300, 860), rng.uniform(60, 440), s, s, adj=[a0, a0 + 180],
                    fill=rng.choice(["#111111", "#e63946", "#3a6ea5", "#f2c14e"]))
        for _ in range(2):
            r2 = rng.uniform(40, 80)
            _arc(c, rng.uniform(350, 850), rng.uniform(100, 450), r2, rng.choice([180, 200, 300]),
                 rng.choice([0, 20, 90]), 4, "#111111")
        # small checker grid
        gx, gy, cs = rng.uniform(620, 820), rng.uniform(320, 440), 16
        for i in range(3):
            for j in range(3):
                if (i + j) % 2 == 0:
                    c.rect(gx + i * cs, gy + j * cs, cs, cs, fill=rng.choice(["#111111", "#e63946", "#3a6ea5"]))
        for _ in range(rng.randint(5, 8)):
            r3 = rng.uniform(6, 22)
            c.circle(rng.uniform(280, 920), rng.uniform(40, 500), r3,
                     fill=rng.choice(["#111111", "#e63946", "#f2c14e", "#3a6ea5", "#7b2cbf"]))
        base = rng.choice([
            "Kandinsky's Composition VIII", "Composition VIII by Wassily Kandinsky",
            "a Kandinsky-style geometric abstraction", "recreate kandinsky composition 8",
            "Wassily Kandinsky Composition VIII in PowerPoint shapes",
        ])
        if rng.random() < 0.4:
            base += ": circles, triangles, semicircles, crossing lines and a little checkerboard on cream"
    return _cap(rng, base), c.dsl()


# ====================================================================== 7. Malevich / Suprematism
@register("famous_suprematism", weight=1.0)
def gen_suprematism(rng):
    c = Canvas()
    paper = rng.choice(["#f2eee3", "#efe9dc", "#f5f1e8"])
    c.bg(paper)
    mode = rng.choice(["comp"] * 9 + ["black_square", "black_square", "red_square", "black_circle", "black_cross",
                                     "eight_red", "eight_red"])
    if mode == "comp":
        ang = rng.uniform(-40, -15)
        cols = ["#111111", "#c8281e", "#e9b824", "#1f4e9c", "#2e7d4f", "#111111", "#c8281e"]
        big = rng.choice(["#111111", "#c8281e", "#1f4e9c"])
        cx, cy = rng.uniform(360, 600), rng.uniform(220, 320)
        c.rect(cx - 140, cy - 70, 280, 140, fill=big, rot=ang)
        if rng.random() < 0.6:
            c.circle(rng.uniform(150, 800), rng.uniform(100, 440), rng.uniform(30, 60),
                     fill=rng.choice(["#111111", "#c8281e"]))
        n = rng.randint(8, 12)
        for k in range(n):
            L = rng.choice([40, 70, 110, 160, 220])
            T = rng.choice([8, 12, 18, 26, 40]) if L > 60 else rng.choice([20, 30, 40])
            x = cx + rng.uniform(-330, 330)
            y = cy + rng.uniform(-200, 200)
            a = ang + rng.choice([0, 0, 0, 90, 8, -8])
            c.rect(x - L / 2, y - T / 2, L, T, fill=rng.choice(cols), rot=a)
        for _ in range(rng.randint(1, 3)):
            x = cx + rng.uniform(-300, 300)
            y = cy + rng.uniform(-200, 200)
            a = math.radians(ang + rng.choice([0, 90]))
            L = rng.uniform(150, 320)
            c.line(x, y, x + math.cos(a) * L, y + math.sin(a) * L, color="#111111", width=2)
        base = rng.choice([
            "a Suprematist Composition by Malevich", "Kazimir Malevich suprematism", "Make a suprematist composition",
            "suprematist composition with tilted bars and a circle", "Malevich-style suprematist painting",
            "recreate malevich's suprematist composition",
        ])
        if rng.random() < 0.4:
            base += ": tilted black, red, yellow and blue rectangles floating on white"
    elif mode == "black_square":
        s = rng.randint(300, 340)
        x, y = 480 - s / 2 + rng.randint(-8, 8), 270 - s / 2 + rng.randint(-6, 6)
        c.rect(x, y, s, s, fill=lin(90, "#1a1a1a", "#0d0d0d"))
        for _ in range(rng.randint(3, 5)):
            px, py = x + rng.uniform(20, s - 60), y + rng.uniform(20, s - 40)
            c.path(_qpath([(px, py), (px + rng.uniform(15, 40), py + rng.uniform(-10, 10)),
                           (px + rng.uniform(40, 70), py + rng.uniform(-15, 15))]), fill="none",
                   stroke=A("#6a6458", 55), sw=1)
        base = rng.choice(["Malevich's Black Square", "Black Square by Kazimir Malevich",
                           "the black square painting by malevich", "Kazimir Malevich's Black Square, with fine craquelure"])
    elif mode == "red_square":
        x, y, s = rng.uniform(320, 360), rng.uniform(110, 130), rng.uniform(280, 300)
        c.poly([(x, y + 8), (x + s, y), (x + s + 12, y + s), (x - 6, y + s - 10)], fill="#c8281e")
        base = rng.choice(["Malevich's Red Square", "Red Square (Painterly Realism of a Peasant Woman) by Malevich",
                           "a slightly skewed red square on white, after Malevich"])
    elif mode == "black_circle":
        c.circle(rng.uniform(420, 540), rng.uniform(240, 300), rng.uniform(150, 180), fill="#111111")
        base = rng.choice(["Malevich's Black Circle", "Black Circle by Kazimir Malevich",
                           "a suprematist black circle on white"])
    elif mode == "black_cross":
        cx, cy, L, T = 480, 270, rng.uniform(300, 340), rng.uniform(95, 110)
        c.rect(cx - L / 2, cy - T / 2, L, T, fill="#111111")
        c.rect(cx - T / 2, cy - L / 2, T, L, fill="#111111")
        base = rng.choice(["Malevich's Black Cross", "Black Cross by Kazimir Malevich", "a suprematist black cross"])
    else:
        ang = rng.uniform(-30, -18)
        for k in range(8):
            L = rng.uniform(40, 110)
            T = rng.uniform(14, 30)
            c.rect(rng.uniform(200, 720), rng.uniform(80, 440), L, T, fill="#c8281e", rot=ang + rng.uniform(-4, 4))
        base = rng.choice(["Malevich's Eight Red Rectangles", "Eight Red Rectangles by Malevich",
                           "eight tilted red rectangles on white, suprematism"])
    return _cap(rng, base), c.dsl()


# ====================================================================== 8. Klimt
def _spiral_pts(cx, cy, r, a0, turns, sign, n_per=4):
    """Points of an inward spiral around (cx, cy), starting at angle a0 (deg)."""
    pts = []
    steps = int(turns * n_per)
    for i in range(steps + 1):
        t = i / max(1, steps)
        a = math.radians(a0 + sign * 360 * turns * t)
        rr = r * (1 - 0.8 * t)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


KL_WAYS = {
    "classic": dict(bg=["#b8902c", "#e6c86e", "#c49a34"], trunk="#5a3a14", branch="#6b4a1c", accent="#2b1a08",
                    eye=["#f4e2a0", "#1f2a5a"], flowers=["#c8323c", "#2a6fbf", "#f2efe6", "#e88a2c"], words=None),
    "silver": dict(bg=["#8e9aa6", "#d8dee4", "#9aa5b1"], trunk="#2b3440", branch="#3b4654", accent="#111820",
                   eye=["#ffffff", "#6a3fa0"], flowers=["#6a3fa0", "#2aa6a0", "#ffffff", "#e07a9a"],
                   words="silver and violet"),
    "rose": dict(bg=["#d98ba0", "#f6d0d8", "#e2a0b2"], trunk="#6b2a44", branch="#7d3352", accent="#3a1024",
                 eye=["#fff4e0", "#d4a030"], flowers=["#d4a030", "#ffffff", "#7d3352", "#2a9d8f"],
                 words="rose gold"),
    "emerald": dict(bg=["#0f3d33", "#1f6b57", "#0d332b"], trunk="#d4af37", branch="#e6c86e", accent="#f3e2a0",
                    eye=["#0f3d33", "#f3e2a0"], flowers=["#d4af37", "#e85d75", "#ffffff", "#6ec6ff"],
                    words="emerald green and gold"),
}


def _kl_spiral(c, ex, ey, r, side, th, col):
    """Two-arc spiral entered at its top point (ex, ey - r), curling outward to `side`."""
    if side > 0:
        _arc(c, ex, ey, r, 270, 180, th, col)
        _arc(c, ex - 0.4 * r, ey, 0.6 * r, 180, 90, th * 0.85, col)
    else:
        _arc(c, ex, ey, r, 0, 270, th, col)
        _arc(c, ex + 0.4 * r, ey, 0.6 * r, 90, 0, th * 0.85, col)


@register("famous_klimt", weight=1.0)
def gen_klimt(rng):
    way, w = _way(rng, KL_WAYS, 0.6)
    c = Canvas()
    c.bg(lin(rng.choice([60, 90, 120]), *w["bg"]))
    mode = rng.choice(["tree", "tree", "tree", "kiss"])
    if mode == "tree":
        tx = rng.uniform(450, 510)
        # scattered gold flecks
        for _ in range(rng.randint(3, 5)):
            x, y = rng.uniform(30, 930), rng.uniform(30, 420)
            c.shape_c("tri", x, y, 12, 12, fill=A(w["accent"], 35), rot=rng.choice([0, 180]))
        # flowered ground
        c.rect(-10, 480, 980, 70, fill=lin(90, darken(w["bg"][0], 0.15), darken(w["bg"][0], 0.35)))
        # symmetrical spiral branches
        levels = sorted(rng.sample([170, 240, 310], 2))
        for side in (-1, 1):
            for k, ly in enumerate(levels):
                reach = rng.uniform(240, 330) * (1 - k * 0.15)
                r = rng.uniform(30, 42)
                ex, ey = tx + side * reach, ly + rng.uniform(-20, 50) + r
                th = rng.randint(8, 11)
                c.path(_qpath([(tx, ly + 40), (tx + side * reach * 0.3, ly - rng.uniform(50, 90)),
                               (ex - side * r * 1.3, ey - r), (ex, ey - r)]), fill="none", stroke=w["branch"], sw=th)
                _kl_spiral(c, ex, ey, r, side, th, w["branch"])
                if k == 0:
                    _kl_spiral(c, tx + side * reach * 0.45, ly - 20, r * 0.5, -side, th * 0.7, w["branch"])
            _kl_spiral(c, tx + side * 32, 100, 24, side, 7, w["branch"])
        # trunk with eye ornaments
        c.poly([(tx - 26, 545), (tx - 10, 120), (tx + 10, 120), (tx + 26, 545)], fill=w["trunk"])
        for k in range(3):
            y = 220 + k * 95
            c.ell(tx, y, 11, 16, fill=w["eye"][0], stroke=w["accent"], sw=2)
            c.circle(tx, y, 5, fill=w["eye"][1])
        # black bird perched
        bx, by = tx + rng.choice([-1, 1]) * rng.uniform(150, 210), levels[0] - 45
        c.ell(bx, by, 22, 13, fill="#111111")
        c.circle(bx + 16, by - 12, 8, fill="#111111")
        c.poly([(bx - 18, by), (bx - 48, by + 22), (bx - 14, by + 8)], fill="#111111")
        # meadow flowers
        for _ in range(rng.randint(5, 7)):
            x = rng.uniform(20, 940)
            r = rng.uniform(6, 12)
            c.circle(x, rng.uniform(495, 530), r, fill=rng.choice(w["flowers"]), stroke=w["accent"], sw=1.5)
        base = rng.choice([
            "Klimt's The Tree of Life", "The Tree of Life by Gustav Klimt", "recreate klimt's tree of life",
            "Klimt Stoclet Frieze tree of life in PowerPoint shapes", "Gustav Klimt's Tree of Life, flat vector",
        ] + (["Gustav Klimt Tree of Life in gold", "a Tree of Life homage after Klimt, gold leaf style"]
             if way == "classic" else []))
        if rng.random() < 0.4:
            base += rng.choice([" with spiralling branches, eye motifs and a black bird",
                                ": golden swirling branches curling into spirals"])
    else:
        # The Kiss-style gold mosaic: cloak of rectangles and circles on a flower meadow
        for _ in range(rng.randint(5, 7)):
            x, y = rng.uniform(20, 940), rng.uniform(20, 380)
            s = rng.uniform(5, 10)
            c.rect(x, y, s, s, fill=A(w["accent"], 30))
        c.path(_qpath([(-20, 430), (300, 400), (650, 440), (980, 410)]) + " L980 545 L-20 545 Z",
               fill=lin(90, "#4f7a3a", "#2f5a2a"))
        cx = rng.uniform(440, 520)
        cloak = [(cx - 150, 520), (cx - 165, 330), (cx - 110, 150), (cx - 20, 70), (cx + 70, 110), (cx + 140, 260),
                 (cx + 120, 400), (cx + 150, 520)]
        c.path(_qpath(cloak, closed=True), fill=lin(90, "#e6c86e", "#c49a34"), stroke="#8a6a1c", sw=3)
        for _ in range(rng.randint(6, 7)):
            x, y = cx - rng.uniform(20, 120), rng.uniform(160, 470)
            c.rect(x - 9, y - 18, 18, 36, fill=rng.choice(["#111111", "#f2efe6", "#111111"]), stroke="#f2efe6", sw=1)
        for _ in range(rng.randint(6, 7)):
            x, y = cx + rng.uniform(5, 110), rng.uniform(170, 480)
            r = rng.uniform(8, 16)
            c.circle(x, y, r, fill=rng.choice(w["flowers"]), stroke="#8a6a1c", sw=2)
        # heads: his dark curls bending over her pale tilted face
        c.ell(cx - 10, 105, 42, 50, fill="#1d1a14", rot=-25)
        c.ell(cx + 52, 150, 26, 36, fill="#f0d6b8", rot=-70)
        c.path(_qpath([(cx + 38, 140), (cx + 52, 146), (cx + 66, 141)]), fill="none", stroke="#5a3a24", sw=2)
        for k in range(5):
            c.circle(cx + 70 + k * 6, 120 + k * 12, 5, fill=rng.choice(w["flowers"]))
        for _ in range(rng.randint(5, 7)):
            c.circle(rng.uniform(20, 940), rng.uniform(450, 530), rng.uniform(6, 11), fill=rng.choice(w["flowers"]))
        base = rng.choice([
            "The Kiss by Gustav Klimt, simplified in shapes", "gustav klimt the kiss, flat vector mosaic",
            "Klimt's The Kiss as a decorative mosaic",
        ] + (["Klimt's The Kiss as a gold mosaic", "a gold-leaf homage to Klimt's The Kiss"] if way == "classic" else []))
        if rng.random() < 0.5:
            base += ": a golden cloak patterned with black-and-white rectangles and colourful circles above a flower meadow"
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()


# ====================================================================== 9. Monet
@register("famous_monet", weight=1.0)
def gen_monet(rng):
    c = Canvas()
    mode = rng.choice(["sunrise", "sunrise", "lilies", "lilies", "bridge"])
    if mode == "sunrise":
        pal = rng.choice([
            dict(sky=["#6f8796", "#9aa6a3", "#c9a98a"], sun="#f0682a", water=["#7f97a3", "#4f6f83", "#3d5a70"],
                 dab=["#a9bcc4", "#5f8094", "#c98a6a"], boat="#24323f", far="#7c8d98", words=None),
            dict(sky=["#3d4f7a", "#7a6f9a", "#d98a7a"], sun="#ff5a36", water=["#6a6f9a", "#454f80", "#2f3a66"],
                 dab=["#9a9ac8", "#4f5a8f", "#e08a7a"], boat="#1a1f3a", far="#5f6690", words="dusky violet"),
            dict(sky=["#a7c4c9", "#d6d9c9", "#f2cfa8"], sun="#ff7f3a", water=["#b5cccf", "#88aab3", "#6f949e"],
                 dab=["#dbe7e6", "#7fa1ab", "#f2a77a"], boat="#3f5560", far="#a2b6ba", words="soft pastel"),
        ])
        c.bg(lin(90, *pal["sky"]))
        hz = rng.uniform(250, 280)
        # misty harbour: cranes, masts and chimneys
        for _ in range(rng.randint(4, 6)):
            x = rng.uniform(40, 900)
            h = rng.uniform(70, 170)
            c.line(x, hz, x + rng.uniform(-6, 6), hz - h, color=A(pal["far"], 70), width=rng.choice([2, 3]))
        c.rect(-10, hz - 22, 980, 30, fill=A(pal["far"], 50), soft=10)
        sx, sy = rng.uniform(420, 600), rng.uniform(150, 200)
        c.ell(sx, sy, 150, 90, fill=A(pal["sun"], 30), soft=45)
        c.rect(-10, hz, 980, 560 - hz, fill=lin(90, *pal["water"]))
        # broken brush dabs on the water
        for _ in range(rng.randint(10, 13)):
            x, y = rng.uniform(-20, 900), rng.uniform(hz + 15, 520)
            L = rng.uniform(40, 110)
            c.line(x, y, x + L, y + rng.uniform(-3, 3), color=A(rng.choice(pal["dab"]), rng.randint(45, 75)),
                   width=rng.randint(4, 8))
        # the orange sun and its rippling reflection
        c.circle(sx, sy, 17, fill=pal["sun"], glow=(10, A(pal["sun"], 50)))
        for k in range(rng.randint(5, 6)):
            y = hz + 25 + k * rng.uniform(32, 45)
            L = rng.uniform(28, 50)
            x = sx + rng.uniform(-18, 18) - L / 2
            c.line(x, y, x + L, y + rng.uniform(-2, 2), color=pal["sun"], width=rng.randint(5, 8))
        # rowing boats in silhouette
        for k in range(rng.randint(2, 3)):
            bx = rng.uniform(150, 800) if k else rng.uniform(250, 520)
            by = hz + (rng.uniform(150, 210) if k == 0 else rng.uniform(40, 100))
            s = 1.0 if k == 0 else rng.uniform(0.45, 0.65)
            c.path(f"M{P(bx - 55 * s, by)} Q{P(bx, by + 16 * s)} {P(bx + 55 * s, by - 4 * s)} Z",
                   fill=A(pal["boat"], 92 if k == 0 else 65))
            c.line(bx + 10 * s, by - 2, bx + 6 * s, by - 34 * s, color=A(pal["boat"], 92 if k == 0 else 65),
                   width=max(3, 7 * s))
        base = rng.choice([
            "Monet's Impression, Sunrise", "Impression, Sunrise by Claude Monet", "recreate monet impression sunrise",
            "Claude Monet's Impression Sunrise in PowerPoint shapes", "an Impression, Sunrise homage after Monet",
            "monet impression soleil levant, flat vector",
        ])
        if rng.random() < 0.45:
            base += rng.choice([": an orange sun over a misty blue harbour with rowing boats",
                                " with a small orange sun, broken reflections and dark boats in the haze"])
        base = _with_way(rng, base, pal["words"] and pal["words"] + " tones")
    else:
        pal = rng.choice([
            dict(water=["#2f4d6e", "#4c7895", "#6f9aa6"], refl=["#5d8a6a", "#8a7fb5", "#a9c6d6"],
                 pad=["#3f7a4a", "#6aa35a", "#8fbf6a"], flower=["#f2a7c3", "#ffffff", "#f6d6e6"], words=None),
            dict(water=["#3a2f5e", "#5f4f8f", "#8a7ab8"], refl=["#c98bb0", "#6a5aa0", "#e0b8d8"],
                 pad=["#2f6a5a", "#4f9a7a", "#7fc4a0"], flower=["#ffd166", "#ffffff", "#ff9fb2"],
                 words="violet dusk"),
            dict(water=["#1d4f4f", "#3f8080", "#7fb5a8"], refl=["#d9a441", "#e8c46a", "#5f9a7a"],
                 pad=["#2f5f2a", "#5a8a3a", "#a5c45a"], flower=["#e85d75", "#ffffff", "#ffb3c1"],
                 words="golden afternoon"),
        ])
        c.bg(lin(90, *pal["water"]))
        # vertical reflections of willows and sky
        for _ in range(rng.randint(5, 7)):
            x = rng.uniform(0, 960)
            c.line(x, -10, x + rng.uniform(-30, 30), rng.uniform(250, 480), color=A(rng.choice(pal["refl"]), 40),
                   width=rng.randint(18, 40), soft=10)
        for _ in range(3):
            c.ell(rng.uniform(100, 860), rng.uniform(80, 460), rng.uniform(120, 200), rng.uniform(50, 90),
                  fill=A(rng.choice(pal["refl"]), 30), soft=40)
        # horizontal shimmer
        for _ in range(rng.randint(3, 5)):
            x, y = rng.uniform(-20, 880), rng.uniform(20, 520)
            c.line(x, y, x + rng.uniform(60, 140), y, color=A("#ffffff", 30), width=4)
        if mode == "bridge":
            c.path(_qpath([(-20, 185), (480, 60), (980, 185)]), fill="none", stroke="#3f6b3a", sw=18)
            c.path(_qpath([(-20, 145), (480, 30), (980, 145)]), fill="none", stroke="#4f8a45", sw=8)
            for k in range(9):
                x = 40 + k * 110
                yb = 185 - 125 * (1 - ((x - 480) / 500) ** 2) * 0.97
                c.line(x, yb + 6, x, yb - 38, color="#4f8a45", width=6)
            for _ in range(2):
                x = rng.choice([rng.uniform(0, 150), rng.uniform(810, 960)])
                c.circle(x, rng.uniform(0, 80), rng.uniform(80, 120), fill=A("#3f6a3a", 75), soft=30)
        # clusters of lily pads, larger toward the viewer, flowers on some
        ymin = 230 if mode == "bridge" else 90
        for k in range(rng.randint(5, 6)):
            cy = ymin + (520 - ymin) * (k + rng.uniform(0.1, 0.9)) / 6
            cx = rng.uniform(60, 900)
            s = 0.45 + 0.9 * (cy - ymin) / (540 - ymin)
            for j in range(rng.randint(2, 3)):
                x, y = cx + rng.uniform(-90, 90) * s, cy + rng.uniform(-14, 14) * s
                rx = rng.uniform(40, 58) * s
                a = rng.randint(0, 50)
                c.shape_c("pie", x, y, rx * 2, rx * 0.72, adj=[a, a + 325], fill=rng.choice(pal["pad"]))
                if j == 0 and rng.random() < 0.7:
                    fs = 34 * s
                    c.shape_c("star8", x + rx * 0.25, y - 7 * s, fs * 1.3, fs * 0.85, adj=26,
                              fill=rng.choice(pal["flower"]), glow=(6, A(pal["flower"][0], 55)))
        if mode == "bridge":
            base = rng.choice([
                "Monet's Water Lily Pond with the Japanese footbridge", "The Japanese Footbridge by Claude Monet",
                "monet's green japanese bridge over water lilies", "Bridge over a Pond of Water Lilies, after Monet",
            ])
        else:
            base = rng.choice([
                "Monet's Water Lilies", "Water Lilies by Claude Monet", "recreate monet's water lilies",
                "Claude Monet Nymphéas in PowerPoint shapes", "a Water Lilies homage after Monet",
                "impressionist water lilies like Monet",
            ])
        if rng.random() < 0.4:
            base += rng.choice([": lily pads and pink blossoms floating on a reflective pond",
                                " with soft willow reflections and floating lily pads"])
        base = _with_way(rng, base, pal["words"] and pal["words"] + " colours")
    return _cap(rng, base), c.dsl()


# ====================================================================== 10. Seurat / pointillism
def _dots(c, rng, regions, n, radii=(6, 7, 8, 9, 10)):
    """Scatter n pure-colour dots; regions = [(x0, y0, x1, y1, [colours], weight)]."""
    tot = sum(r[5] for r in regions)
    for _ in range(n):
        t = rng.uniform(0, tot)
        for x0, y0, x1, y1, cols, wt in regions:
            t -= wt
            if t <= 0:
                break
        c.circle(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.choice(radii), fill=rng.choice(cols))


def _lady(c, x, ground, s, col, parasol):
    """Profile of a lady with bustle dress and parasol (facing left)."""
    c.path(f"M{P(x - 8 * s, ground - 70 * s)} L{P(x + 6 * s, ground - 70 * s)} Q{P(x + 30 * s, ground - 50 * s)} "
           f"{P(x + 18 * s, ground - 38 * s)} Q{P(x + 28 * s, ground)} {P(x + 20 * s, ground)} L{P(x - 18 * s, ground)} "
           f"Q{P(x - 14 * s, ground - 40 * s)} {P(x - 8 * s, ground - 70 * s)} Z", fill=col)
    c.ell(x - 1 * s, ground - 82 * s, 6 * s, 9 * s, fill=col)
    c.ell(x + 1 * s, ground - 92 * s, 10 * s, 4 * s, fill=col)
    if parasol:
        c.shape("pie", x - 34 * s, ground - 128 * s, 56 * s, 56 * s, adj=[180, 0], fill=parasol)
        c.line(x - 6 * s, ground - 100 * s, x - 2 * s, ground - 72 * s, color=col, width=max(1.5, 2 * s))


def _gent(c, x, ground, s, col):
    c.rect(x - 9 * s, ground - 72 * s, 18 * s, 72 * s, fill=col)
    c.circle(x, ground - 80 * s, 7 * s, fill=col)
    c.rect(x - 6 * s, ground - 100 * s, 12 * s, 16 * s, fill=col)
    c.line(x - 14 * s, ground - 40 * s, x - 22 * s, ground, color=col, width=max(1.5, 2 * s))


@register("famous_pointillism", weight=0.6)
def gen_pointillism(rng):
    c = Canvas()
    mode = rng.choice(["jatte", "jatte", "harbour", "harbour", "field"])
    if mode == "jatte":
        c.bg(lin(90, "#b9d3e3", "#e6ead2"))
        river_y = rng.uniform(150, 190)
        c.path(f"M-10 {round(river_y - 30)} L560 {round(river_y - 5)} L-10 {round(river_y + 140)} Z",
               fill=lin(90, "#6fa3c8", "#3f7ab0"))
        c.path(_qpath([(-10, 150), (300, river_y - 10), (700, river_y + 10), (980, river_y - 5)]) + " L980 545 L-10 545 Z",
               fill=lin(90, "#8fc46a", "#5f9a3f"))
        c.path(f"M-10 {round(river_y + 150)} L-10 {round(river_y - 28)} L430 {round(river_y + 2)} L-10 {round(river_y + 140)} Z",
               fill=lin(90, "#6fa3c8", "#3f7ab0"))
        # long diagonal shadow across the lawn
        c.poly([(-10, 400), (980, 330), (980, 545), (-10, 545)], fill=A("#2f5f3a", 70))
        # trees: trunks with canopies dabbed in big dots
        trees = []
        for k in range(2):
            tx = rng.uniform(560, 680) if k else rng.uniform(150, 380)
            c.line(tx, 40, tx + rng.uniform(-8, 8), rng.uniform(300, 380), color="#4a3a2a", width=rng.randint(7, 11))
            trees.append((tx - 120, -20, tx + 120, 70, ["#2f5a2f", "#3f7a3a", "#1f4a3a", "#6a9a3a", "#2f4f6a"], 2.2))
        # promenading couple and distant strollers
        gx = rng.uniform(720, 820)
        _gent(c, gx + 40, 470, 1.4, "#1f2230")
        _lady(c, gx, 470, 1.5, "#26263a", rng.choice(["#3b3b6b", "#8a3a3a", "#2f2f45"]))
        for k in range(2):
            sx, sg = rng.uniform(250, 600), rng.uniform(290, 340)
            _lady(c, sx, sg, 0.55, rng.choice(["#3a3a5a", "#7a3a3a", "#f2efe6"]), rng.choice([None, "#d9534f", "#f2efe6"]))
        _dots(c, rng, trees, rng.randint(9, 11), radii=(16, 19, 22, 26))
        _dots(c, rng, [(0, 0, 960, 140, ["#ffffff", "#f6c6d0", "#9cc8ec", "#fff3b0"], 1),
                       (0, 360, 700, 540, ["#f2b84b", "#3f8fc4", "#7b4fa0", "#c6e07a"], 3),
                       (0, 200, 960, 330, ["#f6e27a", "#ffffff", "#e8894a", "#3f9a5a"], 2)],
              rng.randint(14, 17))
        base = rng.choice([
            "Seurat's A Sunday Afternoon on the Island of La Grande Jatte",
            "A Sunday on La Grande Jatte by Georges Seurat, pointillist", "a pointillist park scene after Seurat",
            "recreate seurat's la grande jatte in dots", "Georges Seurat Grande Jatte homage in PowerPoint shapes",
            "pointillism: Sunday in the park by the river, Seurat style",
        ])
        if rng.random() < 0.4:
            base += ": strollers with parasols on a sunny riverside lawn, painted in coloured dots"
    elif mode == "harbour":
        pal = rng.choice([(["#f6b26b", "#f9d9a0", "#bfe0e8"], "#f05a28", ["#4f86b0", "#2f5f8a"], "sunset"),
                          (["#9ad0ec", "#d6ecf2", "#f7eccf"], "#fff3b0", ["#5aa0c8", "#2f6f9a"], "sunny"),
                          (["#6a5a9a", "#d98aa0", "#f6c08a"], "#ffd166", ["#5a5a9a", "#2f3a6a"], "dusk")])
        c.bg(lin(90, *pal[0]))
        hz = rng.uniform(280, 320)
        sx = rng.uniform(300, 660)
        sy = hz - rng.uniform(60, 110)
        c.circle(sx, sy, 60, fill=A(pal[1], 35), soft=25)
        c.rect(-10, hz, 980, 560 - hz, fill=lin(90, *pal[2]))
        c.path(_qpath([(600, hz + 2), (780, hz - 50), (980, hz - 70)]) + f" L980 {round(hz + 2)} Z", fill="#7a6a5a")
        # the sun dabbed in dots, with a dotted reflection column
        c.circle(sx, sy, 42, fill=pal[1])
        for k in range(rng.randint(8, 10)):
            a, r = k * 0.7 + rng.uniform(0, 0.4), rng.uniform(24, 42)
            c.circle(sx + r * math.cos(a), sy + r * math.sin(a), rng.choice([10, 12, 14]),
                     fill=rng.choice([pal[1], "#ffffff", "#ffd27a", "#f08a3a"]))
        _dots(c, rng, [(sx - 50, hz + 8, sx + 50, 540, ["#ffd27a", "#f08a3a", "#ffffff", pal[1]], 1)],
              rng.randint(12, 14), radii=(6, 8, 10))
        bx, by = rng.choice([rng.uniform(120, sx - 130), rng.uniform(sx + 130, 820)]), hz + rng.uniform(50, 110)
        c.path(f"M{P(bx - 40, by)} L{P(bx + 40, by)} L{P(bx + 30, by + 12)} L{P(bx - 30, by + 12)} Z", fill="#3a2a2a")
        c.poly([(bx, by - 4), (bx, by - 90), (bx + 40, by - 8)], fill="#f2ece0")
        c.poly([(bx - 4, by - 4), (bx - 4, by - 70), (bx - 34, by - 8)], fill="#e8dcc8")
        _dots(c, rng, [(0, 20, 960, hz - 10, ["#ffffff", "#f6a6b2", "#ffd27a", "#9cc8ec"], 1),
                       (0, hz + 10, 960, 540, ["#ffffff", "#7b4fa0", "#9ad8f0", "#2f4f8a"], 1.3)],
              rng.randint(14, 18), radii=(5, 6, 7))
        base = rng.choice([
            f"a pointillist {pal[3]} harbour with sailboats", f"pointillist {pal[3]} seascape in the style of Seurat",
            "a Seurat-style harbour painted in dots", f"{pal[3]} sea and sailboats in pointillism",
            "pointillism: sailboats on the sea, after Georges Seurat",
        ])
    else:
        c.bg(lin(90, "#8fc0e0", "#e8f0d8"))
        c.path(_qpath([(-20, 300), (300, 270), (650, 310), (980, 280)]) + " L980 545 L-20 545 Z",
               fill=lin(90, "#9ccf6a", "#4f8a3a"))
        c.path(_qpath([(-20, 400), (400, 380), (980, 420)]) + " L980 545 L-20 545 Z", fill=lin(90, "#e8c44a", "#d98a2a"))
        tx = rng.uniform(250, 700)
        c.line(tx, 330, tx + 4, 210, color="#4a3a2a", width=12)
        c.circle(tx, 170, rng.uniform(70, 85), fill="#3f7a3a", soft=20)
        c.circle(rng.uniform(80, 880), rng.uniform(60, 110), 30, fill="#fff3b0", glow=(18, A("#ffe08a", 50)))
        _dots(c, rng, [(0, 0, 960, 270, ["#ffffff", "#fff3b0", "#f6c6d0", "#6fa8dc"], 2),
                       (tx - 80, 100, tx + 80, 240, ["#8fd06a", "#2f5f8a", "#e8c44a", "#1f4a2a"], 2),
                       (0, 300, 960, 400, ["#f2d24b", "#3f8fc4", "#c6e07a"], 1.5),
                       (0, 400, 960, 540, ["#e8504a", "#7b4fa0", "#fff3b0", "#ff9a3a"], 2.5)],
              rng.randint(28, 34), radii=(6, 8, 10, 12))
        base = rng.choice([
            "a pointillist summer field with a lone tree", "pointillism landscape: wheat field, tree and sun",
            "a Seurat-style countryside in coloured dots", "pointillist meadow and poppies under a pale sun",
        ])
    return _cap(rng, base), c.dsl()


# ====================================================================== 11. Hiroshige
@register("famous_hiroshige", weight=1.0)
def gen_hiroshige(rng):
    c = Canvas()
    mode = rng.choice(["shower", "shower", "plum", "moon"])
    if mode == "shower":
        c.bg(lin(90, "#1d1f24", "#5a5f66", "#c9cbc2"))
        # far shore in the downpour
        fy = rng.uniform(190, 230)
        c.path(_qpath([(-10, fy + 10), (260, fy - 6), (560, fy + 12), (980, fy - 4)]) + f" L980 {round(fy + 40)} L-10 {round(fy + 40)} Z",
               fill=A("#3a4a3f", 80), soft=4)
        for _ in range(rng.randint(5, 7)):
            c.ell(rng.uniform(0, 960), fy + rng.uniform(-6, 6), rng.uniform(18, 30), rng.uniform(10, 16),
                  fill=A("#2f3a32", 80))
        c.rect(-10, fy + 30, 980, 560, fill=lin(90, "#8fa8a8", "#4f7a86", "#2f5a6a"))
        # raft on the river
        rx = rng.uniform(80, 280)
        c.rect(rx, fy + 80, 140, 9, fill="#4a3a2a", rot=-4)
        c.line(rx + 70, fy + 82, rx + 70, fy + 36, color="#3a2a1a", width=3)
        # bridge: big diagonal deck and piers in the foreground
        x0b = rng.uniform(140, 260)
        y0, y1 = rng.uniform(290, 320), rng.uniform(440, 470)
        Yb = lambda x: y0 + (y1 - y0) * (x - x0b) / (980 - x0b)
        for k in range(5):
            x = x0b + 60 + k * (900 - x0b) / 4.3
            c.rect(x, Yb(x) + 20, 14, 560 - Yb(x), fill="#3a2f26")
        c.poly([(x0b, y0 - 4), (980, y1 - 4), (980, y1 + 48), (x0b, y0 + 26)], fill=lin(90, "#a6845a", "#6b4f32"))
        c.line(x0b, y0 - 26, 980, y1 - 30, color="#5a4430", width=6)
        # travellers hurrying under umbrellas and straw hats
        for k in range(rng.randint(4, 5)):
            x = rng.uniform(x0b + 80, 930)
            yb = Yb(x) - 2
            col = rng.choice(["#2f3a4a", "#4a3f5a", "#1f2630"])
            c.shape("rrect", x - 10, yb - 50, 20, 50, fill=col, adj=40)
            if rng.random() < 0.6:
                c.shape("pie", x - 32, yb - 82, 64, 48, adj=[180, 0], fill=rng.choice(["#d9c9a0", "#c8b07a", "#e0d6b8"]))
            else:
                c.shape_c("tri", x, yb - 58, 44, 20, fill="#c8b07a")
        # slanting rain from top to bottom
        ang = math.radians(rng.uniform(-10, 6))
        for k in range(rng.randint(18, 22)):
            x = rng.uniform(-40, 980)
            y = rng.uniform(-20, 120)
            L = rng.uniform(380, 560)
            c.line(x, y, x + math.tan(ang) * L, y + L, color=A("#15171a", rng.randint(40, 75)), width=2)
        base = rng.choice([
            "Hiroshige's Sudden Shower over Shin-Ohashi Bridge", "Sudden Shower over Shin-Ōhashi Bridge by Hiroshige",
            "recreate hiroshige's sudden shower over the bridge", "a Hiroshige rain scene, ukiyo-e woodblock style",
            "Utagawa Hiroshige: travellers caught in the rain on a bridge", "hiroshige rain on the bridge, flat vector",
        ])
        if rng.random() < 0.4:
            base += ": dark rain lines over a wooden bridge with people under umbrellas"
    elif mode == "plum":
        c.bg(lin(90, "#c8322b", "#f08a5a", "#f8e8d0"))
        c.rect(-10, 400, 980, 160, fill=lin(90, "#9ab86a", "#5f8a3f"))
        for _ in range(rng.randint(3, 4)):
            x = rng.uniform(450, 940)
            c.line(x, 400, x + rng.uniform(-10, 10), rng.uniform(300, 340), color="#4a3a2a", width=5)
            c.ell(x, rng.uniform(290, 320), rng.uniform(40, 60), rng.uniform(20, 28), fill=A("#ffffff", 85))
        c.rect(380, 395, 600, 8, fill="#6b5a3a")
        # the great plum branch in the foreground
        bx = rng.uniform(80, 200)
        c.path(_qpath([(bx - 40, 560), (bx + 30, 420), (bx - 10, 300), (bx + 120, 170), (bx + 260, 120),
                       (bx + 420, 60), (bx + 560, -10)]), fill="none", stroke="#2a1a14", sw=34)
        c.path(_qpath([(bx + 120, 170), (bx + 210, 220), (bx + 330, 230)]), fill="none", stroke="#2a1a14", sw=14)
        c.path(_qpath([(bx - 10, 300), (bx - 60, 200), (bx - 40, 80)]), fill="none", stroke="#2a1a14", sw=16)
        for _ in range(rng.randint(16, 20)):
            t = rng.random() ** 0.6
            seg = rng.choice([((bx + 120, 170), (bx + 560, -10)), ((bx + 120, 170), (bx + 330, 230)),
                              ((bx - 10, 300), (bx - 40, 80)), ((bx - 10, 300), (bx + 120, 170))])
            x = seg[0][0] + (seg[1][0] - seg[0][0]) * t + rng.uniform(-24, 24)
            y = seg[0][1] + (seg[1][1] - seg[0][1]) * t + rng.uniform(-24, 24)
            c.circle(x, y, rng.uniform(8, 12), fill=rng.choice(["#ffffff", "#ffffff", "#fde4ea"]), stroke="#e07a8a", sw=2)
        base = rng.choice([
            "Hiroshige's Plum Park in Kameido", "Plum Garden at Kameido by Hiroshige", "recreate hiroshige plum park",
            "a Hiroshige plum blossom branch against a red sky", "ukiyo-e plum blossoms after Hiroshige",
        ])
        if rng.random() < 0.4:
            base += ": a dark gnarled plum branch with white blossoms over a red-to-cream sky"
    else:
        c.bg(lin(90, "#0f1a3a", "#2f4a7a", "#c9b98a"))
        mx, my = rng.uniform(560, 820), rng.uniform(110, 170)
        c.circle(mx, my, 62, fill="#f6eed0", glow=(25, A("#f6eed0", 35)))
        for _ in range(rng.randint(2, 3)):
            y = rng.uniform(170, 260)
            c.ell(rng.uniform(100, 860), y, rng.uniform(160, 260), 10, fill=A("#e8dcc0", 55), soft=4)
        fx = rng.uniform(300, 520)
        c.poly([(fx - 150, 380), (fx - 18, 300), (fx + 18, 300), (fx + 150, 380)], fill="#4a5a7a")
        c.poly([(fx - 45, 328), (fx - 18, 300), (fx + 18, 300), (fx + 45, 328), (fx + 15, 322), (fx, 330),
                (fx - 15, 322)], fill="#eef0f2")
        c.path(_qpath([(-20, 400), (180, 340), (380, 385), (620, 350), (980, 390)]) + " L980 545 L-20 545 Z",
               fill=lin(90, "#2f3f5a", "#1a2236"))
        c.rect(-10, 440, 980, 120, fill=lin(90, "#3a5a7a", "#1f3550"))
        for _ in range(rng.randint(3, 4)):
            x, y = rng.uniform(40, 880), rng.uniform(460, 520)
            c.line(x, y, x + rng.uniform(40, 120), y, color=A("#f6eed0", 45), width=2)
        # silhouette pine
        px = rng.choice([rng.uniform(60, 220), rng.uniform(760, 900)])
        c.path(_qpath([(px, 560), (px + 20, 430), (px - 10, 330), (px + 40, 250)]), fill="none", stroke="#141414", sw=16)
        for k, (ox, oy, rx) in enumerate([(40, 250, 80), (-20, 320, 70), (50, 380, 60)]):
            c.ell(px + ox, oy, rx, 18, fill="#1a2a1f")
        base = rng.choice([
            "a Hiroshige-style full moon over a bay with Mount Fuji", "ukiyo-e moonlit landscape after Hiroshige",
            "a woodblock print of the moon over the sea, Hiroshige style", "hiroshige night view with a full moon and pine",
        ])
    return _cap(rng, base), c.dsl()


# ====================================================================== 12. Portraits
def _pearl_girl(c, rng, way):
    turban, drape, jacket = "#2c4a8f", "#e2b64e", "#b08436"
    bgc = "#100e0c"
    words = None
    if way == "pop":
        turban, drape, jacket, bgc, words = "#ff3d8b", "#00c2c7", "#ffd23f", "#2a1b5a", "pop-art colours"
    elif way == "pastel":
        turban, drape, jacket, bgc, words = "#9ab8e8", "#f6d8a0", "#e8c4a8", "#4a5070", "soft pastels"
    elif way == "teal":
        turban, drape, jacket, bgc, words = "#0f7a7a", "#e88a3a", "#c4a050", "#0d1418", "teal and orange"
    dx = rng.uniform(-40, 40)
    dy = rng.uniform(-12, 18)
    X = lambda x: x + dx
    Y = lambda y: y + dy
    c.bg(rad(("#2a241c" if way == "classic" else lighten(bgc, 0.15), 0), (bgc, 100)))
    # jacket and white collar
    c.path(f"M{P(X(250), Y(545))} Q{P(X(290), Y(420))} {P(X(430), Y(405))} L{P(X(560), Y(410))} Q{P(X(650), Y(440))} {P(X(690), Y(545))} Z",
           fill=lin(0, lighten(jacket, 0.15), darken(jacket, 0.45)))
    c.path(f"M{P(X(330), Y(545))} Q{P(X(360), Y(470))} {P(X(430), Y(440))}", fill="none", stroke=darken(jacket, 0.4), sw=4)
    # neck in shadow
    c.poly([(X(440), Y(340)), (X(530), Y(340)), (X(545), Y(440)), (X(450), Y(440))], fill=lin(0, "#c8a07a", "#6a4a32"))
    c.ell(X(500), Y(438), 62, 18, fill="#f4f1ea", rot=-6)
    # yellow drape hanging behind the head
    c.path(f"M{P(X(505), Y(175))} Q{P(X(585), Y(200))} {P(X(575), Y(300))} Q{P(X(570), Y(380))} {P(X(600), Y(430))} "
           f"L{P(X(545), Y(430))} Q{P(X(525), Y(330))} {P(X(520), Y(230))} Z", fill=lin(0, drape, darken(drape, 0.35)))
    # face, lit from the left
    c.ell(X(455), Y(285), 66, 84, fill=lin(0, "#f6dcbc", "#e0b890", "#9a7050"))
    c.ell(X(505), Y(330), 26, 40, fill=A("#7a5438", 45), soft=12)
    # eyes looking at the viewer, nose and parted lips
    for ex, sz in ((X(418), 0.85), (X(472), 1.0)):
        c.ell(ex, Y(283), 13 * sz, 7, fill="#f2ece4")
        c.circle(ex - 2, Y(283), 6.5 * sz, fill="#3a2a1e")
        c.circle(ex - 4, Y(281), 1.8, fill="#ffffff")
    c.path(f"M{P(X(440), Y(285))} Q{P(X(428), Y(312))} {P(X(434), Y(322))}", fill="none", stroke="#b0805a", sw=3)
    c.ell(X(442), Y(346), 16, 7, fill="#c4524a")
    c.line(X(428), Y(346), X(456), Y(347), color="#6a2a24", width=2)
    # blue turban wrapped over the forehead, yellow crown on top
    c.path(f"M{P(X(388), Y(262))} Q{P(X(380), Y(190))} {P(X(450), Y(180))} Q{P(X(520), Y(172))} {P(X(540), Y(250))} "
           f"Q{P(X(470), Y(222))} {P(X(388), Y(262))} Z", fill=lin(90, lighten(turban, 0.25), turban, darken(turban, 0.3)))
    c.path(f"M{P(X(400), Y(225))} Q{P(X(450), Y(205))} {P(X(525), Y(225))}", fill="none", stroke=A(lighten(turban, 0.5), 70), sw=4)
    c.path(f"M{P(X(430), Y(185))} Q{P(X(450), Y(140))} {P(X(505), Y(145))} Q{P(X(535), Y(160))} {P(X(515), Y(185))} Z",
           fill=lin(0, lighten(drape, 0.2), darken(drape, 0.2)))
    # the pearl glinting in the shadow
    c.circle(X(522), Y(365), 12, fill=rad(("#ffffff", 0), ("#d8dce2", 45), ("#6a7078", 100)), glow=(6, A("#ffffff", 25)))
    c.circle(X(518), Y(360), 3.5, fill="#ffffff")
    base = rng.choice([
        "Vermeer's Girl with a Pearl Earring", "Girl with a Pearl Earring by Johannes Vermeer",
        "recreate vermeer girl with a pearl earring", "Girl with a Pearl Earring as a flat vector portrait",
        "a simplified Girl with a Pearl Earring in PowerPoint shapes", "Johannes Vermeer's girl with the pearl earring",
    ])
    if rng.random() < 0.4:
        base += ": blue and yellow turban, glancing eyes and a glowing pearl against a dark background"
    return _with_way(rng, base, words)


def _mona_lisa(c, rng, way):
    words = None
    land = ["#a8b894", "#7d9470", "#55704f"]
    dress, hair, skin = "#2a2418", "#3a2a1a", ["#ecc690", "#c4925a"]
    if way == "pop":
        land, dress, hair, skin, words = ["#ffd23f", "#ff8fab", "#3ec1d3"], "#2a1b5a", "#ff3d8b", ["#ffe0c2", "#f2a07a"], "pop-art colours"
    elif way == "pastel":
        land, dress, hair, skin, words = ["#d8e8f2", "#bcd8c8", "#a8c4b8"], "#6a6090", "#8a6a5a", ["#fbe6d2", "#e8c4a8"], "soft pastels"
    elif way == "teal":
        land, dress, hair, skin, words = ["#9ad0c8", "#4a9a94", "#1f5a5a"], "#1a1f2a", "#2a1a12", ["#f2c690", "#d0884a"], "teal and orange"
    dx = rng.uniform(-30, 30)
    dy = rng.uniform(-12, 18)
    X = lambda x: x + dx
    Y = lambda y: y + dy
    c.bg(lin(90, land[0], land[1], land[2]))
    # misty mountains, winding road and water
    hl, hr = rng.uniform(-25, 25), rng.uniform(-30, 30)
    c.path(_qpath([(-20, 250 + hl), (120, 200 + hl), (250, 230 + hl), (330, 180 + hl), (420, 270)]) + " L420 330 L-20 330 Z",
           fill=A(lighten(land[2], 0.25), 80), soft=6)
    c.path(_qpath([(560, 230), (680, 130 + hr), (800, 190 + hr), (980, 120 + hr)]) + " L980 300 L560 300 Z",
           fill=A(lighten(land[2], 0.25), 80), soft=6)
    c.ell(rng.uniform(120, 220), 255 + hl, 110, 12, fill=A("#e8f0e8", 55), soft=6)
    rx = rng.uniform(-30, 30)
    c.path(_qpath([(60 + rx, 540), (130 + rx, 430), (230 + rx, 380), (170 + rx, 320)]), fill="none",
           stroke=A("#c8a46a", 60), sw=9)
    c.path(_qpath([(850, 540), (790 - rx, 430), (880, 350)]), fill="none", stroke=A("#c8a46a", 50), sw=7)
    # long dark hair falling past the shoulders (behind everything)
    c.path(f"M{P(X(480), Y(112))} Q{P(X(402), Y(112))} {P(X(408), Y(210))} Q{P(X(404), Y(290))} {P(X(380), Y(345))} L{P(X(580), Y(345))} "
           f"Q{P(X(556), Y(290))} {P(X(552), Y(210))} Q{P(X(558), Y(112))} {P(X(480), Y(112))} Z", fill=hair, soft=3)
    # chest and neck, then the dark dress with its low rounded neckline
    c.ell(X(480), Y(330), 82, 60, fill=lin(90, skin[0], skin[1]))
    c.rect(X(460), Y(255), 40, 50, fill=lin(0, skin[1], skin[0]))
    c.path(f"M{P(X(300), Y(545))} Q{P(X(310), Y(330))} {P(X(395), Y(305))} Q{P(X(480), Y(385))} {P(X(565), Y(305))} "
           f"Q{P(X(650), Y(330))} {P(X(660), Y(545))} Z", fill=lin(0, darken(dress, 0.2), lighten(dress, 0.12), darken(dress, 0.3)))
    c.path(f"M{P(X(395), Y(307))} Q{P(X(480), Y(385))} {P(X(565), Y(307))}", fill="none", stroke=A("#a07a3a", 90), sw=3)
    # golden sleeve and folded hands
    c.path(f"M{P(X(340), Y(530))} Q{P(X(420), Y(450))} {P(X(580), Y(455))} L{P(X(590), Y(515))} Q{P(X(450), Y(505))} {P(X(340), Y(545))} Z",
           fill=lin(90, "#a8743a", "#6a4422"))
    c.ell(X(545), Y(482), 46, 17, fill=lin(90, skin[0], skin[1]), rot=-6)
    c.ell(X(588), Y(468), 34, 15, fill=lin(90, skin[0], skin[1]), rot=14)
    # face with the faint smile, translucent veil
    c.ell(X(480), Y(195), 52, 70, fill=lin(0, skin[0], skin[0], skin[1]), soft=2)
    c.path(f"M{P(X(436), Y(165))} Q{P(X(480), Y(102))} {P(X(524), Y(165))}", fill="none", stroke=hair, sw=8)
    for ex in (X(461), X(501)):
        c.ell(ex, Y(192), 9, 4.5, fill="#4a3220")
    c.path(f"M{P(X(481), Y(196))} Q{P(X(476), Y(218))} {P(X(484), Y(224))}", fill="none", stroke=A("#9a6a3a", 70), sw=2)
    c.path(f"M{P(X(466), Y(238))} Q{P(X(482), Y(245))} {P(X(499), Y(237))}", fill="none", stroke="#8a4a32", sw=3)
    base = rng.choice([
        "Leonardo da Vinci's Mona Lisa", "the Mona Lisa by Leonardo", "recreate the mona lisa",
        "Mona Lisa as a simplified flat portrait", "a Mona Lisa homage in PowerPoint shapes",
        "La Gioconda (Mona Lisa) by Leonardo da Vinci, flat vector",
    ])
    if rng.random() < 0.4:
        base += ": dark-haired woman with folded hands and a faint smile before a hazy winding landscape"
    return _with_way(rng, base, words)


@register("famous_portrait", weight=0.9)
def gen_portrait(rng):
    c = Canvas()
    way = "classic" if rng.random() < 0.65 else rng.choice(["pop", "pastel", "teal"])
    if rng.random() < 0.55:
        p = _pearl_girl(c, rng, way)
    else:
        p = _mona_lisa(c, rng, way)
    return _cap(rng, p), c.dsl()


# ====================================================================== 13. Subjects under a Starry-Night sky
def _sn_subject(c, rng, w, subj):
    dark = w["cyp"][0]
    town = w["town"]
    if subj == "cat":
        x, g = rng.uniform(560, 700), rng.uniform(440, 470)
        c.path(_qpath([(-20, g + 10), (x - 100, g - 10), (x + 120, g + 5), (980, g - 15)]) + " L980 545 L-20 545 Z",
               fill=lin(90, w["hill"][1], darken(w["hill"][1], 0.4)))
        c.ell(x, g - 45, 42, 52, fill=dark)
        c.circle(x - 6, g - 112, 28, fill=dark)
        c.shape("tri", x - 34, g - 150, 22, 28, fill=dark, rot=-12)
        c.shape("tri", x + 4, g - 152, 22, 28, fill=dark, rot=12)
        c.path(_qpath([(x + 35, g - 8), (x + 90, g - 5), (x + 95, g - 50), (x + 75, g - 70)]), fill="none",
               stroke=dark, sw=12)
        return rng.choice(["a cat", "a black cat", "a cat silhouette"]), "a cat sitting on a hill gazing at the swirling sky"
    if subj == "city":
        x = -10
        k = 0
        while x < 960:
            bw, bh = rng.uniform(55, 110), rng.uniform(90, 260)
            c.rect(x, 545 - bh, bw, bh, fill=mix(town, w["sky"][0], rng.uniform(0, 0.4)))
            if k % 2 == 0:
                c.rect(x + bw * 0.3, 545 - bh * 0.75, 8, 10, fill=w["win"], glow=(5, w["win"]))
            x += bw + rng.uniform(0, 8)
            k += 1
        return rng.choice(["a city skyline", "a sleeping city", "city rooftops"]), "a city skyline with glowing windows"
    if subj == "lighthouse":
        x = rng.uniform(600, 780)
        c.path(_qpath([(x - 260, 545), (x - 140, 450), (x + 60, 430), (x + 260, 470), (980, 470)]) + " L980 545 Z",
               fill=dark)
        c.circle(x, 270, 70, fill=A(w["halo"], 25), soft=20)
        c.shape("trap", x - 26, 290, 52, 150, fill=lin(0, "#e8e2d0", "#a8a294"), adj=18)
        for k in range(2):
            c.rect(x - 22 + k * 3, 320 + k * 50, 44 - k * 6, 18, fill="#b8322a")
        c.rect(x - 16, 262, 32, 28, fill=w["star"], glow=(14, w["halo"]))
        c.shape("tri", x - 22, 238, 44, 26, fill=dark)
        return rng.choice(["a lighthouse", "a lighthouse on a cliff"]), "a lighthouse on a dark cliff shining under the swirls"
    if subj == "windmill":
        x, g = rng.uniform(580, 760), rng.uniform(455, 475)
        c.path(_qpath([(-20, g + 15), (x - 80, g - 10), (x + 150, g + 10), (980, g - 5)]) + " L980 545 L-20 545 Z",
               fill=lin(90, w["hill"][1], darken(w["hill"][1], 0.4)))
        c.shape("trap", x - 30, g - 140, 60, 140, fill=dark, adj=25)
        c.shape_c("tri", x, g - 152, 52, 30, fill=dark)
        a0 = rng.uniform(0, 90)
        for k in range(2):
            c.rect(x - 11, g - 152 - 135, 22, 270, fill=A(dark, 92), rot=a0 + k * 90)
        c.rect(x - 6, g - 60, 12, 16, fill=w["win"], glow=(5, w["win"]))
        return rng.choice(["a windmill", "a Dutch windmill"]), "a windmill silhouetted on a hill"
    if subj == "sea":
        c.rect(-10, 380, 980, 170, fill=lin(90, w["hill"][0], w["hill"][1]))
        for k in range(3):
            y = 400 + k * 40
            ph = rng.uniform(0, 3)
            c.path(_qpath([(-30 + i * 260, y + 10 * math.sin(ph + i * 2)) for i in range(5)]), fill="none",
                   stroke=A(w["swirl"][k % 2], 60), sw=8)
        bx = rng.uniform(250, 650)
        c.path(f"M{P(bx - 60, 445)} L{P(bx + 60, 445)} L{P(bx + 40, 470)} L{P(bx - 40, 470)} Z", fill=dark)
        c.poly([(bx, 440), (bx, 330), (bx + 55, 440)], fill=w["swirl"][1])
        c.poly([(bx - 5, 440), (bx - 5, 350), (bx - 45, 440)], fill=w["swirl"][0])
        return rng.choice(["a sailboat at sea", "a little boat on the sea"]), "a sailboat on a swirling sea"
    # lone tree on a hill
    x, g = rng.uniform(560, 760), rng.uniform(450, 470)
    c.path(_qpath([(-20, g + 15), (x - 120, g - 10), (x + 120, g - 15), (980, g + 10)]) + " L980 545 L-20 545 Z",
           fill=lin(90, w["hill"][1], darken(w["hill"][1], 0.4)))
    c.path(_qpath([(x - 10, g), (x, g - 80), (x - 30, g - 140)]), fill="none", stroke=dark, sw=18)
    c.path(_qpath([(x, g - 80), (x + 40, g - 130), (x + 70, g - 150)]), fill="none", stroke=dark, sw=10)
    for ox, oy, r in ((-45, -165, 58), (45, -170, 55), (0, -215, 60)):
        c.circle(x + ox, g + oy, r, fill=dark)
    for ox, oy, r in ((-45, -165, 38), (45, -170, 36), (0, -215, 40)):
        _arc(c, x + ox, g + oy, r, rng.choice([160, 200]), rng.choice([20, 60]), 7, A(w["cypl"], 85))
    return rng.choice(["a lone tree", "an old tree on a hill"]), "a lone tree with curling branches on a hill"


@register("famous_starry_style", weight=1.2)
def gen_starry_style(rng):
    way, w = _way(rng, SN_WAYS, 0.6)
    c = Canvas()
    subj = rng.choice(["cat", "city", "lighthouse", "windmill", "sea", "tree"])
    _sn_sky(c, rng, w, bottom=400, n_stars=rng.randint(4, 5))
    short, desc = _sn_subject(c, rng, w, subj)
    p = rng.choice([
        f"{short} in the style of Van Gogh's Starry Night", f"{short} under a Starry Night sky, Van Gogh style",
        f"{short}, Van Gogh Starry Night style", f"paint {short} like Van Gogh's The Starry Night",
        f"{desc}, inspired by Van Gogh", f"Starry Night inspired scene: {desc}",
        f"{short} with a swirling Van Gogh night sky",
    ])
    return _cap(rng, _with_way(rng, p, w["words"])), c.dsl()


# ====================================================================== 14. Pop-art panels
POP_SETS = [
    ["#ff3d8b", "#ffd23f", "#00c2c7", "#7b2ff7", "#ff7a00", "#2ecc71", "#111111", "#ffffff"],
    ["#e63946", "#f1fa3c", "#3a86ff", "#ff006e", "#06d6a0", "#ffbe0b", "#111111", "#ffffff"],
    ["#f72585", "#4cc9f0", "#fee440", "#9b5de5", "#00f5d4", "#ff8500", "#111111", "#ffffff"],
]


def _pop_subject(c, subj, x, y, s, fg, accent, ink):
    if subj == "heart":
        c.shape_c("heart", x, y + 4, s, s * 0.9, fill=fg, stroke=ink, sw=4)
        c.ell(x - s * 0.2, y - s * 0.18, s * 0.08, s * 0.05, fill="#ffffff", rot=-30)
    elif subj == "star":
        c.shape_c("star5", x, y, s * 1.05, s, fill=fg, stroke=ink, sw=4, adj=22)
    elif subj == "lips":
        c.path(f"M{P(x - s * 0.5, y)} Q{P(x - s * 0.25, y - s * 0.35)} {P(x, y - s * 0.12)} Q{P(x + s * 0.25, y - s * 0.35)} "
               f"{P(x + s * 0.5, y)} Q{P(x, y + s * 0.45)} {P(x - s * 0.5, y)} Z", fill=fg, stroke=ink, sw=4)
        c.path(f"M{P(x - s * 0.45, y)} Q{P(x, y + s * 0.1)} {P(x + s * 0.45, y)}", fill="none", stroke=ink, sw=3)
    elif subj == "flower":
        for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            c.circle(x + dx * s * 0.2, y + dy * s * 0.2, s * 0.26, fill=fg, stroke=ink, sw=3)
        c.circle(x, y, s * 0.12, fill=accent, stroke=ink, sw=3)
    elif subj == "banana":
        c.path(f"M{P(x - s * 0.45, y - s * 0.25)} Q{P(x - s * 0.1, y + s * 0.55)} {P(x + s * 0.45, y - s * 0.2)} "
               f"Q{P(x, y - s * 0.12)} {P(x - s * 0.45, y - s * 0.25)} Z", fill=fg, stroke=ink, sw=4)
        c.ell(x + s * 0.45, y - s * 0.2, s * 0.04, s * 0.06, fill=ink)
    elif subj == "cat":
        c.circle(x, y + s * 0.05, s * 0.36, fill=fg, stroke=ink, sw=4)
        c.shape_c("tri", x - s * 0.22, y - s * 0.33, s * 0.22, s * 0.24, fill=fg, rot=-15)
        c.shape_c("tri", x + s * 0.22, y - s * 0.33, s * 0.22, s * 0.24, fill=fg, rot=15)
        for k in (-1, 1):
            c.ell(x + k * s * 0.13, y, s * 0.05, s * 0.09, fill=ink)
        c.shape_c("tri", x, y + s * 0.13, s * 0.08, s * 0.06, fill=accent, rot=180)
    elif subj == "bolt":
        c.shape_c("bolt", x, y, s * 0.6, s, fill=fg, stroke=ink, sw=4)
    else:  # cherry
        c.path(f"M{P(x - s * 0.2, y + s * 0.1)} Q{P(x - s * 0.1, y - s * 0.35)} {P(x + s * 0.15, y - s * 0.4)}", fill="none",
               stroke=ink, sw=4)
        c.path(f"M{P(x + s * 0.2, y + s * 0.15)} Q{P(x + s * 0.15, y - s * 0.2)} {P(x + s * 0.15, y - s * 0.4)}", fill="none",
               stroke=ink, sw=4)
        c.circle(x - s * 0.2, y + s * 0.2, s * 0.2, fill=fg, stroke=ink, sw=4)
        c.circle(x + s * 0.2, y + s * 0.25, s * 0.2, fill=fg, stroke=ink, sw=4)


def _a(noun):
    return noun if noun.endswith("s") and not noun.endswith("ss") else ("an " if noun[0] in "aeiou" else "a ") + noun


@register("famous_pop_art", weight=1.0)
def gen_pop_art(rng):
    c = Canvas()
    cols = rng.choice(POP_SETS)[:]
    ink, white = cols[-2], cols[-1]
    bright = cols[:-2]
    subj = rng.choice(["heart", "star", "lips", "flower", "banana", "cat", "bolt", "cherry"])
    names = {"heart": "heart", "star": "star", "lips": "lips", "flower": "flower", "banana": "banana",
             "cat": "cat face", "bolt": "lightning bolt", "cherry": "cherries"}
    one = {"lips": "red lips", "cherry": "pair of cherries"}.get(subj, names[subj])
    many = {"lips": "lips", "cherry": "cherries"}.get(subj, names[subj] + "s")
    mode = rng.choice(["grid4", "grid4", "grid4", "strip3", "burst"])
    c.bg(ink)
    if mode in ("grid4", "strip3"):
        cells = [(0, 0), (480, 0), (0, 270), (480, 270)] if mode == "grid4" else [(0, 0), (320, 0), (640, 0)]
        cw, ch = (480, 270) if mode == "grid4" else (320, 540)
        g = 6
        rng.shuffle(bright)
        for k, (x, y) in enumerate(cells):
            bgc = bright[k % len(bright)]
            fg = bright[(k + 2) % len(bright)]
            acc = bright[(k + 4) % len(bright)]
            c.rect(x + g, y + g, cw - 2 * g, ch - 2 * g, fill=bgc)
            # halftone dots in one corner
            for i in range(3):
                for j in range(2 - (i > 1)):
                    c.circle(x + cw - 30 - i * 22, y + 28 + j * 22, 6, fill=A(white, 55))
            s = min(cw, ch) * 0.7
            _pop_subject(c, subj, x + cw / 2, y + ch / 2, s, fg, acc, ink)
        p = rng.choice([
            f"a pop-art {'four' if mode == 'grid4' else 'three'}-panel colour grid of {_a(one)}",
            f"pop art {one} repeated in {'four' if mode == 'grid4' else 'three'} bright colourways",
            f"Make a pop-art grid of {many} in clashing colours",
            f"silkscreen-style pop art: {'2x2' if mode == 'grid4' else 'three'} panels of {_a(one)}",
            f"repeated {one} pop-art print with halftone dots",
        ])
    else:
        bgc, burst, fg, acc = rng.sample(bright, 4)
        c.bg(bgc)
        for i in range(6):
            for j in range(4):
                c.circle(60 + i * 170 + (j % 2) * 85, 60 + j * 140, 14, fill=A(white, 40))
        c.shape_c("star12", 480, 270, 620, 480, fill=burst, stroke=ink, sw=6, adj=32)
        c.shape_c("star12", 480, 270, 470, 360, fill=white, stroke=ink, sw=5, adj=30, rot=15)
        _pop_subject(c, subj, 480, 270, 240, fg, acc, ink)
        p = rng.choice([
            f"comic-book pop-art burst with {_a(one)}", f"a pop art explosion behind {_a(one)}",
            f"retro comic pop-art {one} on a starburst with halftone dots",
        ])
    return _cap(rng, p), c.dsl()


# ====================================================================== 15. Colour field / nested squares
@register("famous_color_field", weight=0.9)
def gen_color_field(rng):
    c = Canvas()
    mode = rng.choice(["field", "field", "squares", "zip"])
    schemes = [
        ("#8a1c1c", ["#e05a1e", "#3a0d0d", "#c8401e"], "deep red and orange"),
        ("#2a2a4a", ["#4a5a9a", "#1a1a2e", "#8a3a5a"], "indigo and plum"),
        ("#c8501e", ["#f2b134", "#9a2a14", "#f28c28"], "orange and yellow"),
        ("#1f3a3a", ["#2f7a6a", "#0f1f1f", "#c8b46a"], "dark teal and ochre"),
        ("#5a1a3a", ["#d84a6a", "#2a0a1a", "#f2a0a0"], "maroon and pink"),
        ("#e8d8c0", ["#d8a040", "#a83a2a", "#f2e2b8"], "cream, mustard and red"),
        ("#101018", ["#2a2a3a", "#4a2a2a", "#1a2a3a"], "near-black and dark maroon"),
    ]
    ground, blocks, words = rng.choice(schemes)
    if mode == "field":
        c.bg(lin(90, lighten(ground, 0.05), darken(ground, 0.1)))
        n = rng.choice([2, 2, 3])
        m = rng.uniform(70, 110)
        gap = rng.uniform(22, 36)
        H_ = (540 - 2 * m * 0.6 - gap * (n - 1))
        hs = [rng.uniform(0.7, 1.3) for _ in range(n)]
        hs = [h / sum(hs) * H_ for h in hs]
        y = m * 0.6
        for k in range(n):
            col = blocks[k % len(blocks)]
            c.rect(m, y, 960 - 2 * m, hs[k], fill=lin(90, lighten(col, 0.08), col, darken(col, 0.1)),
                   soft=rng.randint(10, 22))
            c.rect(m + 20, y + 15, 960 - 2 * m - 40, hs[k] * 0.5, fill=A(lighten(col, 0.2), 25), soft=25)
            y += hs[k] + gap
        p = rng.choice([
            f"a colour field painting with soft-edged stacked rectangles in {words}",
            f"abstract expressionist colour field: {['', '', 'two', 'three'][n]} glowing rectangles on "
            f"{_a(color_word(ground))} ground",
            f"Make a colour field painting, {words}, soft blurred edges",
            f"meditative colour-field abstraction of stacked hazy rectangles, {words}",
        ])
    elif mode == "squares":
        pal = rng.choice([["#e8c547", "#f2a541", "#d95d39", "#7a2e2a"], ["#c9d6df", "#8fb3c9", "#4f7a9a", "#1f3a5a"],
                          ["#f2e6c8", "#e0b86a", "#9a7a3a", "#4a3a1a"], ["#d8e8c8", "#9ac49a", "#5a9a6a", "#2a5a3a"]])
        if rng.random() < 0.5:
            pal = pal[::-1]
        c.bg("#efe9dc")
        S = 500
        x0, y0 = 480 - S / 2, 20
        if rng.random() < 0.4:
            pal = pal[:3]
        for k, col in enumerate(pal):
            s = S * (1 - k * (0.2 if len(pal) == 4 else 0.26))
            c.rect(480 - s / 2, y0 + (S - s) * 0.75, s, s, fill=col)
        p = rng.choice([
            "a nested squares colour study", "homage-to-the-square style nested squares in harmonious tones",
            "Make concentric squares sinking toward the bottom, colour interaction study",
            "four nested squares, mid-century colour theory painting",
        ])
    else:
        c.bg(lin(0, ground, lighten(ground, 0.06), ground))
        x = rng.uniform(200, 760)
        zc = rng.choice(blocks[:1] + ["#f2ece0", "#111111"])
        c.rect(x, -10, rng.choice([8, 12, 18]), 560, fill=zc)
        p = rng.choice([
            f"a minimalist {color_word(ground)} colour field with a single {color_word(zc)} vertical stripe",
            "a vast flat colour field split by a thin vertical zip", "minimal abstract painting: one colour, one vertical line",
        ])
    return _cap(rng, p), c.dsl()


def color_word(c):
    from .common import color_name
    return color_name(c)


# ====================================================================== 16. Art deco poster
@register("famous_art_deco", weight=1.0)
def gen_art_deco(rng):
    c = Canvas()
    pal = rng.choice([
        dict(bg=["#0d1b2a", "#1b263b"], gold="#d4af37", ray=["#1b3a5a", "#24486e"], accent="#e0c27a", sun="#f2c14e",
             words="navy and gold"),
        dict(bg=["#0b0b0b", "#1a1a1a"], gold="#c9a227", ray=["#222222", "#2e2e2e"], accent="#efd9a0", sun="#e8b84a",
             words="black and gold"),
        dict(bg=["#0f3d3a", "#14524e"], gold="#e3b55b", ray=["#18605a", "#1f746c"], accent="#f2d8a0", sun="#f2a65a",
             words="teal and gold"),
        dict(bg=["#3a0f2a", "#521a3c"], gold="#e8b86a", ray=["#6a2450", "#7c2e5e"], accent="#f6d6b0", sun="#ff8a65",
             words="plum and rose gold"),
    ])
    c.bg(lin(90, *pal["bg"]))
    subj = rng.choice(["tower", "tower", "sunrise", "fan"])
    cx, cy = 480, 545 if subj != "fan" else 545
    # sunburst rays
    n = rng.choice([14, 18, 22])
    R = 760
    step = 180 / n
    for k in range(0, n, 2):
        a0 = 180 + k * step
        c.shape("pie", cx - R, cy - R, 2 * R, 2 * R, adj=[a0, a0 + step], fill=pal["ray"][k // 2 % 2])
    # stepped arches
    for k, r in enumerate([330, 300]):
        _arc(c, cx, cy, r, 180, 0, 6 - k * 2, pal["gold"])
    if subj == "tower":
        c.circle(cx, cy - 230, 120, fill=A(pal["sun"], 25), soft=40)
        tw = rng.uniform(110, 140)
        steps = [(tw, 290), (tw * 0.75, 350), (tw * 0.5, 400), (tw * 0.3, 430)]
        for wdt, hgt in steps:
            c.rect(cx - wdt / 2, 545 - hgt, wdt, hgt, fill=lin(0, darken(pal["bg"][0], 0.2), pal["ray"][1], darken(pal["bg"][0], 0.3)))
        c.shape("tri", cx - tw * 0.15, 545 - 505, tw * 0.3, 78, fill=pal["gold"])
        for k in range(5):
            x = cx - tw * 0.36 + k * tw * 0.18
            c.line(x, 545 - 270, x, 545, color=A(pal["gold"], 70), width=3)
        for side in (-1, 1):
            for k in range(2):
                bx = cx + side * (170 + k * 120)
                bw, bh = 90 - k * 10, 230 - k * 80
                c.rect(bx - bw / 2, 545 - bh, bw, bh, fill=darken(pal["bg"][0], 0.15), stroke=pal["gold"], sw=2)
        p = rng.choice([
            f"an art deco poster of a skyscraper against a sunburst, {pal['words']}",
            f"art deco sunburst poster with a stepped skyscraper and spire in {pal['words']}",
            "1920s art deco skyline poster with radiating rays", "Make an art deco city tower poster",
        ])
    elif subj == "sunrise":
        c.circle(cx, 545 - 60, 150, fill=pal["sun"], glow=(30, A(pal["sun"], 40)))
        for k in range(4):
            y = 545 - 150 + k * 24
            c.rect(cx - 160, y, 320, 9 + k * 2, fill=pal["bg"][0])
        c.rect(-10, 462, 980, 90, fill=lin(90, pal["ray"][0], pal["bg"][0]))
        for k in range(3):
            y = 470 + k * 26
            c.path(_qpath([(-20 + i * 125 + k * 40, y + (10 if i % 2 else -10)) for i in range(9)]), fill="none",
                   stroke=pal["gold"], sw=4)
        p = rng.choice([
            f"an art deco sunburst poster with a striped rising sun over stylised waves, {pal['words']}",
            "art deco sunrise poster, gold rays and geometric waves", "Make a 1920s art deco sunburst over the sea",
        ])
    else:
        for k in range(3):
            r = 240 - k * 70
            c.shape("pie", cx - r, 545 - r, 2 * r, 2 * r, adj=[180, 0],
                    fill=[pal["gold"], pal["bg"][0], pal["accent"]][k])
        for k in range(9):
            a = math.radians(180 + k * 22.5)
            c.line(cx, 545, cx + math.cos(a) * 240, 545 + math.sin(a) * 240, color=pal["bg"][0], width=4)
        c.circle(cx, 545, 40, fill=pal["sun"])
        p = rng.choice([
            f"an art deco fan motif poster in {pal['words']}", "art deco sunburst with a pleated fan and gold arches",
            "Make a geometric art deco fan and sunburst design",
        ])
    # symmetric gold frame lines
    for side in (-1, 1):
        x = 480 + side * 440
        c.line(x, 30, x, 510, color=pal["gold"], width=3)
        c.line(x + side * 10, 50, x + side * 10, 490, color=A(pal["gold"], 60), width=1.5)
    c.line(40, 30, 920, 30, color=pal["gold"], width=3)
    return _cap(rng, p), c.dsl()


# ====================================================================== 17. Paper cut-outs
def _cut_leaf(rng, x, y, L, ang, lobes):
    """Organic seaweed / frond shape: deep alternating lobes along a curved axis."""
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    nx, ny = -uy, ux
    bend = rng.uniform(-0.15, 0.15)

    def at(t, off):
        bx = x + ux * L * t + nx * L * bend * math.sin(math.pi * t)
        by = y + uy * L * t + ny * L * bend * math.sin(math.pi * t)
        return (bx + nx * off, by + ny * off)
    left, right = [], []
    for i in range(lobes):
        t0 = 0.12 + 0.8 * i / lobes
        wd = L * 0.36 * (1 - 0.5 * i / lobes)
        left += [at(t0, 7), at(t0 + 0.2, wd)]
        right += [at(t0 + 0.08, -7), at(t0 + 0.26, -wd * 0.9)]
    return [at(0, 5)] + left + [at(1, 0)] + right[::-1] + [at(0, -5)]


@register("famous_cutout", weight=1.0)
def gen_cutout(rng):
    c = Canvas()
    pal = rng.choice([
        (["#1f4e9c", "#f2ead8", "#e8522a"], ["#2a6a3a", "#f2c12e", "#111111", "#e8522a", "#1f4e9c"], "blue, orange and green"),
        (["#e8522a", "#f6e7c8", "#2a6a5a"], ["#1f3a8a", "#f2c12e", "#f2ead8", "#111111"], "orange, cream and teal"),
        (["#f2c12e", "#1f3a8a", "#f2ead8"], ["#e8522a", "#2a6a3a", "#111111", "#ff8fab"], "yellow and ultramarine"),
        (["#ff8fab", "#2a9d8f", "#fff1d6"], ["#264653", "#f4a261", "#e76f51", "#ffffff"], "pink and teal"),
    ])
    panels, cutcols, words = pal
    c.bg(panels[0])
    mode = rng.choice(["blocks", "blocks", "single"])
    if mode == "blocks":
        nb = rng.randint(2, 3)
        xs = sorted(rng.sample(range(220, 760), nb - 1))
        edges = [0] + xs + [960]
        for k in range(nb):
            c.rect(edges[k], 0, edges[k + 1] - edges[k], 540, fill=panels[k % len(panels)])
        centers = [((edges[k] + edges[k + 1]) / 2, 270) for k in range(nb)]
    else:
        c.rect(70, 50, 820, 440, fill=panels[1])
        centers = [(260, 270), (480, 270), (700, 270)]
    n = 0
    for k, (x, y) in enumerate(centers):
        col = rng.choice([cc for cc in cutcols if cc != panels[k % len(panels)]])
        L = rng.uniform(260, 360)
        ang = -90 + rng.uniform(-18, 18)
        pts = _cut_leaf(rng, x - math.cos(math.radians(ang)) * L / 2, y - math.sin(math.radians(ang)) * L / 2,
                        L, ang, 3)
        c.path(_qpath(pts, closed=True), fill=col, shadow=(6, 3, A("#000000", 25)))
        n += 1
    # confetti cut-outs: little stars, discs and spirals
    for _ in range(rng.randint(3, 5)):
        x, y = rng.uniform(30, 930), rng.uniform(30, 510)
        col = rng.choice(cutcols)
        kind = rng.choice(["star", "star", "disc", "blob"])
        s = rng.uniform(40, 70)
        if kind == "star":
            c.shape_c(rng.choice(["star5", "star8", "star6"]), x, y, s, s, fill=col, rot=rng.uniform(0, 60),
                      adj=rng.randint(18, 30))
        elif kind == "disc":
            c.circle(x, y, s * 0.4, fill=col)
        else:
            c.path(_qpath([(x - s / 2, y), (x - s / 4, y - s / 2), (x + s / 3, y - s / 3), (x + s / 2, y + s / 4),
                           (x, y + s / 2)], closed=True), fill=col)
    p = rng.choice([
        f"a paper cut-out collage of seaweed leaves on bold colour blocks, {words}",
        f"Make a cut-paper collage with organic leaf shapes and little stars in {words}",
        "mid-century paper cut-out composition: algae forms, stars and colour panels",
        f"gouache cut-out shapes, playful leaves and confetti stars, {words}",
        "a cut-out paper collage in the style of late modernist decoupage",
    ])
    return _cap(rng, p), c.dsl()
