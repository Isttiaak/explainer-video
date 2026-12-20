"""Engine for narrated, highlight-synced explainer videos (EEE / math), drawn with pycairo, encoded with ffmpeg.

A project folder holds:
    lines.py              narration (see narration.py)
    video.py              TEXT, EQ, scene functions, SCENE_FN, then R.run(...) at the bottom
    timing_<lang>.json    real clip timing from Colab (optional; without it, timing is estimated from the text)

In video.py:
    import sys; sys.path.insert(0, "<skill>/engine")
    import engine as R
    import lines as L
    R.TEXT.update(TEXT)
    def s01(ctx, t, S): ...
    R.run({"s01": s01, ...}, L, EXTRA={...}, SCENE_TAIL={...}, SHORT_DROP={...}, THUMB=thumb_fn)

Commands (env: VIDEO_LANG=bn|en  VIDEO_ORIENT=landscape|portrait  VIDEO_CUT=full|short):
    python video.py schedule                 clip placement and scene lengths -> schedule_<tag>.json
    python video.py still s03@5.2 s05@-0.4   PNG frames into check/ (negative = seconds before the scene ends)
    python video.py render [s01 s02 ...]     one mp4 per scene into build_<tag>/
    python video.py pack                     join scenes -> up/video_<tag>.mp4 + 3.6 MB parts + md5.json + schedule
    python video.py thumb                    1280x720 YouTube thumbnail (landscape only, needs THUMB=)
tag = <lang>_<h|v>_<cut>, e.g. bn_h_full, bn_v_short
"""
import glob, hashlib, json, math, os, shutil, subprocess, sys

import cairo
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ENGINE = os.path.dirname(os.path.abspath(__file__))
if ENGINE not in sys.path:
    sys.path.insert(0, ENGINE)
import bangla  # noqa: E402
import narration  # noqa: E402

M = bangla.M
LANG = os.environ.get("VIDEO_LANG", "bn")
ORIENT = os.environ.get("VIDEO_ORIENT", "landscape")
CUT = os.environ.get("VIDEO_CUT", "full")
PORT = ORIENT == "portrait"
TAG = "%s_%s_%s" % (LANG, "v" if PORT else "h", CUT)


def _project_dir():
    if os.environ.get("VIDEO_PROJECT"):
        return os.path.abspath(os.environ["VIDEO_PROJECT"])
    a0 = sys.argv[0] if sys.argv else ""
    return os.path.dirname(os.path.abspath(a0)) if a0.endswith(".py") else os.getcwd()


HERE = _project_dir()
TXT = os.path.join(HERE, "txt")
bangla.TXT = TXT
BUILD = os.path.join(HERE, "build_" + TAG)
W, H = (1080, 1920) if PORT else (1920, 1080)
FPS = 30
TS = 1.12 if PORT else 1.0  # text a little bigger on phones
BIG = 1e9

plt.rcParams["mathtext.fontset"] = "cm"
plt.rcParams["font.family"] = "DejaVu Sans"


def hexc(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


# palette: dark background, one accent (amber) for answers and highlights
BG = hexc("#121419"); WHITE = hexc("#ecedf0"); MUTED = hexc("#9aa0ab")
VIO = hexc("#a093ff"); GRN = hexc("#3fd0a4"); ORG = hexc("#ff8a5c")
AMB = hexc("#f5c04a"); BLU = hexc("#6fb6ff"); PNK = hexc("#ff7eb6"); RED = hexc("#ff5c6c")
C_TXT = "#ecedf0"; C_MUT = "#9aa0ab"; C_AMB = "#f5c04a"; C_BLU = "#9fcfff"; C_GRN = "#86ecc9"
C_PNK = "#ff9ccb"; C_VIO = "#c9c1ff"; C_ORG = "#ffb08f"; C_RED = "#ff8a95"

# ---------------------------------------------------------------- text
_cache = {}
TEXT = {}  # the project fills this: key -> str (English/mathtext) | spec (Bangla) | {"en": ..., "bn": ...}


def _surf(fn):
    if fn not in _cache:
        _cache[fn] = cairo.ImageSurface.create_from_png(fn)
    return _cache[fn]


def T(s, size=32, color=C_TXT):
    """English text or mathtext ("$...$"). Tall math (\\dfrac) is drawn on a big canvas and cropped."""
    size = round(size * TS)
    os.makedirs(TXT, exist_ok=True)
    key = repr(("T", s, size, color))
    fn = os.path.join(TXT, hashlib.md5(key.encode()).hexdigest() + ".png")
    if not os.path.exists(fn):
        from PIL import Image
        fig = plt.figure(figsize=(20, 4), dpi=100)
        fig.text(0.004, 0.5, s, fontsize=size, color=color, va="center", linespacing=1.45)
        fig.savefig(fn + ".raw.png", dpi=100, transparent=True)
        plt.close(fig)
        im = Image.open(fn + ".raw.png").convert("RGBA")
        x0, y0, x1, y1 = im.getbbox()
        im.crop((max(0, x0 - 6), max(0, y0 - 6), x1 + 6, y1 + 6)).save(fn)
        os.remove(fn + ".raw.png")
    return _surf(fn)


def BN(spec, size=32, color=C_TXT):
    """Bangla spec (see bangla.py). Bangla glyphs are drawn 1.45x the math size so both read the same."""
    size = round(size * TS)
    return bangla.compose(spec, int(size * 1.45), size, color)


def TX(key, size=32, color=C_TXT):
    """TEXT[key] in the current language; a "<key>@p" entry replaces it in portrait."""
    if PORT and (key + "@p") in TEXT:
        key = key + "@p"
    v = TEXT[key]
    if isinstance(v, dict):
        v = v[LANG]
    return T(v, size, color) if isinstance(v, str) else BN(v, size, color)


# ---------------------------------------------------------------- easing / drawing
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def E(t, a, b):
    """Smoothstep from 0 at time a to 1 at time b."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    u = clamp((t - a) / (b - a))
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def blit(ctx, surf, x, y, alpha=1.0, anchor="lt", scale=1.0):
    """Draw a text/image surface. anchor = [l|c|r][t|m|b]."""
    if alpha <= 0.002:
        return
    w, h = surf.get_width() * scale, surf.get_height() * scale
    ax = {"l": 0, "c": 0.5, "r": 1}[anchor[0]]
    ay = {"t": 0, "m": 0.5, "b": 1}[anchor[1]]
    ctx.save()
    ctx.translate(round(x - ax * w), round(y - ay * h))
    if scale != 1.0:
        ctx.scale(scale, scale)
    ctx.set_source_surface(surf, 0, 0)
    ctx.paint_with_alpha(min(1.0, alpha))
    ctx.restore()


def line(ctx, a, b, col, w=3, alpha=1.0, dash=None):
    if alpha <= 0.002:
        return
    ctx.save()
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(w)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    if dash:
        ctx.set_dash(dash)
    ctx.move_to(*a); ctx.line_to(*b); ctx.stroke(); ctx.restore()


def dot(ctx, p, r, col, alpha=1.0):
    if alpha <= 0.002:
        return
    ctx.save(); ctx.set_source_rgba(*col, alpha)
    ctx.arc(p[0], p[1], r, 0, 2 * math.pi); ctx.fill(); ctx.restore()


def head(ctx, tip, d, col, alpha, size=20, hw=9):
    ux, uy = d
    sx, sy = tip[0] - ux * size, tip[1] - uy * size
    ctx.save(); ctx.set_source_rgba(*col, alpha)
    ctx.move_to(*tip); ctx.line_to(sx - uy * hw, sy + ux * hw); ctx.line_to(sx + uy * hw, sy - ux * hw)
    ctx.close_path(); ctx.fill(); ctx.restore()


def poly_partial(pts, prog):
    """Points of a polyline cut at fraction prog of its length, plus the direction at the tip."""
    segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    Lt = sum(segs); goal = Lt * clamp(prog)
    out = [pts[0]]; acc = 0.0; d = (1.0, 0.0)
    for i, s in enumerate(segs):
        a, b = pts[i], pts[i + 1]
        if s > 0:
            d = ((b[0] - a[0]) / s, (b[1] - a[1]) / s)
        if acc + s >= goal:
            u = (goal - acc) / s if s > 0 else 0
            out.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
            return out, d
        out.append(b); acc += s
    return out, d


def stroke_pts(ctx, p, col, w, alpha):
    if alpha <= 0.002 or len(p) < 2:
        return
    ctx.save(); ctx.set_source_rgba(*col, alpha); ctx.set_line_width(w)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(*p[0])
    for q in p[1:]:
        ctx.line_to(*q)
    ctx.stroke(); ctx.restore()


def lighten(c, f=0.55):
    return tuple(x + (1 - x) * f for x in c)


def wire(ctx, pts, col, prog=1.0, alpha=1.0, w=3.2, arrow=True, glow=0.0, gcol=None):
    """Polyline that draws itself in (prog 0..1), optional arrow head and glow."""
    if prog <= 0.003 or alpha <= 0.002:
        return
    p, d = poly_partial(pts, prog)
    if glow > 0.01:
        gc = gcol or col
        for lw, a in ((28, 0.18), (15, 0.38)):
            stroke_pts(ctx, p, gc, lw, a * glow * alpha)
        stroke_pts(ctx, p, lighten(gc, 0.55), w + 2, glow * alpha)
    stroke_pts(ctx, p, col, w, alpha)
    if arrow and prog > 0.04:
        head(ctx, p[-1], d, col if glow < 0.5 else lighten(gcol or col, 0.55), alpha)


def rrect_path(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.move_to(x + r, y)
    ctx.line_to(x + w - r, y); ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.line_to(x + w, y + h - r); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.line_to(x + r, y + h); ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.line_to(x, y + r); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def box(ctx, x, y, w, h, col, alpha=1.0, prog=1.0, fill=0.07, lw=2.5, r=16):
    """Rounded box whose outline draws itself in (prog)."""
    if alpha <= 0.002 or prog <= 0.002:
        return
    ctx.save()
    if fill > 0:
        rrect_path(ctx, x, y, w, h, r)
        ctx.set_source_rgba(*col, fill * alpha * prog); ctx.fill()
    per = 2 * (w + h)
    ctx.set_dash([per * prog, per * 2])
    rrect_path(ctx, x, y, w, h, r)
    ctx.set_source_rgba(*col, alpha); ctx.set_line_width(lw); ctx.stroke()
    ctx.restore()


def answer_box(ctx, surf, x, y, t, t0, alpha=1.0, key=None, anchor="lm"):
    """Equation with an amber box that draws itself around it (final results)."""
    a = show(ctx, surf, x + 10, y, t, t0, anchor=anchor, alpha=alpha)
    if a > 0.01:
        w, h = surf.get_width(), surf.get_height()
        ax = {"l": 0, "c": 0.5, "r": 1}[anchor[0]]
        box(ctx, x + 10 - ax * w - 20, y - h / 2 - 16, w + 40, h + 32, AMB, a, E(t, t0, t0 + 0.9),
            fill=0.08 + 0.1 * (hl(key) if key else 0), lw=3)
    return a


def glow_path(ctx, build, col, h, w=3):
    """Glow around any path; build() must create the path."""
    if h <= 0.01:
        return
    for lw, a in ((30, 0.18), (16, 0.38)):
        ctx.save(); build(); ctx.set_source_rgba(*col, a * h); ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke(); ctx.restore()
    ctx.save(); build(); ctx.set_source_rgba(*lighten(col, 0.6), h); ctx.set_line_width(w + 2)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke(); ctx.restore()


def hlbox(ctx, surf, x, y, anchor, h, pad=14, scale=1.0):
    """Amber highlight box behind a text surface; h = highlight strength 0..1."""
    if h <= 0.01:
        return
    w, hh = surf.get_width() * scale, surf.get_height() * scale
    ax = {"l": 0, "c": 0.5, "r": 1}[anchor[0]]; ay = {"t": 0, "m": 0.5, "b": 1}[anchor[1]]
    x0, y0 = x - ax * w - pad, y - ay * hh - pad * 0.6
    ctx.save(); rrect_path(ctx, x0, y0, w + 2 * pad, hh + 1.2 * pad, 12)
    ctx.set_source_rgba(*AMB, 0.16 * h); ctx.fill_preserve()
    ctx.set_source_rgba(*AMB, 0.75 * h); ctx.set_line_width(2); ctx.stroke(); ctx.restore()


def sine(x0, x1, yc, amp, cyc=2.5, ph=0.0, u1=1.0, n=500):
    """Points of a sine wave from x0 to x1 (u1 < 1 draws it partly)."""
    return [(x0 + (x1 - x0) * i / n, yc - amp * math.sin(2 * math.pi * cyc * i / n + ph))
            for i in range(int(n * u1) + 1)]


# ---------------------------------------------------------------- highlights (driven by narration marks)
HL = {}
ALIAS = {}  # key -> other keys that should light it too


def set_highlights(marks, t):
    HL.clear()
    for m in marks:
        s, e = m["start"], m["end"]
        if t < s - 0.1 or t > e + 0.9:
            continue
        h = E(t, s - 0.08, s + 0.12) * (1 - E(t, e + 0.45, e + 0.85))
        for k in m["keys"]:
            HL[k] = max(HL.get(k, 0.0), h)


def hl(k):
    """Highlight strength 0..1 of key k right now."""
    v = HL.get(k, 0.0)
    for a in ALIAS.get(k, ()):
        v = max(v, HL.get(a, 0.0))
    return v


def show(ctx, surf, x, y, t, t0, t1=None, anchor="lt", fade=0.45, slide=12, key=None, alpha=1.0):
    """Fade/slide a surface in at t0 (out at t1); key = highlight box while that key is spoken."""
    a = E(t, t0, t0 + fade) * alpha
    if t1 is not None:
        a *= 1 - E(t, t1, t1 + fade)
    if a <= 0.002:
        return 0.0
    yy = y + (1 - E(t, t0, t0 + fade)) * slide
    if key:
        hlbox(ctx, surf, x, yy, anchor, hl(key) * a)
    blit(ctx, surf, x, yy, a, anchor)
    return a


# ---------------------------------------------------------------- page layout
GRID = False          # faint grid behind everything (good for geometry/graphs)
DIV_X = 1150          # landscape: diagram on the left, working on the right of this line
HEAD = (70, 200) if PORT else (90, 120)   # heading position
PX = 80 if PORT else 1190                 # x of the working column


def bg(ctx, div=0.0, grid=None):
    ctx.set_source_rgb(*BG); ctx.paint()
    if GRID if grid is None else grid:
        step = 60
        for x in range(0, W + 1, step):
            line(ctx, (x, 0), (x, H), WHITE, 1, 0.045)
        for y in range(0, H + 1, step):
            line(ctx, (0, y), (W, y), WHITE, 1, 0.045)
    if div > 0 and not PORT:
        line(ctx, (DIV_X, 230), (DIV_X, 960), WHITE, 1.5, 0.12 * div)


def heading(ctx, key, t, dur, out=True, size=40):
    show(ctx, TX(key, size, C_AMB), HEAD[0], HEAD[1], t, 0.15, dur - 0.5 if out else None, "lm", slide=0)


def scene_out(t, dur, d=0.55):
    """1 until the last d seconds of the scene, then fades to 0."""
    return 1 - E(t, dur - d, dur - 0.05)


def at(ctx, place, fn):
    """Draw fn() in local units: place = (x, y, scale)."""
    ctx.save(); ctx.translate(place[0], place[1]); ctx.scale(place[2], place[2]); fn(); ctx.restore()


# ---------------------------------------------------------------- circuit symbols (local units, ~3 px lines)
def resistor(ctx, a, b, col, alpha=1.0, prog=1.0, glow=0.0, gcol=None, n=8, amp=9):
    """Zigzag resistor along the straight segment a -> b."""
    if alpha <= 0.002 or prog <= 0.002:
        return
    ax, ay = a; bx, by = b
    Ln = math.dist(a, b); ux, uy = (bx - ax) / Ln, (by - ay) / Ln
    nx, ny = -uy, ux
    pts = [a]
    for i in range(1, n):
        s = i / n; z = amp * (1 if i % 2 else -1)
        pts.append((ax + ux * Ln * s + nx * z, ay + uy * Ln * s + ny * z))
    pts.append(b)
    p, _ = poly_partial(pts, prog)
    if glow > 0.01:
        for lw, a2 in ((26, 0.18), (14, 0.38)):
            stroke_pts(ctx, p, gcol or AMB, lw, a2 * glow * alpha)
    stroke_pts(ctx, p, col if glow < 0.5 else lighten(gcol or AMB, 0.5), 3, alpha)


def capacitor(ctx, x, y, col, alpha=1.0, glow=0.0, vertical=False, gap=12, half=22):
    """Two plates; horizontal wire through (x, y) .. (x+gap, y). vertical=True for a wire along y."""
    if alpha <= 0.002:
        return
    for k in (0, gap):
        a, b = ((x - half, y + k), (x + half, y + k)) if vertical else ((x + k, y - half), (x + k, y + half))
        if glow > 0.01:
            for lw, a2 in ((22, 0.18), (12, 0.38)):
                line(ctx, a, b, AMB, lw, a2 * glow * alpha)
        line(ctx, a, b, col if glow < 0.5 else lighten(AMB, 0.5), 3.5, alpha)


def inductor(ctx, a, b, col, alpha=1.0, glow=0.0, loops=4, r=None):
    """Coil of half-circles along the straight segment a -> b."""
    if alpha <= 0.002:
        return
    Ln = math.dist(a, b); ang = math.atan2(b[1] - a[1], b[0] - a[0])
    r = r or Ln / (2 * loops)

    def build():
        ctx.new_path()
        for i in range(loops):
            cx = a[0] + math.cos(ang) * r * (2 * i + 1); cy = a[1] + math.sin(ang) * r * (2 * i + 1)
            ctx.arc(cx, cy, r, ang + math.pi, ang + 2 * math.pi)
    glow_path(ctx, build, AMB, glow * alpha)
    ctx.save(); build(); ctx.set_source_rgba(*col, alpha); ctx.set_line_width(3); ctx.stroke(); ctx.restore()


def ground(ctx, x, y, alpha=1.0, col=None):
    for i, w in enumerate((16, 10, 4)):
        line(ctx, (x - w, y + i * 6), (x + w, y + i * 6), col or WHITE, 2.5, 0.85 * alpha)


def opamp(ctx, left, tip, cy, hh, prog=1.0, glow=0.0, col=None):
    """Op-amp triangle (left edge x, tip x, centre y, half height) with - on top and + below."""
    if prog <= 0.002:
        return
    col = col or VIO
    tri = [(left, cy - hh), (tip, cy), (left, cy + hh), (left, cy - hh)]

    def bt():
        ctx.new_path(); ctx.move_to(*tri[0])
        for q in tri[1:]:
            ctx.line_to(*q)
        ctx.close_path()
    glow_path(ctx, bt, col, glow * E(prog, 0.6, 1))
    ctx.save(); bt(); ctx.set_source_rgba(*col, 0.10 * prog); ctx.fill(); ctx.restore()
    p, _ = poly_partial(tri, prog)
    stroke_pts(ctx, p, col, 3.5, 1)
    blit(ctx, T(r"$-$", 28, C_VIO), left + 20, cy - 30, E(prog, 0.6, 1), "cm")
    blit(ctx, T(r"$+$", 28, C_VIO), left + 20, cy + 30, E(prog, 0.6, 1), "cm")


def source(ctx, c, r, col, alpha=1.0, kind="ac", glow=0.0):
    """Voltage source circle: kind "ac" (sine inside) or "dc" (+/-)."""
    if alpha <= 0.002:
        return

    def build():
        ctx.new_path(); ctx.arc(c[0], c[1], r, 0, 2 * math.pi)
    glow_path(ctx, build, AMB, glow * alpha)
    ctx.save(); build(); ctx.set_source_rgba(*col, alpha); ctx.set_line_width(3); ctx.stroke(); ctx.restore()
    if kind == "ac":
        stroke_pts(ctx, sine(c[0] - r * 0.6, c[0] + r * 0.6, c[1], r * 0.3, cyc=1, n=60), col, 2.5, alpha)
    else:
        blit(ctx, T(r"$+$", 24, C_TXT), c[0], c[1] - r * 0.45, alpha, "cm")
        blit(ctx, T(r"$-$", 24, C_TXT), c[0], c[1] + r * 0.45, alpha, "cm")


# ---------------------------------------------------------------- per-scene timing helper
class Sc:
    """What a scene function gets as S: its length and the times of its clips and highlight marks."""

    def __init__(self, d):
        self.d = d; self.dur = d["dur"]; self.name = d["scene"]

    def c(self, cid):
        """Start of clip cid (BIG if the clip is not in this cut)."""
        return self.d["clips"][cid]["t"] if cid in self.d["clips"] else BIG

    def ce(self, cid):
        return self.d["clips"][cid]["e"] if cid in self.d["clips"] else BIG

    def has(self, cid):
        return cid in self.d["clips"]

    def _ms(self, key):
        return sorted([m for m in self.d["marks"] if key in m["keys"]], key=lambda m: m["start"])

    def m(self, key, n=0):
        """When the n-th {key:...} span starts being spoken (BIG if absent)."""
        ms = self._ms(key)
        return ms[n]["start"] if len(ms) > n else BIG

    def me(self, key, n=0):
        ms = self._ms(key)
        return ms[n]["end"] if len(ms) > n else BIG


# ---------------------------------------------------------------- timing and schedule
def timing(L):
    """Per-clip timing: timing_<lang>.json from the real clips if present, else estimated from the text."""
    fn = os.path.join(HERE, "timing_%s.json" % LANG)
    real = json.load(open(fn, encoding="utf-8")) if os.path.exists(fn) else None
    out, stale = {}, []
    for cid, text in L.LINES[LANG]:
        plain, spans = narration.parse(text)
        if real and cid in real["clips"] and real["clips"][cid].get("n", len(plain)) != len(plain):
            stale.append(cid)  # the line was edited after its voice clip was made
        if real and cid in real["clips"] and cid not in stale:
            c = real["clips"][cid]
            marks = [{"keys": k.split("+"), "start": a, "end": b} for k, a, b in c["m"]]
            if not marks and spans:
                marks = narration.estimate(plain, spans, c["w1"] - c["w0"], lead=c["w0"])
            out[cid] = {"d": c["d"], "w0": c["w0"], "w1": c["w1"], "m": marks, "est": c.get("est", False)}
        else:
            d = round(len(plain) / narration.RATE.get(LANG, 14.5) + 0.2, 3)
            out[cid] = {"d": d, "w0": 0.0, "w1": d, "m": narration.estimate(plain, spans, d), "est": True}
    if real:
        missing = [c for c, _ in L.LINES[LANG] if c not in real["clips"]]
        if stale or missing:
            print("WARNING timing_%s.json does not match lines.py (estimated instead): changed %s, no clip %s"
                  % (LANG, stale, missing))
    return out, real is not None


def build_schedule(L, EXTRA=None, SCENE_TAIL=None, SHORT_DROP=None, GAP=0.35, LEAD=0.45, TAIL=0.75,
                   FIRST_LEAD=0.7):
    """Place the clips one after another; each scene ends TAIL s after its last clip."""
    EXTRA = EXTRA or {}; SCENE_TAIL = SCENE_TAIL or {}
    drop = SHORT_DROP or set()
    if isinstance(drop, dict):
        drop = set(drop.get(LANG, ()))
    tm, is_real = timing(L)
    sel = [c for c, _ in L.LINES[LANG] if not (CUT == "short" and c in drop)]
    scenes, abs_t, clips_abs = [], 0.0, []
    for s in sorted(set(c[:3] for c in sel)):
        t = FIRST_LEAD if not scenes else LEAD
        clips, marks = {}, []
        for cid in [c for c in sel if c[:3] == s]:
            c = tm[cid]
            clips[cid] = {"t": round(t, 3), "e": round(t + c["w1"], 3)}
            clips_abs.append([cid, round(abs_t + t, 3)])
            for m in c["m"]:
                marks.append({"keys": m["keys"], "start": round(t + m["start"], 3), "end": round(t + m["end"], 3)})
            t += c["w1"] + GAP + EXTRA.get(cid, 0)
        dur = round((t - GAP + TAIL + SCENE_TAIL.get(s, 0)) * FPS) / FPS
        scenes.append({"scene": s, "dur": dur, "abs": round(abs_t, 3), "clips": clips, "marks": marks})
        abs_t += dur
    sched = {"tag": TAG, "lang": LANG, "real_timing": is_real, "total": round(abs_t, 3), "scenes": scenes,
             "clips": clips_abs}
    json.dump(sched, open(os.path.join(HERE, "schedule_%s.json" % TAG), "w"), indent=1)
    return sched


# ---------------------------------------------------------------- frames and encoding
SCENE_FN = {}


def new_ctx():
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    return surf, ctx


def frame(ctx, sc, t):
    S = Sc(sc)
    set_highlights(sc["marks"], t)
    ctx.save(); SCENE_FN[sc["scene"]](ctx, t, S); ctx.restore()


def render_scene(sc):
    os.makedirs(BUILD, exist_ok=True)
    out = os.path.join(BUILD, sc["scene"] + ".mp4"); tmp = out[:-4] + ".tmp.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "%dx%d" % (W, H),
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-g", "60", tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    surf, ctx = new_ctx()
    for i in range(int(round(sc["dur"] * FPS))):
        frame(ctx, sc, i / FPS); surf.flush(); p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out); print("done", TAG, sc["scene"], flush=True)
    else:
        print("FAILED", TAG, sc["scene"], flush=True)


def pack(sched, part_bytes=3600000):
    """Join the scene files, split for browser upload (<= 3.8 MB per call), record md5 and the schedule."""
    up = os.path.join(HERE, "up"); os.makedirs(up, exist_ok=True)
    lst = os.path.join(BUILD, "list.txt")
    with open(lst, "w") as f:
        for sc in sched["scenes"]:
            fn = os.path.join(BUILD, sc["scene"] + ".mp4")
            if not os.path.exists(fn):
                sys.exit("missing %s: render it first" % fn)
            f.write("file '%s'\n" % fn)
    video = os.path.join(up, "video_%s.mp4" % TAG)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video],
                   check=True)
    for old in glob.glob(video + ".part*"):
        os.remove(old)
    data = open(video, "rb").read()
    parts = []
    for i in range(0, len(data), part_bytes):
        pn = "%s.part%02d" % (video, i // part_bytes)
        open(pn, "wb").write(data[i:i + part_bytes]); parts.append(os.path.basename(pn))
    md5f = os.path.join(up, "md5.json")
    md5s = json.load(open(md5f)) if os.path.exists(md5f) else {}
    md5s[TAG] = hashlib.md5(data).hexdigest()
    json.dump(md5s, open(md5f, "w"), indent=1)
    shutil.copy(os.path.join(HERE, "schedule_%s.json" % TAG), up)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                         capture_output=True, text=True).stdout.strip()
    print("packed", TAG, "%.1f MB" % (len(data) / 1e6), "video %s s, schedule %.3f s" % (dur, sched["total"]),
          "parts:", parts)


def thumbnail(fn_draw):
    """1280x720 jpg from a full-size landscape frame drawn by fn_draw(ctx)."""
    from PIL import Image
    surf, ctx = new_ctx()
    HL.clear()
    fn_draw(ctx)
    png = os.path.join(HERE, "thumb_%s.png" % LANG)
    surf.write_to_png(png)
    out = os.path.join(HERE, "up", "thumbnail_%s.jpg" % LANG); os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.open(png).convert("RGB").resize((1280, 720), Image.LANCZOS).save(out, quality=92)
    os.remove(png)
    print(out)


def run(scene_fn, L, THUMB=None, **sched_kw):
    """Command line for video.py (see the module docstring)."""
    SCENE_FN.clear(); SCENE_FN.update(scene_fn)
    mode = sys.argv[1] if len(sys.argv) > 1 else "schedule"
    if mode == "schedule":
        s = build_schedule(L, **sched_kw)
        note = "" if s["real_timing"] else "  (ESTIMATED timing: no timing_%s.json yet)" % LANG
        print(TAG, "total %.1f s" % s["total"], [(x["scene"], round(x["dur"], 1)) for x in s["scenes"]], note)
        if CUT == "short" and s["total"] > 178:
            print("WARNING: the Short is over 2:58; add clip ids to SHORT_DROP")
    elif mode == "still":
        s = build_schedule(L, **sched_kw)
        os.makedirs(os.path.join(HERE, "check"), exist_ok=True)
        for spec in sys.argv[2:]:
            name, tt = spec.split("@")
            sc = [x for x in s["scenes"] if x["scene"] == name][0]
            tt = sc["dur"] + float(tt) if tt.startswith("-") else float(tt)
            surf, ctx = new_ctx(); frame(ctx, sc, tt)
            fn = os.path.join(HERE, "check", "%s_%s_%.2f.png" % (TAG, name, tt))
            surf.write_to_png(fn); print(fn)
    elif mode == "render":
        s = build_schedule(L, **sched_kw)
        names = sys.argv[2:] or [x["scene"] for x in s["scenes"]]
        for sc in s["scenes"]:
            if sc["scene"] in names:
                render_scene(sc)
    elif mode == "pack":
        fn = os.path.join(HERE, "schedule_%s.json" % TAG)
        pack(json.load(open(fn)) if os.path.exists(fn) else build_schedule(L, **sched_kw))
    elif mode == "thumb":
        if PORT or THUMB is None:
            sys.exit("thumb needs VIDEO_ORIENT=landscape and run(..., THUMB=fn)")
        thumbnail(THUMB)
    else:
        sys.exit("unknown command %s (schedule | still | render | pack | thumb)" % mode)
