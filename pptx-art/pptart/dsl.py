"""PPTArt DSL -> native PowerPoint (.pptx) compiler.

The model writes one shape per line, back to front, on a 960 x 540 canvas.
One unit is exactly one point (12700 EMU), so the canvas is a 13.333 x 7.5 in
16:9 slide. Every line becomes a native, editable PowerPoint shape: preset
geometry (ellipse, star5, moon, cloud, ...) or a freeform (custGeom), with
solid or gradient fills, transparency, outlines, rotation, glow, soft edges
and shadows.

Grammar (one statement per line, '#' at line start is a comment):

  bg FILL                                  slide background
  rect X Y W H [attrs]                     axis-aligned box shapes ...
  ell CX CY RX RY [attrs]                  ellipse by centre + radii
  poly X,Y X,Y X,Y ... [attrs]             closed freeform polygon
  path M x y L x y C x y x y x y Q x y x y Z ... [attrs]   freeform (absolute)
  line X1 Y1 X2 Y2 [attrs]                 stroke-only segment
  <preset> X Y W H [attrs]                 PowerPoint preset shapes (see PRESETS)
  text X Y W H "words" [size=N color=#c font=Name bold align=l|c|r]
  group X Y S [flip=h]                     start a group: the following lines use a local
  ...                                      frame placed at (X, Y), scaled by S, optionally
  end                                      mirrored; becomes a PowerPoint group (grpSp)

  attrs:  fill=FILL  stroke=COLOR,WIDTH  rot=DEG  flip=h|v|hv  adj=A[,B,C]
          glow=RAD,COLOR  soft=RAD  shadow=BLUR,DIST,COLOR
  FILL :  COLOR | none | lin(ANGLE,STOP,STOP,...) | rad(STOP,STOP,...)
  STOP :  COLOR or COLOR:POS (pos 0-100); radial stops run centre -> edge
  COLOR:  #rrggbb or #rrggbb@OPACITY (opacity 0-100)
"""
from __future__ import annotations

import re
import zipfile
import io
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

EMU = 12700  # 1 canvas unit = 1 pt
W, H = 960, 540

# DSL name -> (OOXML prstGeom name, [(adj guide name, scale from DSL value)])
PRESETS = {
    "rrect": ("roundRect", [("adj", 1000)]),          # corner % of short side (0-50)
    "tri": ("triangle", [("adj", 1000)]),             # apex position % (0-100)
    "rtri": ("rtTriangle", []),
    "diamond": ("diamond", []),
    "pent": ("pentagon", []),
    "hex": ("hexagon", [("adj", 1000)]),
    "oct": ("octagon", [("adj", 1000)]),
    "star4": ("star4", [("adj", 1000)]),              # inner radius % (0-50)
    "star5": ("star5", [("adj", 1000)]),
    "star6": ("star6", [("adj", 1000)]),
    "star8": ("star8", [("adj", 1000)]),
    "star12": ("star12", [("adj", 1000)]),
    "heart": ("heart", []),
    "moon": ("moon", [("adj", 1000)]),                # thickness % (0-87)
    "cloud": ("cloud", []),
    "sun": ("sun", [("adj", 1000)]),
    "donut": ("donut", [("adj", 1000)]),              # ring thickness % (0-50)
    "tear": ("teardrop", [("adj", 1000)]),
    "bolt": ("lightningBolt", []),
    "wave": ("wave", [("adj1", 1000), ("adj2", 1000)]),
    "pie": ("pie", [("adj1", 60000), ("adj2", 60000)]),      # start, end angle deg
    "chord": ("chord", [("adj1", 60000), ("adj2", 60000)]),
    "blkarc": ("blockArc", [("adj1", 60000), ("adj2", 60000), ("adj3", 1000)]),
    "plus": ("plus", [("adj", 1000)]),
    "para": ("parallelogram", [("adj", 1000)]),
    "trap": ("trapezoid", [("adj", 1000)]),
    "can": ("can", [("adj", 1000)]),
    "cube": ("cube", [("adj", 1000)]),
    "chevron": ("chevron", [("adj", 1000)]),
    "arch": ("flowChartDelay", []),
}
BOX_SHAPES = {"rect"} | set(PRESETS)

COLOR_RE = re.compile(r"^#([0-9a-fA-F]{6})(?:@(\d{1,3}(?:\.\d+)?))?$")
NUM = r"-?\d+(?:\.\d+)?"


class DSLError(ValueError):
    pass


@dataclass
class Shape:
    kind: str
    geom: list
    attrs: dict = field(default_factory=dict)
    text: str | None = None
    src: str = ""


# ---------------------------------------------------------------- parsing
def parse_color(s):
    m = COLOR_RE.match(s.strip())
    if not m:
        raise DSLError(f"bad color {s!r}")
    a = float(m.group(2)) if m.group(2) is not None else 100.0
    return m.group(1).upper(), max(0.0, min(100.0, a))


def split_args(s):
    """Split 'a,b(c,d),e' on top-level commas."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def parse_fill(s):
    s = s.strip()
    if s == "none":
        return ("none",)
    if s.startswith("#"):
        return ("solid", parse_color(s))
    m = re.match(r"^(lin|rad)\((.*)\)$", s)
    if not m:
        raise DSLError(f"bad fill {s!r}")
    kind, body = m.group(1), split_args(m.group(2))
    ang = 0.0
    if kind == "lin":
        ang = float(body[0])
        body = body[1:]
    if len(body) < 2:
        raise DSLError("gradient needs >= 2 stops")
    stops = []
    for i, st in enumerate(body):
        if ":" in st:
            c, p = st.rsplit(":", 1)
            pos = float(p)
        else:
            c, pos = st, 100.0 * i / (len(body) - 1)
        stops.append((parse_color(c), max(0.0, min(100.0, pos))))
    return (kind, ang, stops)


def parse_line(line):
    line = line.strip()
    if not line or line.startswith("#") or line.startswith("//"):
        return None
    text = None
    if '"' in line:
        m = re.search(r'"([^"]*)"', line)
        if not m:
            raise DSLError("unterminated text")
        text = m.group(1)
        line = line[: m.start()] + " " + line[m.end():]
    toks = line.split()
    kind = toks[0]
    if kind == "end":
        if len(toks) != 1:
            raise DSLError("end takes no arguments")
        return Shape("end", [], src=line)
    if kind == "group":
        nums = [t for t in toks[1:] if "=" not in t]
        kv = dict(t.split("=", 1) for t in toks[1:] if "=" in t)
        if len(nums) != 3 or set(kv) - {"flip"} or kv.get("flip", "h") != "h":
            raise DSLError("group needs X Y S [flip=h]")
        x, y, sc = (float(v) for v in nums)
        if not 0 < sc <= 20:
            raise DSLError("group scale must be in (0, 20]")
        return Shape("group", [x, y, sc], {"flip": kv.get("flip")}, src=line)
    # split attrs (k=v or bare flags like 'bold') from geometry
    attrs, geom_toks = {}, []
    for t in toks[1:]:
        if "=" in t:
            k, v = t.split("=", 1)
            attrs[k] = v
        elif kind == "text" and t in ("bold", "italic"):
            attrs[t] = True
        else:
            geom_toks.append(t)
    if kind == "bg":
        if not geom_toks:
            raise DSLError("bg needs fill")
        return Shape("bg", [], {"fill": parse_fill(" ".join(geom_toks))}, src=line)
    if kind in BOX_SHAPES or kind in ("ell", "line", "text"):
        nums = [float(x) for x in geom_toks]
        need = 4
        if len(nums) != need:
            raise DSLError(f"{kind} needs {need} numbers, got {len(nums)}")
        geom = nums
    elif kind == "poly":
        pts = []
        for t in geom_toks:
            xy = t.split(",")
            if len(xy) != 2:
                raise DSLError(f"bad point {t!r}")
            pts.append((float(xy[0]), float(xy[1])))
        if len(pts) < 3:
            raise DSLError("poly needs >= 3 points")
        geom = pts
    elif kind == "path":
        geom = parse_path(" ".join(geom_toks))
    else:
        raise DSLError(f"unknown shape {kind!r}")
    pa = {}
    for k, v in attrs.items():
        if k == "fill":
            pa["fill"] = parse_fill(v)
        elif k == "stroke":
            parts = v.split(",")
            pa["stroke"] = (parse_color(parts[0]), min(abs(float(parts[1])), 200.0) if len(parts) > 1 else 1.0)
        elif k == "rot":
            pa["rot"] = float(v)
        elif k == "flip":
            if v not in ("h", "v", "hv", "vh"):
                raise DSLError("bad flip")
            pa["flip"] = v
        elif k == "adj":
            pa["adj"] = [float(x) for x in v.split(",")]
        elif k == "glow":
            r, c = v.split(",", 1)
            pa["glow"] = (min(abs(float(r)), 300.0), parse_color(c))
        elif k == "soft":
            pa["soft"] = min(abs(float(v)), 300.0)
        elif k == "shadow":
            b, d, c = v.split(",", 2)
            pa["shadow"] = (min(abs(float(b)), 300.0), min(abs(float(d)), 300.0), parse_color(c))
        elif k == "size":
            pa["size"] = max(1.0, min(abs(float(v)), 400.0))
        elif k == "color":
            pa["color"] = parse_color(v)
        elif k == "font":
            pa["font"] = v.replace("_", " ")
        elif k == "align":
            pa["align"] = v
        elif k in ("bold", "italic"):
            pa[k] = True
        else:
            raise DSLError(f"unknown attr {k!r}")
    if kind == "text" and text is None:
        raise DSLError("text needs a quoted string")
    return Shape(kind, geom, pa, text, src=line)


PATH_TOK = re.compile(r"[MLCQZmlcqz]|" + NUM)


def parse_path(d):
    toks = PATH_TOK.findall(d)
    if not toks:
        raise DSLError("empty path")
    segs, i, cmd = [], 0, None
    nargs = {"M": 2, "L": 2, "C": 6, "Q": 4, "Z": 0}
    while i < len(toks):
        t = toks[i]
        if t.upper() in nargs and not re.match(NUM, t):
            cmd = t.upper()
            i += 1
            if cmd == "Z":
                segs.append(("Z", []))
                continue
        elif cmd is None:
            raise DSLError("path must start with M")
        n = nargs[cmd]
        if n == 0:
            raise DSLError("numbers after Z")
        args = toks[i:i + n]
        if len(args) < n:
            raise DSLError("truncated path")
        segs.append((cmd, [float(a) for a in args]))
        i += n
        if cmd == "M":
            cmd = "L"  # implicit lineto after moveto, as in SVG
    if not segs or segs[0][0] != "M":
        raise DSLError("path must start with M")
    return segs


def _scale_attrs(a, sc, mirror):
    a = dict(a)
    if "stroke" in a:
        a["stroke"] = (a["stroke"][0], min(a["stroke"][1] * sc, 200.0))
    if "glow" in a:
        a["glow"] = (min(a["glow"][0] * sc, 300.0), a["glow"][1])
    if "soft" in a:
        a["soft"] = min(a["soft"] * sc, 300.0)
    if "shadow" in a:
        b, d, c = a["shadow"]
        a["shadow"] = (min(b * sc, 300.0), min(d * sc, 300.0), c)
    if "size" in a:
        a["size"] = max(1.0, min(a["size"] * sc, 400.0))
    if mirror:
        if a.get("rot"):
            a["rot"] = -a["rot"]
        f = a.get("flip") or ""
        a["flip"] = (f.replace("h", "") if "h" in f else "h" + f) or None
        if not a["flip"]:
            del a["flip"]
    return a


def apply_group(s: Shape, g: Shape, gid: int) -> Shape:
    """Map a shape written in a group's local frame to slide coordinates."""
    gx, gy, sc = g.geom
    m = -1.0 if g.attrs.get("flip") == "h" else 1.0

    def P(u, v):
        return gx + m * sc * u, gy + sc * v

    k = s.kind
    if k in BOX_SHAPES or k == "text":
        x, y, w, h = s.geom
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        cx, cy = P(x + w / 2, y + h / 2)
        geom = [cx - w * sc / 2, cy - h * sc / 2, w * sc, h * sc]
    elif k == "ell":
        cx, cy = P(s.geom[0], s.geom[1])
        geom = [cx, cy, s.geom[2] * sc, s.geom[3] * sc]
    elif k == "line":
        geom = [*P(s.geom[0], s.geom[1]), *P(s.geom[2], s.geom[3])]
    elif k == "poly":
        geom = [P(u, v) for u, v in s.geom]
    elif k == "path":
        geom = []
        for cmd, args in s.geom:
            out = []
            for i in range(0, len(args), 2):
                out += list(P(args[i], args[i + 1]))
            geom.append((cmd, out))
    else:
        raise DSLError(f"{k} not allowed in a group")
    mirror = m < 0 and k not in ("ell", "rect", "text", "line", "poly", "path")
    a = _scale_attrs(s.attrs, sc, mirror)
    if m < 0 and k == "ell" and a.get("rot"):
        a["rot"] = -a["rot"]
    a["_grp"] = gid
    return Shape(k, geom, a, s.text, src=s.src)


def parse(src, strict=False):
    """Return (shapes, errors). Invalid lines are skipped unless strict.
    Shapes inside group ... end come back in slide coordinates, tagged attrs['_grp']."""
    shapes, errors = [], []
    group, gid = None, 0
    for ln, line in enumerate(src.splitlines(), 1):
        try:
            s = parse_line(line)
            if s is None:
                continue
            if s.kind == "group":
                if group is not None:
                    raise DSLError("nested group")
                group, gid = s, gid + 1
            elif s.kind == "end":
                if group is None:
                    raise DSLError("end without group")
                group = None
            elif group is not None:
                if s.kind == "bg":
                    raise DSLError("bg inside group")
                shapes.append(apply_group(s, group, gid))
            else:
                shapes.append(s)
        except (DSLError, ValueError, IndexError) as e:
            if strict:
                raise DSLError(f"line {ln}: {e}: {line!r}")
            errors.append((ln, str(e), line))
    return shapes, errors


# ---------------------------------------------------------------- XML emit
def e(v):
    return str(int(round(v * EMU)))


def clr_xml(c):
    hexv, a = c
    if a >= 100:
        return f'<a:srgbClr val="{hexv}"/>'
    return f'<a:srgbClr val="{hexv}"><a:alpha val="{int(round(a * 1000))}"/></a:srgbClr>'


def fill_xml(f):
    if f is None or f[0] == "none":
        return "<a:noFill/>"
    if f[0] == "solid":
        return f"<a:solidFill>{clr_xml(f[1])}</a:solidFill>"
    kind, ang, stops = f
    gs = "".join(f'<a:gs pos="{int(round(p * 1000))}">{clr_xml(c)}</a:gs>' for c, p in stops)
    if kind == "lin":
        tail = f'<a:lin ang="{int(round((ang % 360) * 60000))}" scaled="0"/>'
    else:
        tail = '<a:path path="circle"><a:fillToRect l="50000" t="50000" r="50000" b="50000"/></a:path>'
    return f'<a:gradFill rotWithShape="1"><a:gsLst>{gs}</a:gsLst>{tail}</a:gradFill>'


def ln_xml(stroke):
    if not stroke:
        return "<a:ln><a:noFill/></a:ln>"
    c, w = stroke
    return (f'<a:ln w="{e(w)}" cap="rnd"><a:solidFill>{clr_xml(c)}</a:solidFill>'
            f'<a:round/></a:ln>')


def effects_xml(a):
    parts = []
    if "glow" in a:
        r, c = a["glow"]
        parts.append(f'<a:glow rad="{e(r)}">{clr_xml(c)}</a:glow>')
    if "shadow" in a:
        b, d, c = a["shadow"]
        parts.append(f'<a:outerShdw blurRad="{e(b)}" dist="{e(d)}" dir="5400000" algn="t" '
                     f'rotWithShape="0">{clr_xml(c)}</a:outerShdw>')
    if "soft" in a:
        parts.append(f'<a:softEdge rad="{e(a["soft"])}"/>')
    return f"<a:effectLst>{''.join(parts)}</a:effectLst>" if parts else ""


def xfrm_xml(x, y, w, h, a):
    rot = a.get("rot", 0.0)
    flip = a.get("flip", "")
    attrs = ""
    if rot:
        attrs += f' rot="{int(round((rot % 360) * 60000))}"'
    if "h" in flip:
        attrs += ' flipH="1"'
    if "v" in flip:
        attrs += ' flipV="1"'
    w, h = max(w, 0.05), max(h, 0.05)
    return (f'<a:xfrm{attrs}><a:off x="{e(x)}" y="{e(y)}"/>'
            f'<a:ext cx="{e(w)}" cy="{e(h)}"/></a:xfrm>')


def prst_xml(kind, a):
    name, adjs = PRESETS.get(kind, ("rect", [])) if kind != "rect" else ("rect", [])
    if kind == "ell":
        name, adjs = "ellipse", []
    gds = ""
    for (gname, scale), v in zip(adjs, a.get("adj", [])):
        gds += f'<a:gd name="{gname}" fmla="val {int(round(v * scale))}"/>'
    return f'<a:prstGeom prst="{name}"><a:avLst>{gds}</a:avLst></a:prstGeom>'


def segs_bbox(segs):
    xs, ys = [], []
    for _, args in segs:
        xs += args[0::2]
        ys += args[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def custgeom_xml(segs, x0, y0, w, h, closed_default):
    def pt(px, py):
        return f'<a:pt x="{e(px - x0)}" y="{e(py - y0)}"/>'
    body = ""
    for cmd, args in segs:
        if cmd == "M":
            body += f"<a:moveTo>{pt(*args)}</a:moveTo>"
        elif cmd == "L":
            body += f"<a:lnTo>{pt(*args)}</a:lnTo>"
        elif cmd == "C":
            body += f"<a:cubicBezTo>{pt(*args[0:2])}{pt(*args[2:4])}{pt(*args[4:6])}</a:cubicBezTo>"
        elif cmd == "Q":
            body += f"<a:quadBezTo>{pt(*args[0:2])}{pt(*args[2:4])}</a:quadBezTo>"
        elif cmd == "Z":
            body += "<a:close/>"
    if closed_default and not body.endswith("<a:close/>"):
        body += "<a:close/>"
    return ('<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
            '<a:rect l="0" t="0" r="r" b="b"/>'
            f'<a:pathLst><a:path w="{e(max(w, 0.05))}" h="{e(max(h, 0.05))}">{body}</a:path></a:pathLst>'
            '</a:custGeom>')


def text_body_xml(s):
    a = s.attrs
    size = int(round(a.get("size", 32) * 100))
    algn = {"l": "l", "c": "ctr", "r": "r"}.get(a.get("align", "c"), "ctr")
    col = clr_xml(a.get("color", ("FFFFFF", 100.0)))
    font = escape(a.get("font", "Inter"), {'"': "&quot;"})
    b = ' b="1"' if a.get("bold") else ""
    it = ' i="1"' if a.get("italic") else ""
    return ('<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="ctr">'
            '<a:noAutofit/></a:bodyPr><a:lstStyle/>'
            f'<a:p><a:pPr algn="{algn}"/><a:r><a:rPr lang="en-US" sz="{size}"{b}{it} dirty="0">'
            f'<a:solidFill>{col}</a:solidFill><a:latin typeface="{font}"/></a:rPr>'
            f'<a:t>{escape(s.text)}</a:t></a:r></a:p></p:txBody>')


def shape_xml(s: Shape, sid: int):
    a, k = s.attrs, s.kind
    fill = a.get("fill", ("solid", ("FFFFFF", 100.0)))
    if k in BOX_SHAPES or k == "text":
        x, y, w, h = s.geom
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        geo = prst_xml(k, a)
        xf = xfrm_xml(x, y, w, h, a)
    elif k == "ell":
        cx, cy, rx, ry = s.geom
        rx, ry = abs(rx), abs(ry)
        geo = prst_xml("ell", a)
        xf = xfrm_xml(cx - rx, cy - ry, 2 * rx, 2 * ry, a)
    elif k in ("poly", "path", "line"):
        if k == "poly":
            segs = [("M", list(s.geom[0]))] + [("L", list(p)) for p in s.geom[1:]] + [("Z", [])]
        elif k == "line":
            x1, y1, x2, y2 = s.geom
            segs = [("M", [x1, y1]), ("L", [x2, y2])]
            if "fill" not in a:
                fill = ("none",)
        else:
            segs = s.geom
        x0, y0, x1, y1 = segs_bbox(segs)
        geo = custgeom_xml(segs, x0, y0, x1 - x0, y1 - y0, closed_default=False)
        xf = xfrm_xml(x0, y0, x1 - x0, y1 - y0, a)
    else:
        raise DSLError(k)
    if k == "text":
        fill = a.get("fill", ("none",))
    stroke = a.get("stroke")
    if k == "line" and not stroke:
        stroke = (("FFFFFF", 100.0), 2.0)
    name = {"ell": "Oval", "poly": "Freeform", "path": "Freeform", "line": "Line",
            "text": "TextBox"}.get(k, PRESETS.get(k, ("Rectangle",))[0])
    tx = 'txBox="1"' if k == "text" else ""
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name} {sid}"/><p:cNvSpPr {tx}/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr>{xf}{geo}{fill_xml(fill)}{ln_xml(stroke)}{effects_xml(a)}</p:spPr>'
            + (text_body_xml(s) if k == "text" else "") + "</p:sp>")


# ---------------------------------------------------------------- package
NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')


def shape_bbox(s: Shape):
    k = s.kind
    if k == "ell":
        cx, cy, rx, ry = s.geom
        return cx - abs(rx), cy - abs(ry), cx + abs(rx), cy + abs(ry)
    if k == "poly":
        return segs_bbox([("M", list(p)) for p in s.geom])
    if k == "path":
        return segs_bbox(s.geom)
    if k == "line":
        x1, y1, x2, y2 = s.geom
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
    x, y, w, h = s.geom
    return min(x, x + w), min(y, y + h), max(x, x + w), max(y, y + h)


def group_xml(members, sid):
    boxes = [shape_bbox(m) for m in members]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    off = f'<a:off x="{e(x0)}" y="{e(y0)}"/>'
    ext = f'<a:ext cx="{max(1, int(e(x1 - x0)))}" cy="{max(1, int(e(y1 - y0)))}"/>'
    kids = "".join(shape_xml(m, sid + 1 + i) for i, m in enumerate(members))
    return (f'<p:grpSp><p:nvGrpSpPr><p:cNvPr id="{sid}" name="Group {sid}"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            f'<p:grpSpPr><a:xfrm>{off}{ext}{off.replace("a:off", "a:chOff")}{ext.replace("a:ext", "a:chExt")}'
            f'</a:xfrm></p:grpSpPr>{kids}</p:grpSp>')


def slide_xml(shapes):
    bg = ""
    body, sid = [], 2
    items = []  # shape or list of grouped shapes
    for s in shapes:
        if s.kind == "bg":
            bg = f'<p:bg><p:bgPr>{fill_xml(s.attrs["fill"])}<a:effectLst/></p:bgPr></p:bg>'
            continue
        g = s.attrs.get("_grp")
        if g is not None and items and isinstance(items[-1], list) and items[-1][0].attrs.get("_grp") == g:
            items[-1].append(s)
        else:
            items.append([s] if g is not None else s)
    for it in items:
        if isinstance(it, list) and len(it) > 1:
            body.append(group_xml(it, sid))
            sid += 1 + len(it)
        else:
            body.append(shape_xml(it[0] if isinstance(it, list) else it, sid))
            sid += 1
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sld {NS}><p:cSld>{bg}'
            '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
            '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/>'
            f'<a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>{"".join(body)}</p:spTree></p:cSld>'
            '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def _template():
    from pptx import Presentation
    from pptx.util import Emu
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(W * EMU), Emu(H * EMU)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


_TEMPLATE = None


def build_pptx(slides_shapes, out_path):
    """Write a .pptx with one slide per shape list."""
    from pptx import Presentation
    global _TEMPLATE
    if _TEMPLATE is None:
        _TEMPLATE = _template()
    prs = Presentation(io.BytesIO(_TEMPLATE))
    blank = prs.slide_layouts[6]
    for _ in slides_shapes:
        prs.slides.add_slide(blank)
    buf = io.BytesIO()
    prs.save(buf)
    # rewrite slide XML parts directly
    zin = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            m = re.match(r"ppt/slides/slide(\d+)\.xml$", item.filename)
            if m:
                data = slide_xml(slides_shapes[int(m.group(1)) - 1]).encode("utf-8")
            zout.writestr(item, data)
    return out_path


def compile_dsl(src, out_path, strict=False):
    shapes, errors = parse(src, strict=strict)
    build_pptx([shapes], out_path)
    return shapes, errors


def compile_buildup(src, out_path, max_frames=None):
    """One slide per prefix of the shape list: slide k shows the first k shapes."""
    shapes, _ = parse(src)
    bgs = [s for s in shapes if s.kind == "bg"]
    rest = [s for s in shapes if s.kind != "bg"]
    n = len(rest)
    ks = list(range(0, n + 1))
    if max_frames and n + 1 > max_frames:
        ks = sorted({round(i * n / (max_frames - 1)) for i in range(max_frames)})
    build_pptx([bgs + rest[:k] for k in ks], out_path)
    return ks
