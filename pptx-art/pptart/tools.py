"""PowerPoint drawing tools for a tool-calling model.

The model draws by calling tools that mirror PowerPoint's own object model,
one step at a time, and reads a short text report after every step:

  set_background(fill)                    Slide.Background.Fill
  add_shape(type, left, top, width, height, ...)   Shapes.AddShape(msoShape..., L, T, W, H)
  add_freeform(path, ...)                 Shapes.BuildFreeform(...).AddNodes(...).ConvertToShape
  add_line(x1, y1, x2, y2, line)          Shapes.AddLine
  add_textbox(left, top, width, height, text, ...)  Shapes.AddTextbox
  begin_group(x, y, scale, flip)          shapes drawn until end_group() form one group, drawn
  end_group()                             around (0,0) and placed with its origin at (x, y):
                                          Shapes.Range(Array(...)).Group, then scale and move it
  move_shape(id, left, top)               Shape.Left / Shape.Top
  delete_shape(id)                        Shape.Delete
  finish()                                done

Formatting arguments (all optional) map to Shape properties: fill -> Fill,
line -> Line.ForeColor/Weight, rotation -> Rotation, flip -> Flip,
adjust -> Adjustments, glow -> Glow.Radius/Color, soft_edge -> SoftEdge.Radius,
shadow -> Shadow.Blur/OffsetX/OffsetY/ForeColor.

Every call gets an id-numbered result ("ok #12", "error: ..."), and each step
ends with warnings about problems visible in the slide state (shapes off the
slide, a shape hiding everything behind it, a group left open).

Internally each call is validated by the PPTArt compiler (pptart.dsl), so the
.pptx written by Session.save() is identical to what the calls describe. The
same calls can be exported as a VBA macro (to_vba) that replays them in
PowerPoint itself.
"""
from __future__ import annotations

import json
import re

from .dsl import (BOX_SHAPES, H, W, DSLError, Shape, apply_group, build_pptx, parse_line, shape_bbox)

# DSL kind <-> PowerPoint shape type name (the name the model uses)
TYPES = {
    "rect": "rectangle", "rrect": "rounded_rectangle", "tri": "triangle", "rtri": "right_triangle",
    "diamond": "diamond", "pent": "pentagon", "hex": "hexagon", "oct": "octagon",
    "star4": "star4", "star5": "star5", "star6": "star6", "star8": "star8", "star12": "star12",
    "heart": "heart", "moon": "moon", "cloud": "cloud", "sun": "sun", "donut": "donut", "tear": "teardrop",
    "bolt": "lightning_bolt", "wave": "wave", "pie": "pie", "chord": "chord", "blkarc": "block_arc",
    "plus": "plus", "para": "parallelogram", "trap": "trapezoid", "can": "can", "cube": "cube",
    "chevron": "chevron", "arch": "flowchart_delay",
}
KIND = {v: k for k, v in TYPES.items()}
KIND["oval"] = "ell"

SYSTEM = """You draw art in Microsoft PowerPoint by calling its drawing tools, step by step. The slide is 960 x 540 points, origin top-left. After each step you get a report: the id of every new shape (#n, numbered in creation order), errors, and warnings. Fix problems you are told about, then continue. Call finish when the picture is complete.

Tools (call several per step inside <tool_call></tool_call> tags):
set_background(fill)
add_shape(type, left, top, width, height, [format])  type: oval, rectangle, rounded_rectangle, triangle, right_triangle, diamond, pentagon, hexagon, octagon, star4, star5, star6, star8, star12, heart, moon, cloud, sun, donut, teardrop, lightning_bolt, wave, pie, chord, block_arc, plus, parallelogram, trapezoid, can, cube, chevron, flowchart_delay
add_freeform(path, [format])  path: "M x y L x y C x y x y x y Q x y x y Z"
add_line(x1, y1, x2, y2, line)
add_textbox(left, top, width, height, text, [size, color, font, bold, align])
begin_group(x, y, scale, [flip]) -> the shapes you add until end_group() form one group; draw them around (0,0), they are scaled by scale, mirrored if flip="h", and (0,0) lands at (x, y)
end_group()
move_shape(id, left, top)  (shapes and groups)
delete_shape(id)
finish()
format: fill ("#rrggbb", "#rrggbb@opacity", "lin(angle,#c1,#c2:pos,...)", "rad(#centre,#edge)", "none"), line ["#c", width], rotation, flip ("h"/"v"), adjust [..], glow [radius, "#c"], soft_edge radius, shadow [blur, distance, "#c"]"""


def _num(v):
    v = round(float(v), 1)
    return int(v) if v == int(v) else v


def _attrs_to_dsl(a):
    out = []
    if "fill" in a:
        out.append(f"fill={a['fill']}")
    if "line" in a:
        c, w = a["line"]
        out.append(f"stroke={c},{w}")
    if "rotation" in a:
        out.append(f"rot={a['rotation']}")
    if "flip" in a:
        out.append(f"flip={a['flip']}")
    if "adjust" in a:
        out.append("adj=" + ",".join(str(x) for x in a["adjust"]))
    if "glow" in a:
        r, c = a["glow"]
        out.append(f"glow={r},{c}")
    if "soft_edge" in a:
        out.append(f"soft={a['soft_edge']}")
    if "shadow" in a:
        b, d, c = a["shadow"]
        out.append(f"shadow={b},{d},{c}")
    return out


FORMAT_KEYS = {"fill", "line", "rotation", "flip", "adjust", "glow", "soft_edge", "shadow"}


def call_to_dsl(name, a):
    """Translate one drawing call to a PPTArt DSL line (raises DSLError on bad arguments)."""
    def need(*ks):
        miss = [k for k in ks if k not in a]
        if miss:
            raise DSLError(f"{name} is missing {', '.join(miss)}")

    def fmt(allowed):
        extra = set(a) - allowed
        if extra:
            raise DSLError(f"{name} has unknown argument {sorted(extra)[0]!r}")
        return _attrs_to_dsl(a)

    if name == "set_background":
        need("fill")
        fmt({"fill"})
        return f"bg {a['fill']}"
    if name == "add_shape":
        need("type", "left", "top", "width", "height")
        t = a["type"]
        if t not in KIND:
            raise DSLError(f"unknown shape type {t!r}")
        rest = fmt({"type", "left", "top", "width", "height"} | FORMAT_KEYS)
        l, tp, w, h = (float(a[k]) for k in ("left", "top", "width", "height"))
        if w <= 0 or h <= 0:
            raise DSLError("width and height must be positive")
        if t == "oval":
            geom = [l + w / 2, tp + h / 2, w / 2, h / 2]
        else:
            geom = [l, tp, w, h]
        return " ".join([KIND[t]] + [str(_num(g)) for g in geom] + rest)
    if name == "add_freeform":
        need("path")
        rest = fmt({"path"} | FORMAT_KEYS)
        return " ".join(["path", str(a["path"])] + rest)
    if name == "add_line":
        need("x1", "y1", "x2", "y2")
        rest = fmt({"x1", "y1", "x2", "y2"} | FORMAT_KEYS)
        return " ".join(["line"] + [str(_num(a[k])) for k in ("x1", "y1", "x2", "y2")] + rest)
    if name == "add_textbox":
        need("left", "top", "width", "height", "text")
        extra = set(a) - {"left", "top", "width", "height", "text", "size", "color", "font", "bold", "align", "rotation"}
        if extra:
            raise DSLError(f"add_textbox has unknown argument {sorted(extra)[0]!r}")
        txt = str(a["text"]).replace('"', "'")
        parts = ["text"] + [str(_num(a[k])) for k in ("left", "top", "width", "height")] + [f'"{txt}"']
        for k in ("size", "color", "font", "align"):
            if k in a:
                parts.append(f"{k}={str(a[k]).replace(' ', '_')}")
        if a.get("bold"):
            parts.append("bold")
        if "rotation" in a:
            parts.append(f"rot={a['rotation']}")
        return " ".join(parts)
    raise DSLError(f"unknown tool {name!r}")


DRAW_TOOLS = {"set_background", "add_shape", "add_freeform", "add_line", "add_textbox"}


def dsl_to_call(s: Shape, line: str):
    """Inverse of call_to_dsl for one parsed DSL line (used to build training data)."""
    toks = line.split()
    attrs = {}
    a = s.attrs
    if "fill" in a or "stroke" in a or True:
        for t in toks[1:]:
            if "=" in t:
                k, v = t.split("=", 1)
                if k == "fill":
                    attrs["fill"] = v
                elif k == "stroke":
                    c, w = v.split(",")[:2]
                    attrs["line"] = [c, _num(w)]
                elif k == "rot":
                    attrs["rotation"] = _num(v)
                elif k == "flip":
                    attrs["flip"] = v
                elif k == "adj":
                    attrs["adjust"] = [_num(x) for x in v.split(",")]
                elif k == "glow":
                    r, c = v.split(",", 1)
                    attrs["glow"] = [_num(r), c]
                elif k == "soft":
                    attrs["soft_edge"] = _num(v)
                elif k == "shadow":
                    b, d, c = v.split(",", 2)
                    attrs["shadow"] = [_num(b), _num(d), c]
    k = s.kind
    if k == "bg":
        return "set_background", {"fill": line.split(None, 1)[1].strip()}
    if k == "ell":
        cx, cy, rx, ry = s.geom
        rx, ry = abs(rx), abs(ry)
        return "add_shape", {"type": "oval", "left": _num(cx - rx), "top": _num(cy - ry),
                             "width": _num(2 * rx), "height": _num(2 * ry), **attrs}
    if k in BOX_SHAPES:
        x, y, w, h = s.geom
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        return "add_shape", {"type": TYPES[k], "left": _num(x), "top": _num(y), "width": _num(w),
                             "height": _num(h), **attrs}
    if k == "poly":
        d = "M " + " L ".join(f"{_num(x)} {_num(y)}" for x, y in s.geom) + " Z"
        return "add_freeform", {"path": d, **attrs}
    if k == "path":
        m = re.match(r"path\s+(.*?)(?:\s+\w+=|$)", line)
        d = m.group(1).strip() if m else ""
        return "add_freeform", {"path": d, **attrs}
    if k == "line":
        x1, y1, x2, y2 = s.geom
        return "add_line", {"x1": _num(x1), "y1": _num(y1), "x2": _num(x2), "y2": _num(y2), **attrs}
    if k == "text":
        x, y, w, h = s.geom
        out = {"left": _num(x), "top": _num(y), "width": _num(w), "height": _num(h), "text": s.text}
        if "size" in a:
            out["size"] = _num(a["size"])
        if "color" in a:
            out["color"] = next(t.split("=", 1)[1] for t in toks if t.startswith("color="))
        if "font" in a:
            out["font"] = a["font"]
        if a.get("bold"):
            out["bold"] = True
        if "align" in a:
            out["align"] = a["align"]
        if "rotation" in attrs:
            out["rotation"] = attrs["rotation"]
        return "add_textbox", out
    raise DSLError(f"cannot convert {k}")


class Session:
    """Executes tool calls, tracks slide state, and writes the result."""

    def __init__(self):
        self.bg = None            # Shape
        self.items = {}           # id -> dict(kind='shape'|'group', ...)
        self.order = []           # z-order of top-level ids
        self.next_id = 1
        self.open = None          # group being drawn: {"place", "args", "members"}
        self.log = []             # (name, args, result) for executed calls
        self.done = False

    # -------------------------------------------------------------- helpers
    def _alive(self, i):
        return i in self.items and not self.items[i].get("deleted")

    def _world_shapes(self, i):
        """Slide-coordinate Shape objects for a top-level item."""
        it = self.items[i]
        if it["kind"] == "shape":
            return [it["shape"]]
        g = it.get("place")
        out = []
        for m in it["members"]:
            s = self.items[m]["shape"]
            out.append(apply_group(s, g, i) if g is not None else Shape(s.kind, s.geom, dict(s.attrs, _grp=i), s.text))
        return out

    def _bbox(self, i):
        bs = [shape_bbox(s) for s in self._world_shapes(i)]
        return min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)

    def shapes(self):
        out = [self.bg] if self.bg is not None else []
        for i in self.order:
            if self._alive(i):
                out += self._world_shapes(i)
        if self.open is not None:   # an unclosed group is drawn as if it had been closed
            out += [apply_group(self.items[m]["shape"], self.open["place"], -1) for m in self.open["members"]]
        return out

    def n_shapes(self):
        return sum(len(self._world_shapes(i)) for i in self.order if self._alive(i))

    # -------------------------------------------------------------- execution
    def call(self, name, args):
        try:
            res = self._call(name, args if isinstance(args, dict) else {})
        except (DSLError, ValueError, TypeError, KeyError, IndexError) as e:
            msg = str(e).strip("'\"") or type(e).__name__
            res = f"error: {msg}"
        self.log.append((name, args, res))
        return res

    def _call(self, name, a):
        if self.done:
            raise DSLError("the drawing is already finished")
        if name in DRAW_TOOLS:
            line = call_to_dsl(name, a)
            s = parse_line(line)
            if name == "set_background":
                self.bg = s
                return "ok background"
            i = self.next_id
            self.next_id += 1
            self.items[i] = {"kind": "shape", "shape": s, "name": name, "args": a}
            if self.open is not None:
                self.open["members"].append(i)
            else:
                self.order.append(i)
            return f"ok #{i}"
        if name == "begin_group":
            if self.open is not None:
                raise DSLError("a group is already open (call end_group first)")
            extra = set(a) - {"x", "y", "scale", "flip"}
            if extra:
                raise DSLError(f"begin_group has unknown argument {sorted(extra)[0]!r}")
            sc = float(a.get("scale", 1))
            if not 0 < sc <= 20:
                raise DSLError("scale must be between 0 and 20")
            flip = a.get("flip")
            if flip not in (None, "h"):
                raise DSLError('flip must be "h"')
            self.open = {"place": Shape("group", [float(a["x"]), float(a["y"]), sc], {"flip": flip}),
                         "args": a, "members": []}
            return "ok group open"
        if name == "end_group":
            if self.open is None:
                raise DSLError("no group is open")
            if not self.open["members"]:
                raise DSLError("the group is empty")
            g, op = self.next_id, self.open
            self.next_id += 1
            self.open = None
            self.items[g] = {"kind": "group", "members": op["members"], "place": op["place"], "place_args": op["args"]}
            self.order.append(g)
            x0, y0, x1, y1 = self._bbox(g)
            m = op["members"]
            return f"ok group #{g} of #{m[0]}-#{m[-1]} spans ({_num(x0)}, {_num(y0)}) to ({_num(x1)}, {_num(y1)})"
        # legacy (round 3): group existing shapes by id range, then place the group
        if name == "group":
            first, last = int(a["first"]), int(a["last"])
            if last <= first:
                raise DSLError("group needs at least two shapes (first < last)")
            ids = list(range(first, last + 1))
            bad = [i for i in ids if not self._alive(i) or self.items[i]["kind"] != "shape" or i not in self.order]
            if bad:
                raise DSLError(f"#{bad[0]} is not an ungrouped shape on the slide")
            pos = self.order.index(first)
            if self.order[pos:pos + len(ids)] != ids:
                raise DSLError("shapes to group must be consecutive")
            g = self.next_id
            self.next_id += 1
            self.items[g] = {"kind": "group", "members": ids, "place": None}
            self.order[pos:pos + len(ids)] = [g]
            return f"ok group #{g} of #{first}-#{last}"
        if name == "place_group":
            g = int(a["id"])
            if not self._alive(g) or self.items[g]["kind"] != "group":
                raise DSLError(f"#{g} is not a group")
            extra = set(a) - {"id", "x", "y", "scale", "flip"}
            if extra:
                raise DSLError(f"place_group has unknown argument {sorted(extra)[0]!r}")
            sc = float(a.get("scale", 1))
            if not 0 < sc <= 20:
                raise DSLError("scale must be between 0 and 20")
            flip = a.get("flip")
            if flip not in (None, "h"):
                raise DSLError('flip must be "h"')
            self.items[g]["place"] = Shape("group", [float(a["x"]), float(a["y"]), sc], {"flip": flip})
            self.items[g]["place_args"] = a
            x0, y0, x1, y1 = self._bbox(g)
            return f"ok #{g} now spans ({_num(x0)}, {_num(y0)}) to ({_num(x1)}, {_num(y1)})"
        if name == "move_shape":
            i = int(a["id"])
            if not self._alive(i) or i not in self.order:
                raise DSLError(f"#{i} is not a shape or group on the slide")
            if self.items[i]["kind"] == "group":
                if self.items[i]["place"] is None:
                    raise DSLError(f"#{i} is not a movable shape")
                x0, y0, _, _ = self._bbox(i)
                dx, dy = float(a["left"]) - x0, float(a["top"]) - y0
                gx, gy, sc = self.items[i]["place"].geom
                self.items[i]["place"] = Shape("group", [gx + dx, gy + dy, sc], dict(self.items[i]["place"].attrs))
                self.items[i]["moved"] = (dx, dy)
                return f"ok #{i} moved"
            s = self.items[i]["shape"]
            x0, y0, _, _ = shape_bbox(s)
            dx, dy = float(a["left"]) - x0, float(a["top"]) - y0
            self.items[i]["shape"] = _translate(s, dx, dy)
            self.items[i]["moved"] = (dx, dy)
            return f"ok #{i} moved"
        if name == "delete_shape":
            i = int(a["id"])
            if not self._alive(i) or (i not in self.order):
                raise DSLError(f"#{i} is not on the slide")
            self.items[i]["deleted"] = True
            return f"ok #{i} deleted"
        if name == "finish":
            self.done = True
            return f"done: {self.n_shapes()} shapes"
        raise DSLError(f"unknown tool {name!r}")

    def warnings(self, new_ids=()):
        """Problems visible in the slide state, reported at the end of a step."""
        out = []
        top = [i for i in self.order if self._alive(i)]
        for i in top:
            x0, y0, x1, y1 = self._bbox(i)
            it = self.items[i]
            if it["kind"] == "group" and it["place"] is None:
                out.append(f"group #{i} has not been placed (call place_group)")
            elif x1 < 0 or y1 < 0 or x0 > W or y0 > H:
                out.append(f"#{i} is entirely off the slide ({_num(x0)}, {_num(y0)}) to ({_num(x1)}, {_num(y1)})")
        if self.open is not None:
            out.append("a group is still open (call end_group)")
        for i in new_ids:
            if i not in top or self.items[i]["kind"] != "shape":
                continue
            behind = top.index(i)
            s = self.items[i]["shape"]
            if behind >= 3 and _covers_slide(s):
                out.append(f"#{i} covers the whole slide and hides the {behind} shapes behind it")
        return out

    def save(self, path):
        build_pptx([self.shapes()], path)
        return path


def _translate(s: Shape, dx, dy):
    k = s.kind
    if k == "ell":
        g = [s.geom[0] + dx, s.geom[1] + dy, s.geom[2], s.geom[3]]
    elif k == "line":
        g = [s.geom[0] + dx, s.geom[1] + dy, s.geom[2] + dx, s.geom[3] + dy]
    elif k == "poly":
        g = [(x + dx, y + dy) for x, y in s.geom]
    elif k == "path":
        g = [(c, [v + (dx if j % 2 == 0 else dy) for j, v in enumerate(args)]) for c, args in s.geom]
    else:
        g = [s.geom[0] + dx, s.geom[1] + dy, s.geom[2], s.geom[3]]
    return Shape(k, g, dict(s.attrs), s.text, s.src)


def _covers_slide(s: Shape):
    if s.kind in ("line", "text"):
        return False
    x0, y0, x1, y1 = shape_bbox(s)
    if x0 > 5 or y0 > 5 or x1 < W - 5 or y1 < H - 5:
        return False
    f = s.attrs.get("fill")
    if f is None or "soft" in s.attrs:
        return False
    # opaque solid or gradient fill: every colour at full opacity
    if f[0] == "solid":
        cols = [f[1]]
    elif f[0] in ("lin", "rad"):
        cols = [c for c, _ in f[2]]
    else:
        return False
    return all(a >= 100 for _, a in cols)


# ------------------------------------------------------------------ chat text
def fmt_call(name, args):
    return "<tool_call>\n" + json.dumps({"name": name, "arguments": args}, separators=(",", ":")) + "\n</tool_call>"


def fmt_results(results, warnings):
    body = [f"<tool_response>\n{r}\n</tool_response>" for r in results]
    if warnings:
        body[-1] = body[-1][: -len("\n</tool_response>")] + "\n" + "\n".join("warning: " + w for w in warnings) + "\n</tool_response>"
    return "\n".join(body)


TOOL_CALL_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


def parse_calls(text):
    """Extract (name, args) pairs from an assistant turn; malformed JSON -> ('<bad>', raw)."""
    out = []
    for m in TOOL_CALL_RE.finditer(text):
        try:
            d = json.loads(m.group(1))
            out.append((d.get("name"), d.get("arguments") or {}))
        except json.JSONDecodeError:
            out.append(("<bad>", m.group(1)))
    return out


def run_turn(sess: Session, text):
    """Execute every tool call in one assistant turn; return the tool-response text."""
    calls = parse_calls(text)
    if not calls:
        return None
    before = set(sess.items)
    res = []
    for name, a in calls:
        if name == "<bad>":
            res.append("error: could not parse the tool call JSON")
            sess.log.append(("<bad>", a, res[-1]))
        else:
            res.append(sess.call(name, a))
    new = [i for i in sess.items if i not in before]
    return fmt_results(res, [] if sess.done else sess.warnings(new))
