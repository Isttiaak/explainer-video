"""Check that this machine can render: python packages, Bangla shaping (raqm), fonts, ffmpeg.

    python check_setup.py
Prints OK lines, or the exact install command for what is missing.
"""
import os, shutil, subprocess, sys

ok = True


def need(cond, msg, fix):
    global ok
    print(("OK    " if cond else "MISSING ") + msg + ("" if cond else "   ->  " + fix))
    ok &= bool(cond)


for mod, pipname in (("cairo", "pycairo"), ("matplotlib", "matplotlib"), ("PIL", "pillow"), ("numpy", "numpy"),
                     ("fontTools", "fonttools")):
    try:
        __import__(mod); need(True, mod, "")
    except ImportError:
        need(False, mod, "pip install --break-system-packages " + pipname)
try:
    from PIL import features
    need(features.check("raqm"), "Pillow with raqm (Bangla shaping)",
         "pip install --break-system-packages --upgrade pillow   (or apt-get install libraqm0)")
except Exception:
    pass
here = os.path.dirname(os.path.abspath(__file__))
need(os.path.exists(os.path.join(here, "fonts", "NotoSansBengali-Regular.ttf")), "Noto Sans Bengali font",
     "copy NotoSansBengali-Regular.ttf into engine/fonts/")
need(os.path.exists("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), "DejaVu Sans (fallback font)",
     "apt-get install -y fonts-dejavu-core")
need(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg + ffprobe", "apt-get install -y ffmpeg")
if shutil.which("ffmpeg"):
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    need("libx264" in enc, "ffmpeg libx264 encoder", "install an ffmpeg build with libx264")
print("\nREADY" if ok else "\nFix the MISSING lines, then run again.")
sys.exit(0 if ok else 1)
