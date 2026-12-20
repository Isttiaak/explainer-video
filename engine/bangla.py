"""Bangla text for the video: shaped with Noto Sans Bengali (Pillow + raqm); math stays in matplotlib mathtext.

A spec is a list of lines; each line is a list of segments. A plain string is Bangla/English text,
a tuple (M, r"tex") is a math segment:
    [["Loop gain কেন ঠিক ", (M, "1"), " হতে হবে"], ["দ্বিতীয় লাইন"]]
"""
import hashlib, os
import cairo
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "NotoSansBengali-Regular.ttf")
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
TXT = os.path.join(os.getcwd(), "txt")  # the engine points this at the project's cache folder

M = "m"  # segment tag for math


def _math(tex, size_pt, color):
    """Math segment as a PIL image plus its baseline row."""
    os.makedirs(TXT, exist_ok=True)
    fn = os.path.join(TXT, "bm_" + hashlib.md5(repr((tex, size_pt, color)).encode()).hexdigest() + ".png")
    if not os.path.exists(fn):
        fig = plt.figure(figsize=(16, 2.4), dpi=100)
        fig.text(0.005, 0.5, "$" + tex + "$", fontsize=size_pt, color=color, va="baseline")
        fig.savefig(fn, dpi=100, transparent=True)
        plt.close(fig)
    im = Image.open(fn).convert("RGBA")
    base = int(round(im.height * 0.5))
    x0, y0, x1, y1 = im.getbbox()
    return im.crop((x0, y0, x1 + 2, y1)), base - y0


_CMAP = None


def _covered(ch):
    global _CMAP
    if _CMAP is None:
        from fontTools.ttLib import TTFont
        _CMAP = set(TTFont(FONT).getBestCmap())
    return ch == " " or ord(ch) in _CMAP


def _bn(text, px, color):
    """Bangla run(s); characters the Bangla font lacks (ASCII punctuation, Latin) fall back to DejaVu Sans."""
    runs = []
    for ch in text:
        cov = _covered(ch)
        if runs and runs[-1][0] == cov:
            runs[-1][1] += ch
        else:
            runs.append([cov, ch])
    fb = ImageFont.truetype(FONT, px, layout_engine=ImageFont.Layout.RAQM)
    ff = ImageFont.truetype(FALLBACK, int(px * 0.9))
    asc = max(fb.getmetrics()[0], ff.getmetrics()[0]); desc = max(fb.getmetrics()[1], ff.getmetrics()[1])
    pieces = []
    for cov, s in runs:
        f = fb if cov else ff
        pieces.append((f, s, int(round(f.getlength(s)))))
    W = sum(w for _, _, w in pieces) + 6
    im = Image.new("RGBA", (max(W, 2), asc + desc + 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 2
    for f, s, w in pieces:
        d.text((x, 3 + asc), s, font=f, fill=color, anchor="ls")
        x += w
    return im, 3 + asc


def compose(spec, px=34, math_pt=27, color="#ecedf0", line_gap=0.42):
    """Render a spec to a cached PNG and return it as a cairo surface."""
    os.makedirs(TXT, exist_ok=True)
    key = repr((spec, px, math_pt, color, line_gap))
    fn = os.path.join(TXT, "bn_" + hashlib.md5(key.encode()).hexdigest() + ".png")
    if not os.path.exists(fn):
        lines = []
        for line in spec:
            segs = []
            for seg in line:
                if isinstance(seg, tuple):
                    segs.append(_math(seg[1], math_pt, color))
                else:
                    segs.append(_bn(seg, px, color))
            base = max(b for _, b in segs)
            below = max(im.height - b for im, b in segs)
            W = sum(im.width for im, _ in segs)
            L = Image.new("RGBA", (W, base + below), (0, 0, 0, 0))
            x = 0
            for im, b in segs:
                L.alpha_composite(im, (x, base - b)); x += im.width
            lines.append(L)
        gap = int(px * line_gap)
        W = max(l.width for l in lines); H = sum(l.height for l in lines) + gap * (len(lines) - 1)
        out = Image.new("RGBA", (W + 8, H + 8), (0, 0, 0, 0))
        y = 4
        for l in lines:
            out.alpha_composite(l, (4, y)); y += l.height + gap
        out.save(fn)
    return cairo.ImageSurface.create_from_png(fn)
