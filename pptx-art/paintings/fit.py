"""Approximate a painting with N translucent native shapes (primitive-style greedy fit).

Each step proposes random ellipses/triangles, hill-climbs the best one, and
picks its colour in closed form (optimal for a fixed opacity). The result is
emitted as PPTArt DSL on the 960x540 slide. Landscape paintings are cropped
full-bleed; portrait ones hang in a frame on a coloured wall.

python paintings/fit.py IMG.jpg --n 44 --kind mixed --alpha 0.7 --seed 0
"""
import math
import random

import numpy as np
from PIL import Image

S = 4                       # canvas units per working pixel
CW, CH = 960 // S, 540 // S  # working canvas 240 x 135

WALLS = [("#1f1d1b", "charcoal"), ("#5b1f2a", "deep burgundy"), ("#1d2b3a", "navy"),
         ("#d8d2c4", "warm grey"), ("#2f3e36", "dark green"), ("#ece6da", "off-white")]
FRAMES = [("#b08a3e", "gold"), ("#3b2a1f", "dark wood"), ("#111111", "black")]


def hexc(c):
    return "#" + "".join(f"{int(round(v)):02x}" for v in np.clip(c, 0, 255))


class Fitter:
    def __init__(self, target, region, rng):
        self.T = target.astype(np.float32)          # H x W x 3 (working canvas)
        self.x0, self.y0, self.x1, self.y1 = region  # working px
        self.rng = rng
        self.C = None
        self.strict = False

    # -- masks over a bbox ----------------------------------------------------
    def ell_mask(self, cx, cy, rx, ry, ang):
        r = max(rx, ry)
        bx0, by0 = max(self.x0, int(cx - r)), max(self.y0, int(cy - r))
        bx1, by1 = min(self.x1, int(cx + r) + 1), min(self.y1, int(cy + r) + 1)
        if bx1 <= bx0 or by1 <= by0:
            return None
        ys, xs = np.mgrid[by0:by1, bx0:bx1]
        dx, dy = xs + 0.5 - cx, ys + 0.5 - cy
        ca, sa = math.cos(ang), math.sin(ang)
        u, v = dx * ca + dy * sa, -dx * sa + dy * ca
        return (bx0, by0, (u / rx) ** 2 + (v / ry) ** 2 <= 1.0)

    def tri_mask(self, pts):
        xs_, ys_ = [p[0] for p in pts], [p[1] for p in pts]
        bx0, by0 = max(self.x0, int(min(xs_))), max(self.y0, int(min(ys_)))
        bx1, by1 = min(self.x1, int(max(xs_)) + 1), min(self.y1, int(max(ys_)) + 1)
        if bx1 <= bx0 or by1 <= by0:
            return None
        ys, xs = np.mgrid[by0:by1, bx0:bx1]
        px, py = xs + 0.5, ys + 0.5
        (ax, ay), (bx, by), (cx, cy) = pts

        def side(x1, y1, x2, y2):
            return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)
        d1, d2, d3 = side(ax, ay, bx, by), side(bx, by, cx, cy), side(cx, cy, ax, ay)
        neg = (d1 < 0) | (d2 < 0) | (d3 < 0)
        pos = (d1 > 0) | (d2 > 0) | (d3 > 0)
        return (bx0, by0, ~(neg & pos))

    def mask(self, s):
        return self.ell_mask(*s[1]) if s[0] == "ell" else self.tri_mask(s[1])

    # -- scoring -----------------------------------------------------------------
    def inside(self, s):
        """Whole shape must lie inside the painting region (no spill onto the wall)."""
        if s[0] == "ell":
            cx, cy, rx, ry, ang = s[1]
            ca, sa = abs(math.cos(ang)), abs(math.sin(ang))
            hw, hh = math.hypot(rx * ca, ry * sa), math.hypot(rx * sa, ry * ca)
            return (cx - hw >= self.x0 - 0.5 and cx + hw <= self.x1 + 0.5 and
                    cy - hh >= self.y0 - 0.5 and cy + hh <= self.y1 + 0.5)
        return all(self.x0 - 0.5 <= x <= self.x1 + 0.5 and self.y0 - 0.5 <= y <= self.y1 + 0.5 for x, y in s[1])

    def evaluate(self, s, a):
        if self.strict and not self.inside(s):
            return 0.0, None
        m = self.mask(s)
        if m is None:
            return 0.0, None
        bx0, by0, mk = m
        if mk.sum() < 3:
            return 0.0, None
        h, w = mk.shape
        T = self.T[by0:by0 + h, bx0:bx0 + w][mk]
        C = self.C[by0:by0 + h, bx0:bx0 + w][mk]
        col = np.clip(((T - (1 - a) * C) / a).mean(0), 0, 255)
        new = C * (1 - a) + col * a
        delta = ((new - T) ** 2).sum() - ((C - T) ** 2).sum()
        return float(delta), col

    def apply(self, s, a, col):
        bx0, by0, mk = self.mask(s)
        h, w = mk.shape
        sub = self.C[by0:by0 + h, bx0:bx0 + w]
        sub[mk] = sub[mk] * (1 - a) + col * a

    # -- proposals ---------------------------------------------------------------
    def rand_shape(self, kind, scale):
        r = self.rng
        cx, cy = r.uniform(self.x0, self.x1), r.uniform(self.y0, self.y1)
        size = (self.x1 - self.x0) * scale
        if kind == "ell":
            return ("ell", [cx, cy, r.uniform(1.5, size), r.uniform(1.5, size), r.uniform(0, math.pi)])
        pts = [(cx + r.uniform(-size, size), cy + r.uniform(-size, size)) for _ in range(3)]
        return ("tri", pts)

    def mutate(self, s, amt):
        r = self.rng
        if s[0] == "ell":
            cx, cy, rx, ry, ang = s[1]
            k = r.randrange(4)
            if k == 0:
                cx += r.gauss(0, 4 * amt); cy += r.gauss(0, 4 * amt)
            elif k == 1:
                rx = max(1.5, rx + r.gauss(0, 4 * amt))
            elif k == 2:
                ry = max(1.5, ry + r.gauss(0, 4 * amt))
            else:
                ang += r.gauss(0, 0.3 * amt)
            cx = min(max(cx, self.x0), self.x1); cy = min(max(cy, self.y0), self.y1)
            return ("ell", [cx, cy, rx, ry, ang])
        pts = list(s[1])
        i = r.randrange(3)
        x, y = pts[i]
        pts[i] = (min(max(x + r.gauss(0, 5 * amt), self.x0 - 2), self.x1 + 2),
                  min(max(y + r.gauss(0, 5 * amt), self.y0 - 2), self.y1 + 2))
        return ("tri", pts)

    def step(self, kinds, a, scale, n_rand=120, n_climb=220):
        best, bscore, bcol = None, 0.0, None
        for _ in range(n_rand):
            s = self.rand_shape(self.rng.choice(kinds), scale)
            sc, col = self.evaluate(s, a)
            if sc < bscore:
                best, bscore, bcol = s, sc, col
        if best is None:
            return None
        fails = 0
        for _ in range(n_climb):
            s = self.mutate(best, 1.0 if fails < 30 else 0.4)
            sc, col = self.evaluate(s, a)
            if sc < bscore:
                best, bscore, bcol, fails = s, sc, col, 0
            else:
                fails += 1
        self.apply(best, a, bcol)
        return best, bcol


def layout(img, rng):
    """Return (target working image, region in working px, framed info or None)."""
    w, h = img.size
    asp = w / h
    if asp >= 1.25:
        # centre-crop to 16:9, full bleed
        tw = min(w, h * 16 / 9)
        th = tw * 9 / 16
        l, t = (w - tw) / 2, (h - th) / 2
        crop = img.crop((l, t, l + tw, t + th)).resize((CW, CH), Image.LANCZOS)
        return np.asarray(crop.convert("RGB")), (0, 0, CW, CH), None
    # framed on a wall
    ph = 116  # working px (= 464 canvas units)
    pw = int(round(min(ph * asp, CW - 24)))
    ph = int(round(pw / asp)) if pw == CW - 24 else ph
    x0, y0 = (CW - pw) // 2, (CH - ph) // 2
    wall, wall_name = rng.choice(WALLS)
    frame, frame_name = rng.choice(FRAMES)
    wall_rgb = np.array([int(wall[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
    canvas = np.tile(wall_rgb, (CH, CW, 1))
    canvas[y0:y0 + ph, x0:x0 + pw] = np.asarray(img.convert("RGB").resize((pw, ph), Image.LANCZOS))
    return canvas, (x0, y0, x0 + pw, y0 + ph), (wall, wall_name, frame, frame_name)


def fit_painting(path, n=64, kind="mixed", alpha=0.7, seed=0):
    rng = random.Random(seed)
    img = Image.open(path)
    target, region, framed = layout(img, rng)
    f = Fitter(target, region, rng)
    f.strict = framed is not None
    x0, y0, x1, y1 = region
    reg = target[y0:y1, x0:x1].astype(np.float32)
    top, bot = reg[: max(1, (y1 - y0) // 3)].reshape(-1, 3).mean(0), reg[-max(1, (y1 - y0) // 3):].reshape(-1, 3).mean(0)
    # current canvas = background gradient
    f.C = target.astype(np.float32).copy()
    grad = np.linspace(0, 1, y1 - y0)[:, None, None]
    f.C[y0:y1, x0:x1] = top * (1 - grad) + bot * grad
    lines = []
    if framed:
        wall, _, frame, _ = framed
        lines.append(f"bg {wall}")
        b = 3  # frame border, working px
        lines.append(f"rect {(x0 - b) * S} {(y0 - b) * S} {(x1 - x0 + 2 * b) * S} {(y1 - y0 + 2 * b) * S} "
                     f"fill={frame} shadow=24,10,#000000@55")
        lines.append(f"rect {x0 * S} {y0 * S} {(x1 - x0) * S} {(y1 - y0) * S} fill=lin(90,{hexc(top)},{hexc(bot)})")
    else:
        lines.append(f"bg lin(90,{hexc(top)},{hexc(bot)})")
    kinds = {"ell": ["ell"], "tri": ["tri"], "mixed": ["ell", "tri"]}[kind]
    A = int(round(alpha * 100))
    for i in range(n):
        scale = 0.45 * (1 - i / n) + 0.08   # big shapes first, details later
        res = f.step(kinds, alpha, scale)
        if res is None:
            continue
        s, col = res
        c = hexc(col) + (f"@{A}" if A < 100 else "")
        if s[0] == "ell":
            cx, cy, rx, ry, ang = s[1]
            deg = int(round(math.degrees(ang))) % 180
            line = f"ell {cx * S:.0f} {cy * S:.0f} {rx * S:.0f} {ry * S:.0f} fill={c}"
            if deg and abs(rx - ry) > 0.5:
                line += f" rot={deg}"
        else:
            pts = " ".join(f"{x * S:.0f},{y * S:.0f}" for x, y in s[1])
            line = f"poly {pts} fill={c}"
        lines.append(line)
    err = float(((f.C[y0:y1, x0:x1] - reg) ** 2).mean())
    return "\n".join(lines), framed, err
