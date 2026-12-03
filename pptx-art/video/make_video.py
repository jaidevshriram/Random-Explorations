"""Showcase video: python video/make_video.py video/spec.json video/pptx_art.mp4

Every artwork shown is a real .pptx rendered by LibreOffice. Build-up
animations come from a deck where slide k holds the first k shapes.
Narration (optional) comes from ElevenLabs TTS; each scene lasts at least as
long as its narration.

spec.json:
{
 "scenes": [
   {"type": "title", "title": "...", "subtitle": "...", "say": "..."},
   {"type": "card", "title": "...", "body": ["line", ...], "say": "..."},
   {"type": "build", "prompt": "...", "art": "path.art", "say": "..."},
   {"type": "compare", "prompt": "...", "left": "base.art", "right": "sft.art",
    "left_label": "...", "right_label": "...", "say": "..."},
   {"type": "image", "path": "chart.png", "title": "...", "say": "..."},
   {"type": "grid", "arts": ["a.art", ...], "prompts": [...], "title": "...", "say": "..."},
   {"type": "agent", "transcript": "episode.txt", "prompt": "...", "label": "...", "say": "..."}
 ]
}
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from pptart.dsl import compile_buildup, compile_dsl, parse  # noqa: E402
from pptart.dsl import build_pptx  # noqa: E402
from pptart.render import render_deck, render_pngs  # noqa: E402
from pptart.tools import Session, parse_calls, run_turn  # noqa: E402

PRE_ASSIST = "<|im_start|>assistant\n<think>\n\n</think>\n\n"

W, H, FPS = 1920, 1080, 30
BG = (14, 15, 20)
FG = (236, 237, 242)
DIM = (140, 145, 160)
ACCENT = (255, 140, 66)
CACHE = os.path.join(tempfile.gettempdir(), "pptart_video_cache")
os.makedirs(CACHE, exist_ok=True)


def font(size, bold=False, mono=False):
    cands = (["/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"] if mono else
             ["/usr/share/fonts/opentype/inter/Inter-Bold.otf" if bold else "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for c in cands:
        if os.path.exists(c):
            return ImageFont.truetype(c, size)
    import glob
    hits = glob.glob("/usr/share/fonts/**/JetBrainsMono-Regular.ttf" if mono else "/usr/share/fonts/**/DejaVuSans.ttf",
                     recursive=True)
    return ImageFont.truetype(hits[0], size) if hits else ImageFont.load_default()


F_TITLE, F_SUB, F_BODY = font(84, True), font(40), font(38)
F_PROMPT, F_SMALL, F_CODE = font(40, True), font(28), font(17, mono=True)


def key(*parts):
    return hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:16]


# ------------------------------------------------------------------ assets
def build_frames(art_path, width=1280, max_frames=60):
    """Render the build-up deck once (cached). Returns (frame paths, dsl lines per frame)."""
    dsl = open(art_path).read()
    d = os.path.join(CACHE, "bu_" + key(dsl, width, max_frames))
    ks_path = os.path.join(d, "ks.json")
    if not os.path.exists(ks_path):
        os.makedirs(d, exist_ok=True)
        ks = compile_buildup(dsl, os.path.join(d, "deck.pptx"), max_frames=max_frames)
        render_deck(os.path.join(d, "deck.pptx"), d, width=width)
        json.dump(ks, open(ks_path, "w"))
    ks = json.load(open(ks_path))
    frames = sorted(f for f in os.listdir(d) if f.startswith("frame-"))
    return [os.path.join(d, f) for f in frames], ks, dsl


def still(art_path, width=1280):
    """A rendered PNG of a .art DSL file, a .pptx deck, or a .png (returned as is)."""
    if art_path.endswith(".png"):
        return art_path
    if art_path.endswith(".pptx"):
        d = os.path.join(CACHE, "px_" + key(open(art_path, "rb").read(), width))
        png = os.path.join(d, os.path.splitext(os.path.basename(art_path))[0] + ".png")
        if not os.path.exists(png):
            render_pngs([art_path], d, width=width)
        return png
    dsl = open(art_path).read()
    d = os.path.join(CACHE, "st_" + key(dsl, width))
    png = os.path.join(d, "art.png")
    if not os.path.exists(png):
        os.makedirs(d, exist_ok=True)
        compile_dsl(dsl, os.path.join(d, "art.pptx"))
        render_pngs([os.path.join(d, "art.pptx")], d, width=width)
    return png


def tts(text):
    """ElevenLabs TTS -> mp3 path (cached), or None if unavailable."""
    if not text:
        return None
    out = os.path.join(CACHE, "tts_" + key(text) + ".mp3")
    if os.path.exists(out):
        return out
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.15}})
    r = subprocess.run(["curl", "-s", "-o", out, "-w", "%{http_code}", "-X", "POST",
                        "https://api.elevenlabs.io/v1/text-to-speech/JBFqnCBsd6RMkjVDRZzb?output_format=mp3_44100_128",
                        "-H", "xi-api-key: proxy-injected", "-H", "Content-Type: application/json",
                        "--data-binary", body], capture_output=True, text=True)
    if r.stdout.strip() != "200":
        print("TTS failed:", r.stdout, open(out, "rb").read()[:200] if os.path.exists(out) else "")
        if os.path.exists(out):
            os.remove(out)
        return None
    return out


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def short_call(name, a):
    """One-line, human-readable form of a tool call."""
    if name == "<bad>":
        return "(unparseable call)"
    parts = []
    for k, v in a.items():
        if k == "path":
            v = (v[:22] + "…") if len(v) > 23 else v
        elif isinstance(v, float):
            v = f"{v:g}"
        elif isinstance(v, list):
            v = "[" + ",".join(f"{x:g}" if isinstance(x, float) else str(x) for x in v) + "]"
        parts.append(f"{k}={v}" if k not in ("type", "id", "path") else str(v))
    return f"{name}(" + ", ".join(parts) + ")"


def agent_frames(txt_path, width=1280):
    """Replay a tool-calling transcript. Returns (frame pngs, steps), one frame per step after
    an empty first frame; each step is {"calls": [...], "report": [...]}."""
    text = open(txt_path).read()
    d = os.path.join(CACHE, "ag_" + key(text, width))
    meta = os.path.join(d, "steps.json")
    if not os.path.exists(meta):
        os.makedirs(d, exist_ok=True)
        sess, states, steps = Session(), [[]], []
        for part in text.split(PRE_ASSIST)[1:]:
            turn = part.split("<|im_end|>")[0]
            calls = parse_calls(turn)
            if not calls:
                break
            n0 = len(sess.log)
            report = run_turn(sess, turn)
            res = [r for _, _, r in sess.log[n0:]]
            warns = [l[len("warning: "):] for l in (report or "").splitlines() if l.startswith("warning: ")]
            steps.append({"calls": [[short_call(n, a), str(r)] for (n, a), r in zip(calls, res)], "warnings": warns})
            states.append(sess.shapes())
            if sess.done:
                break
        build_pptx(states, os.path.join(d, "deck.pptx"))
        render_deck(os.path.join(d, "deck.pptx"), d, width=width)
        json.dump(steps, open(meta, "w"))
    frames = sorted(f for f in os.listdir(d) if f.startswith("frame-"))
    return [os.path.join(d, f) for f in frames], json.load(open(meta))


# ------------------------------------------------------------------ drawing
def canvas():
    im = Image.new("RGB", (W, H), BG)
    return im, ImageDraw.Draw(im)


def paste_art(im, art, box, radius=18, shadow=True):
    x, y, w, h = box
    art = art.convert("RGB").resize((w, h), Image.LANCZOS)
    if shadow:
        sh = Image.new("L", (w + 80, h + 80), 0)
        ImageDraw.Draw(sh).rounded_rectangle((40, 50, 40 + w, 50 + h), radius, fill=150)
        sh = sh.filter(ImageFilter.GaussianBlur(22))
        im.paste((0, 0, 0), (x - 40, y - 40), sh)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, h), radius, fill=255)
    im.paste(art, (x, y), mask)


def text_center(d, y, s, f, fill=FG):
    w = d.textlength(s, font=f)
    d.text(((W - w) / 2, y), s, font=f, fill=fill)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ scenes
def scene_title(sc, n):
    for i in range(n):
        im, d = canvas()
        a = ease(i / 20)
        col = tuple(int(BG[k] + (FG[k] - BG[k]) * a) for k in range(3))
        text_center(d, 400, sc["title"], F_TITLE, col)
        sub = sc.get("subtitle", "")
        for j, line in enumerate(textwrap.wrap(sub, 70)):
            text_center(d, 520 + j * 54, line, F_SUB, tuple(int(BG[k] + (DIM[k] - BG[k]) * a) for k in range(3)))
        d.rectangle((W / 2 - 60, 370, W / 2 + 60, 376), fill=ACCENT)
        yield im


def scene_card(sc, n):
    for i in range(n):
        im, d = canvas()
        d.text((160, 170), sc["title"], font=F_TITLE, fill=FG)
        d.rectangle((160, 290, 280, 296), fill=ACCENT)
        y = 360
        for j, line in enumerate(sc.get("body", [])):
            a = ease((i - 8 - j * 10) / 12)
            col = tuple(int(BG[k] + (FG[k] - BG[k]) * a) for k in range(3))
            for wl in textwrap.wrap(line, 70):
                d.text((160 + int((1 - a) * 30), y), wl, font=F_BODY, fill=col)
                y += 54
            y += 22
        yield im


def draw_prompt(d, prompt, frac, y=48):
    shown = prompt[: int(len(prompt) * max(0, min(1, frac)))]
    lines = textwrap.wrap("“" + shown + ("▍" if frac < 1 else "”"), 64)[:2]
    for j, l in enumerate(lines):
        d.text((80, y + j * 50), l, font=F_PROMPT, fill=FG)


def code_panel(im, d, lines, current, box):
    x, y, w, h = box
    d.rounded_rectangle((x, y, x + w, y + h), 14, fill=(22, 24, 31))
    d.text((x + 18, y + 12), "model output (PPTArt DSL)", font=F_SMALL, fill=DIM)
    maxl = (h - 70) // 22
    start = max(0, current - maxl + 2)
    for j, l in enumerate(lines[start:start + maxl]):
        idx = start + j
        if idx >= current:
            break
        col = ACCENT if idx == current - 1 else (170, 176, 190)
        s = l if len(l) <= 40 else l[:39] + "…"
        d.text((x + 18, y + 56 + j * 22), s, font=F_CODE, fill=col)


def scene_build(sc, n):
    frames, ks, dsl = build_frames(sc["art"])
    lines = [l for l in dsl.splitlines() if l.strip()]
    nonbg = [l for l in lines if not l.startswith("bg ")]
    n_bg = len(lines) - len(nonbg)
    t_type, t_build = 26, max(30, min(150, n - 70))
    imgs = {}
    for i in range(n):
        im, d = canvas()
        draw_prompt(d, sc["prompt"], i / t_type)
        fi = 0 if i < t_type else min(len(frames) - 1, int((i - t_type) / t_build * (len(frames) - 1) + 0.999))
        if fi not in imgs:
            imgs[fi] = Image.open(frames[fi])
        paste_art(im, imgs[fi], (80, 190, 1280, 720))
        k = ks[fi]
        code_panel(im, d, lines, n_bg + k, (1400, 190, 440, 720))
        badge = f"{k} native PowerPoint shapes"
        d.text((80, 940), badge, font=F_SMALL, fill=ACCENT if fi == len(frames) - 1 else DIM)
        if sc.get("note"):
            d.text((80, 985), sc["note"], font=F_SMALL, fill=DIM)
        yield im


def scene_compare(sc, n):
    L, R = Image.open(still(sc["left"], 960)), Image.open(still(sc["right"], 960))
    for i in range(n):
        im, d = canvas()
        draw_prompt(d, sc["prompt"], i / 20)
        a = ease((i - 15) / 15)
        paste_art(im, L, (80, 260, 860, 484))
        paste_art(im, R, (980, 260, 860, 484))
        d.text((80, 770), sc.get("left_label", "base model"), font=F_SUB, fill=DIM)
        d.text((980, 770), sc.get("right_label", "fine-tuned"), font=F_SUB, fill=ACCENT)
        if a < 1:  # wipe-in of the right panel
            d.rectangle((980 + int(860 * a), 250, 1860, 760), fill=BG)
        yield im


def scene_image(sc, n):
    img = Image.open(sc["path"]).convert("RGB")
    for i in range(n):
        im, d = canvas()
        if sc.get("title"):
            d.text((80, 50), sc["title"], font=F_PROMPT, fill=FG)
        w, h = img.size
        s = min(1760 / w, 860 / h)
        paste_art(im, img, (int((W - w * s) / 2), 150, int(w * s), int(h * s)), radius=10, shadow=False)
        yield im


def scene_grid(sc, n):
    arts = [Image.open(still(a, 640)) for a in sc["arts"]]
    cols = sc.get("cols", 4)
    caps = sc.get("prompts")
    rows = (len(arts) + cols - 1) // cols
    cap_h = 52 if caps else 0
    gw = min((1760 - (cols - 1) * 20) // cols, int(((880 - (rows - 1) * 20) / rows - cap_h) * 16 / 9))
    gh = gw * 9 // 16
    left = (W - (cols * gw + (cols - 1) * 20)) // 2
    top = 150 + max(0, (880 - rows * (gh + cap_h + 20) + 20) // 2)
    for i in range(n):
        im, d = canvas()
        if sc.get("title"):
            d.text((80, 50), sc["title"], font=F_PROMPT, fill=FG)
        for j, a in enumerate(arts):
            if i < j * 3:
                continue
            r, c = divmod(j, cols)
            x0, y0 = left + c * (gw + 20), top + r * (gh + cap_h + 20)
            paste_art(im, a, (x0, y0, gw, gh), radius=10, shadow=False)
            if caps:
                d.text((x0 + gw // 2, y0 + gh + 10), caps[j], font=F_SMALL, fill=DIM, anchor="ma")
        yield im


SCENES = {"title": scene_title, "card": scene_card, "build": scene_build, "compare": scene_compare,
          "image": scene_image, "grid": scene_grid}
MIN_SECONDS = {"title": 4, "card": 6, "build": 7.5, "compare": 6, "image": 6, "grid": 6}


def tool_panel(im, d, steps, cur, box):
    """Tool calls up to step `cur` (inclusive), newest at the bottom; results coloured."""
    x, y, w, h = box
    d.rounded_rectangle((x, y, x + w, y + h), 14, fill=(22, 24, 31))
    d.text((x + 18, y + 12), "PowerPoint tool calls  →  report", font=F_SMALL, fill=DIM)
    rows = []
    for si, st in enumerate(steps[:cur + 1]):
        rows.append((f"step {si + 1}", DIM if si < cur else FG))
        for c, r in st["calls"]:
            col = (170, 176, 190) if si < cur else ACCENT
            rows.append(("  " + (c if len(c) <= 52 else c[:51] + "…"), col))
            if r.startswith("error"):
                rows.append(("    ✗ " + r[7:][:46], (255, 95, 95)))
            elif c.split("(")[0] in ("group", "place_group", "end_group", "move_shape", "delete_shape", "finish"):
                rows.append(("    ✓ " + r.removeprefix("ok ")[:46], (110, 210, 140)))
        for wn in st["warnings"]:
            rows.append(("    ⚠ " + wn[:46], (255, 200, 60)))
    maxl = (h - 64) // 23
    for j, (t, col) in enumerate(rows[-maxl:]):
        d.text((x + 18, y + 54 + j * 23), t, font=F_CODE, fill=col)


def scene_agent(sc, n):
    frames, steps = agent_frames(sc["transcript"])
    t_type = 26
    per = max(1, (n - t_type - 45)) / max(1, len(steps))
    imgs = {}
    for i in range(n):
        im, d = canvas()
        draw_prompt(d, sc["prompt"], i / t_type)
        cur = -1 if i < t_type else min(len(steps) - 1, int((i - t_type) / per))
        fi = cur + 1
        if fi not in imgs:
            imgs[fi] = Image.open(frames[fi])
        paste_art(im, imgs[fi], (80, 190, 1200, 675))
        if cur >= 0:
            tool_panel(im, d, steps, cur, (1320, 190, 540, 800))
        n_calls = sum(len(s["calls"]) for s in steps[:cur + 1])
        d.text((80, 900), f"step {max(0, cur + 1)} of {len(steps)}  ·  {n_calls} tool calls",
               font=F_SMALL, fill=ACCENT if cur == len(steps) - 1 else DIM)
        if sc.get("label"):
            d.text((80, 945), sc["label"], font=F_SMALL, fill=DIM)
        yield im


SCENES["agent"] = scene_agent
MIN_SECONDS["agent"] = 10


def main():
    spec = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    plan = []
    for sc in spec["scenes"]:
        for k in ("art", "left", "right", "path", "transcript"):
            if k in sc and not os.path.isabs(sc[k]):
                sc[k] = os.path.join(base, sc[k])
        if "arts" in sc:
            sc["arts"] = [a if os.path.isabs(a) else os.path.join(base, a) for a in sc["arts"]]
        audio = tts(sc.get("say"))
        dur = max(MIN_SECONDS[sc["type"]], (duration(audio) + 0.8) if audio else 0, sc.get("min_seconds", 0))
        plan.append((sc, audio, dur))
        print(f"{sc['type']:8s} {dur:5.1f}s  {sc.get('prompt', sc.get('title', ''))[:60]}")
    total = sum(p[2] for p in plan)
    print(f"total {total:.1f}s")
    tmp = tempfile.mkdtemp()
    silent = os.path.join(tmp, "video.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "18", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    for sc, _, dur in plan:
        n = int(round(dur * FPS))
        fade = 8
        last = None
        for i, im in enumerate(SCENES[sc["type"]](sc, n)):
            arr = np.asarray(im, dtype=np.float32)
            a = min(1.0, (i + 1) / fade, (n - i) / fade)
            arr = arr * a + np.array(BG, np.float32) * (1 - a)
            ff.stdin.write(arr.astype(np.uint8).tobytes())
            last = i
        assert last == n - 1, (sc["type"], last, n)
    ff.stdin.close()
    ff.wait()
    # audio track: each scene's narration starts 0.4 s into the scene
    inputs, filt, t = [], [], 0.0
    for sc, audio, dur in plan:
        if audio:
            inputs += ["-i", audio]
            idx = len(inputs) // 2 - 1
            ms = int((t + 0.4) * 1000)
            filt.append(f"[{idx + 1}:a]adelay={ms}|{ms}[a{idx}]")  # input 0 is the silent video
        t += dur
    if filt:
        mix = "".join(f"[a{i}]" for i in range(len(filt)))
        fc = ";".join(filt) + f";{mix}amix=inputs={len(filt)}:normalize=0,apad[aout]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent] + inputs +
                       ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    else:
        os.replace(silent, out)
    print("wrote", out, f"{total:.1f}s")


if __name__ == "__main__":
    main()
