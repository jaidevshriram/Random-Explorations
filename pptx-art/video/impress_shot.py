"""Screenshot a .pptx open in LibreOffice Impress (proof it is a real, editable deck).

python video/impress_shot.py art.pptx shot.png
Needs Xvfb, ImageMagick `import` and LibreOffice.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time


def shot(pptx, out, display=":98", wait=25):
    num = display.lstrip(":")
    for stale in (f"/tmp/.X{num}-lock", f"/tmp/.X11-unix/X{num}"):
        if os.path.exists(stale):
            os.remove(stale)
    prof = tempfile.mkdtemp(prefix="impress_prof_")
    env = dict(os.environ, DISPLAY=display)
    xvfb = subprocess.Popen(["Xvfb", display, "-screen", "0", "1920x1080x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    office = None
    try:
        for _ in range(100):
            if os.path.exists(f"/tmp/.X11-unix/X{num}"):
                break
            time.sleep(0.1)
        time.sleep(1)
        office = subprocess.Popen(["soffice", f"-env:UserInstallation=file://{prof}", "--nologo", "--norestore",
                                   "--impress", os.path.abspath(pptx)], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(wait)
        subprocess.run(["import", "-window", "root", out], env=env, check=True)
    finally:
        if office:
            subprocess.run(["pkill", "-f", prof])
        xvfb.terminate()
        shutil.rmtree(prof, ignore_errors=True)
    return out


if __name__ == "__main__":
    print(shot(sys.argv[1], sys.argv[2]))
