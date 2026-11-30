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
    # moon
    mx, my = rng.uniform(800, 870), rng.uniform(top + 70, top + 95)
    c.circle(mx, my, 64, fill=rad((lighten(w["halo"], 0.5), 0), (A(w["halo"], 70), 40), (A(w["halo"], 0), 100)))
    c.shape_c("moon", mx + 6, my, 34, 64, fill=w["moon"], adj=rng.randint(40, 55), rot=rng.randint(-25, 5),
              flip="h", glow=(10, A(w["moon"], 60)))
    # stars with halos
    spots = [(90, 70), (250, 45), (330, 130), (600, 60), (700, 150), (210, 215), (780, 250), (60, 260),
             (560, 300), (900, 230)]
    rng.shuffle(spots)
    n = n_stars or rng.randint(5, 7)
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
        if placed < 3:
            c.circle(x, y, r * 2.5, fill=A(w["halo"], 22), stroke=A(sw[0], 65), sw=3)
        c.circle(x, y, r, fill=w["star"], glow=(r * 1.6, A(w["halo"], 80)))
        placed += 1
    return info


def _cypress(c, rng, w, x, base, top, width):
    hw = width / 2
    hh = base - top
    pts = [(x - hw * 0.8, base + 10), (x - hw * 1.1, base - hh * 0.35), (x - hw * 0.3, base - hh * 0.55),
           (x - hw * 0.6, base - hh * 0.78), (x, top), (x + hw * 0.45, base - hh * 0.62),
           (x + hw * 0.25, base - hh * 0.45), (x + hw * 1.0, base - hh * 0.25), (x + hw * 0.7, base + 10)]
    c.path(_qpath(pts, closed=True), fill=lin(0, w["cyp"][0], w["cyp"][1], w["cyp"][0]), stroke=A(w["cypl"], 60), sw=3)
    c.path(_qpath([(x + hw * 0.1, base), (x - hw * 0.5, base - hh * 0.4), (x + hw * 0.05, top + hh * 0.2)]),
           fill="none", stroke=A(w["cypl"], 70), sw=5)


def _sn_village(c, rng, w, x0, x1, ground, n=None):
    """Little houses with lit windows and a church spire."""
    n = n or rng.randint(3, 4)
    church = rng.uniform(x0 + (x1 - x0) * 0.35, x0 + (x1 - x0) * 0.6)
    c.shape("tri", church - 9, ground - 118, 18, 82, fill=darken(w["town"], 0.2))
    c.rect(church - 14, ground - 40, 28, 40, fill=w["town"])
    xs = sorted(rng.uniform(x0, x1) for _ in range(n))
    for k, x in enumerate(xs):
        if abs(x - church) < 40:
            x += 70 if x > church else -70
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
    c.shape_c("moon", x, y, s * 0.55, s, fill=col, adj=45, rot=ang)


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
            _claw(c, x, y + 10, a + rng.uniform(-8, 8), rng.uniform(30, 40), w["foam"])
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
    c.path(_qpath([(bx - 50, 458), (bx, 420), (bx + 55, 455)]), fill="none", stroke=w["foam"], sw=8)
    for k in (-1, 1):
        _claw(c, bx + k * 30, 446, 90 - k * 60, 18, w["foam"])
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
            ": a towering blue wave curling over rowing boats, Mt Fuji in the distance",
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
        xs = sorted(rng.sample(range(40, 920, 20), rng.randint(4, 6)))
        ys = sorted(rng.sample(range(30, 510, 20), rng.randint(4, 5)))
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
        for _ in range(rng.randint(20, 26)):
            if rng.random() < 0.5:
                y, x = rng.choice(ys), rng.randint(0, 46) * 20
            else:
                x, y = rng.choice(xs), rng.randint(0, 26) * 20
            c.rect(x, y, lw, lw, fill=rng.choice([w["cols"][0], w["cols"][1], w["grey"], w["cols"][0]]))
        base = rng.choice([
            "Mondrian's Broadway Boogie Woogie", "Broadway Boogie Woogie by Piet Mondrian",
            "a Broadway Boogie Woogie homage", "mondrian boogie woogie grid of yellow streets",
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
            "Klimt's The Tree of Life", "The Tree of Life by Gustav Klimt", "Gustav Klimt Tree of Life in gold",
            "recreate klimt's tree of life", "a Tree of Life homage after Klimt, gold leaf style",
            "Klimt Stoclet Frieze tree of life in PowerPoint shapes",
        ])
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
            "Klimt's The Kiss as a gold mosaic", "The Kiss by Gustav Klimt, simplified in shapes",
            "a gold-leaf homage to Klimt's The Kiss", "gustav klimt the kiss, flat vector mosaic",
        ])
        if rng.random() < 0.5:
            base += ": a golden cloak patterned with black-and-white rectangles and colourful circles on a flower meadow"
    return _cap(rng, _with_way(rng, base, w["words"])), c.dsl()
