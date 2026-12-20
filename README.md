# explainer-video

This makes narrated, animated solutions to EEE and math problems, in Bangla and English, for
YouTube (16:9) and Shorts/Reels (9:16).

Every equation, component and label appears on screen at the moment the narrator says it, and
glows while it's being said. The frames are drawn in Python, not screen-recorded, so a corrected
number or a reworded line means one re-render, not a re-shoot.

The included example is a full video: **RC phase-shift oscillator, find R_f and the frequency**
(R = 10 kΩ, C = 0.001 µF → R_f = 290 kΩ, f ≈ 6.5 kHz). Bangla narration, 2:43.

## How it works

```
lines.py ──► narration.py ──► lines.json ──► Colab: voice clips (Edge TTS, or ElevenLabs History)
 (script with                                         │
  {key:words}                                         ▼
  highlight marks)                              timing_<lang>.json  (when each marked phrase is spoken)
                                                      │
video.py ──► engine.py: schedule → frames (pycairo) → one mp4 per scene → pack
 (scenes)                                             │
                                                      ▼
                       Colab: assemble.py mixes the clips onto the video, −16 LUFS, sync check
```

- **Highlights come from the script.** Write `{e4:আর এফ ইকুয়াল টু টু নাইন্টি কিলো ওহম}` in the
  narration and `show(..., S.m("e4") - 0.3, key="e4")` in the scene. The equation fades in just
  before the words and has an amber box while they're spoken.
- **Bangla text is properly shaped** (Noto Sans Bengali, Pillow + raqm) and can be mixed with
  LaTeX-style math (matplotlib mathtext).
- **Circuit symbols** are built in: resistor, capacitor, inductor, op-amp, AC/DC source, ground.
  Wires draw themselves in and glow.
- **Two layouts from one scene file.** Landscape puts the diagram on the left and the working on the
  right. Portrait puts the diagram on top and the working below.
- **The voice runs in Google Colab.** That's because the rendering machine can't reach the voice
  services.
  - Edge neural voices are free and give exact word timing (`en-US-AndrewNeural`,
    `bn-BD-PradeepNeural`).
  - ElevenLabs clips made on the website (e.g. "Mehedi – Calm Bangla Narrator") are pulled from
    History. The API key only needs read access to History.

## Quick start

```bash
python engine/check_setup.py                         # pycairo, matplotlib, Pillow+raqm, ffmpeg
cd example_rc
python ../engine/narration.py .                      # checks the script, writes lines.json, estimates length
VIDEO_LANG=bn VIDEO_ORIENT=landscape VIDEO_CUT=full  python video.py still s05@10.1   # look at a frame
VIDEO_LANG=bn VIDEO_ORIENT=landscape VIDEO_CUT=full  python video.py render           # ~4 min on 1 core
VIDEO_LANG=bn VIDEO_ORIENT=portrait  VIDEO_CUT=short python video.py render
VIDEO_LANG=bn VIDEO_ORIENT=landscape VIDEO_CUT=full  python video.py pack             # → up/ for Colab
python ../engine/srt.py .                            # subtitles timed to the real voice
```

Then in Colab, upload `up/*` and `colab/assemble.py` and run:

```
!python assemble.py bn_h_full=RC_16x9_bangla.mp4 bn_v_short=RC_shorts_bangla.mp4
```

The voice clips must already be in `vo_bn/`. See `references/voice_and_colab.md` for how they get
there.

## Layout

| Path | What it is |
|---|---|
| `engine/engine.py` | drawing helpers, text, highlights, circuit symbols, schedule, render, pack, thumbnail |
| `engine/narration.py` | `{key:words}` markup, timing estimate, ElevenLabs line list, `lines.json` |
| `engine/srt.py` | subtitles; `TIDY` in `lines.py` turns spoken numbers back into symbols |
| `colab/voiceover_edge.py` | free Edge voice, one clip per line, with word timing |
| `colab/fetch_eleven.py` | ElevenLabs website clips from History, with highlight timing |
| `colab/timing_dump.py` | compact `timing_<lang>.json` for the renderer |
| `colab/assemble.py` | mixes and muxes the final mp4s, checks speech onsets and loudness |
| `example_rc/` | the RC oscillator video: a complete template |
| `references/` | how to write scenes; the step-by-step Colab/ElevenLabs procedure |
| `SKILL.md` | the same workflow written as a Claude skill |

## Notes

- **Narration style for the Bangla videos.** Technical terms and numbers are spoken as English words
  written in Bangla script (ফিডব্যাক রেজিস্টর, টুয়েন্টি নাইন). On-screen terms stay in English
  (R_f, frequency, virtual ground).
- **ElevenLabs Free plan.** Library voices are refused over the API (HTTP 402), so the lines are
  generated on the website one by one and fetched from History.
  - Without the "Forced alignment" key permission, the highlight times inside each clip are
    estimated. They're usually within a fraction of a second.
  - Edit a line after its voice was made, and `schedule` warns you instead of silently mistiming it.
- **Font.** `engine/fonts/NotoSansBengali-Regular.ttf` is © The Noto Project Authors, under the SIL
  Open Font License 1.1 (`engine/fonts/OFL.txt`).
- **Edge voices.** edge-tts uses Microsoft Edge's read-aloud service. It's free but unofficial, so it
  can change without notice.
