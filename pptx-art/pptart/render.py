"""Render .pptx files to PNG with headless LibreOffice (the closest thing to
PowerPoint available on Linux). Multi-slide decks go through PDF + pdftoppm."""
import os
import shutil
import subprocess
import tempfile
import glob

PROFILE = os.path.join(tempfile.gettempdir(), f"pptart_lo_profile_{os.getpid()}")


def _soffice(args, cwd=None, timeout=600):
    cmd = ["soffice", f"-env:UserInstallation=file://{PROFILE}", "--headless", "--norestore"] + args
    subprocess.run(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout, check=False)


def render_pngs(pptx_paths, out_dir, width=960):
    """First slide of each pptx -> out_dir/<stem>.png. Returns list of paths (None on failure)."""
    os.makedirs(out_dir, exist_ok=True)
    filt = ('png:impress_png_Export:{"PixelWidth":{"type":"long","value":"%d"},'
            '"PixelHeight":{"type":"long","value":"%d"}}' % (width, width * 9 // 16))
    for i in range(0, len(pptx_paths), 200):
        _soffice(["--convert-to", filt, "--outdir", out_dir] + list(pptx_paths[i:i + 200]))
    outs = []
    for p in pptx_paths:
        o = os.path.join(out_dir, os.path.splitext(os.path.basename(p))[0] + ".png")
        outs.append(o if os.path.exists(o) else None)
    return outs


def render_deck(pptx_path, out_dir, width=1920):
    """Every slide -> out_dir/frame-XXXX.png (via PDF)."""
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        _soffice(["--convert-to", "pdf", "--outdir", td, pptx_path])
        pdf = os.path.join(td, os.path.splitext(os.path.basename(pptx_path))[0] + ".pdf")
        subprocess.run(["pdftoppm", "-png", "-scale-to-x", str(width), "-scale-to-y", "-1",
                        pdf, os.path.join(out_dir, "frame")], check=True)
    return sorted(glob.glob(os.path.join(out_dir, "frame-*.png")))
