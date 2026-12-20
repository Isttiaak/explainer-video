# Writing lines.py and video.py

Start from `example_rc/`: it is a complete, tested video. Copy it and replace the content.

## lines.py: the narration
- `TITLE`, `SCENES = {"s01": "প্রশ্ন", ...}`, `LINES = {"bn": [(cid, text), ...], "en": [...]}`.
  - Use the same clip ids in every language: `s01_c01`, `s01_c02`, ..., `s02_c01`.
  - The scene is the first three characters of the id.
- Highlight markup: `{KEY:words}`. Those words light up the element with that KEY while they are
  spoken. `{a+b:words}` lights two keys at once. Every equation, component and label that appears on
  screen should have a key tied to the words that introduce it.
- `TIDY` and `TIDY_RE` turn spoken words back into symbols in the subtitles (see example_rc).
- Bangla narration style (Istiak's rule):
  - Technical terms and numbers are spoken as English words written in Bangla script: ফিডব্যাক
    রেজিস্টর, ভার্চুয়াল গ্রাউন্ড, টুয়েন্টি নাইন, টু নাইন্টি কিলো ওহম, ওয়ান বাই টু পাই রুট সিক্স
    আর সি.
  - Ordinary words are normal Bangla (প্রথমে, তাহলে, মানে).
  - "half" for ½, and radius, axis, angle, projection stay English.
- One idea per clip, 1–2 sentences.
- Scene arc that worked:
  1. question
  2. the circuit or figure, built piece by piece
  3. the governing idea (criterion, theorem)
  4. part i solved step by step
  5. part ii solved step by step
  6. what the signal or figure physically does
  7. practical note and answer box
- About 25–35 clips gives 2.5–3 min.
- Run `python engine/narration.py PROJECT`. It checks the markup and ids, writes `lines.json` and
  `voiceover_<lang>.txt`, and prints the estimated length. Mehedi speaks about 14.5 characters/s and
  Andrew about 15.

## video.py: the scenes
- Each scene is `def sNN(ctx, t, S)`, where t is seconds into the scene. Times come only from the
  narration:
  - `S.m("key")` is when `{key:...}` starts; `S.me("key")` is when it ends.
  - `S.c("s02_c03")` and `S.ce(...)` are a clip's start and end.
  - `S.dur` is the scene length.
  - An element appears a little before its words: `show(..., S.m("e1") - 0.3, key="e1")`.
  - A key that isn't spoken in this cut returns BIG, so the element simply stays hidden.
- Text:
  - `T(r"$mathtext$", size, color)` is for English or math.
  - `R.BN([["বাংলা ", (M, r"R_f"), " text"]], size, color)` is for Bangla mixed with math.
  - `TX("key")` reads `R.TEXT[key]`, which can be a string, a Bangla spec, or
    `{"en": ..., "bn": ...}`. A `"key@p"` entry replaces it in portrait.
  - On-screen technical words stay in English, even in the Bangla video (Rf, frequency, virtual
    ground).
- Showing and highlighting:
  - `show(ctx, surf, x, y, t, t0, t1=None, anchor="lm", key=..., alpha=k)` fades and slides the
    element in, with an amber box while `key` is spoken.
  - `hl("key")` gives the highlight strength from 0 to 1, for glows on drawings.
- Building drawings:
  - `wire(ctx, pts, col, prog, ..., glow=hl(..))` draws a polyline that draws itself in.
  - Circuit symbols, in local units under `R.at(ctx, (x, y, scale), fn)`:
    - `resistor(a, b, ...)`
    - `capacitor(x, y, ..., vertical=False)`
    - `inductor(a, b, ...)`
    - `ground(x, y)`
    - `opamp(left, tip, cy, half_h, prog, glow)`
    - `source(c, r, col, kind="ac"|"dc")`
  - Other helpers: `R.box(...)` (draws itself in), `R.answer_box(ctx, surf, x, y, t, t0, key=...)`
    (amber boxed result), `R.sine(...)` for waveforms, `R.dot`, `R.line`, `R.stroke_pts`,
    `R.glow_path`.
- Page:
  - `R.bg(ctx, div)` sets the background. `R.GRID = True` adds a faint grid; use it for geometry
    and graph videos (Istiak asked for a grid in the trig proofs).
  - `R.heading(ctx, key, t, S.dur)` draws the scene heading.
  - `k = R.scene_out(t, S.dur)` gives a fade at the scene's end.
- Layout. Every frame is drawn at full size, 1920×1080 or 1080×1920:
  - **Landscape:** diagram on the left, at `(40, 225, 1.05)` in the example. The working column is
    at `x = R.PX = 1190`, right of a faint divider at x=1150, with rows from y≈320, about 80–120 px
    apart. Heading at (90, 120).
  - **Portrait (Shorts):** diagram on top, at `(10, 330, 1.0)`. The working column is at `x = 80`
    from y≈990 down to about 1550. Heading at (70, 200). Text is scaled 1.12×.
  - Amber (`C_AMB`, `AMB`) is only for answers, headings and highlights. The palette is dark
    background, white wires, violet op-amp, orange capacitors, blue resistors, green/pink for
    v_o/v_f.
- When a point or quantity first appears, show its value or measurement next to it (e.g. P's
  cos/sin projections, `R_f = 290 kΩ` replacing `R_f`).
- `R.run(SCENE_FN, L, EXTRA={cid: s}, SCENE_TAIL={scene: s}, SHORT_DROP={"bn": [...]}, THUMB=fn)`:
  - EXTRA adds a pause after a clip (e.g. let an equation sink in).
  - SCENE_TAIL holds the end of a scene.
  - SHORT_DROP lists clips left out of the Short. Use it only when the Short would pass 2:58.
    The Short otherwise carries the full content.

## Checking before the full render
- `python video.py still s03@25.7 s05@-0.4` renders frames into `check/`. A negative time means
  seconds before the scene ends.
- Check at each scene's busiest moment and at a few highlight times (the schedule JSON lists the
  marks). Do it in both orientations, and look at the frames.
- Typical faults are text running off the right edge, the working column colliding with the diagram
  in portrait, and Bangla text too small (keep 24 px or more).
- Estimated timing (before the voice exists) is fine for layout checks. Re-check a few highlight
  times after the real `timing_<lang>.json` arrives.
- Render landscape and portrait as two background processes, one per CPU core. A 2:45 video takes
  about 4 minutes.
