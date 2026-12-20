---
name: explainer-video
description: Make Istiak's narrated, animated EEE/math problem-solution videos (Bangla and/or English; YouTube 16:9 and Shorts 9:16) with highlights synced to the voice, ElevenLabs Mehedi or Edge voices via Colab, subtitles and thumbnails.
---

# Explainer video (EEE / math problem → narrated animation)

This is the pipeline behind the Barkhausen criteria and RC phase-shift oscillator videos:
- Frames are drawn in Python with pycairo.
- Every on-screen element appears and lights up exactly when the narrator says it.
- The voice is made in Google Colab or on the ElevenLabs website, then muxed in Colab and
  downloaded to Istiak's PC.

**Default deliverables, per language asked for:**
- `<Topic>_16x9_<language>.mp4`: 1920×1080, the full solution, for regular YouTube and Facebook.
- `<Topic>_shorts_<language>.mp4`: 1080×1920, the full content too, at most 2:58 (YouTube Shorts
  allow 3 min).
- `subtitles_<tag>.srt` for each video.
- On request: a thumbnail (1280×720) and upload text (title, description with chapter times,
  hashtags, tags).

**Voices (Istiak's choices):**
- Bangla: ElevenLabs "Mehedi – Calm Bangla Narrator" at normal speed.
- English: Edge `en-US-AndrewNeural`.
- Free Bangla fallback: Edge `bn-BD-PradeepNeural`. Istiak found it not good enough, so use it only
  when he asks for a free version.

## Files in this skill
- `engine/engine.py`: drawing helpers, Bangla and math text, highlights, circuit symbols,
  schedule, render, pack, thumbnail. Commands are listed in its docstring.
- `engine/narration.py`: checks `lines.py` and writes `lines.json`, the ElevenLabs line list and a
  length estimate.
- `engine/srt.py`: subtitles.
- `engine/check_setup.py`: checks the setup.
- `engine/bangla.py`: Bangla text, using `engine/fonts/` (Noto Sans Bengali, OFL).
- `colab/`: run in Colab.
  - `voiceover_edge.py` makes the Edge voice clips.
  - `fetch_eleven.py` pulls the website-made ElevenLabs clips from History.
  - `timing_dump.py` writes the timing.
  - `assemble.py` mixes the voice onto the video, normalizes loudness and checks sync.
- `example_rc/`: a complete, tested project: the RC oscillator video, with `lines.py`, `video.py`
  and the real Mehedi `timing_bn.json`. Copy it as the template.
- `references/scenes.md`: how to write `lines.py` and `video.py`: narration style, API, layout,
  checks. Read it before writing scenes.
- `references/voice_and_colab.md`: the browser playbook for Colab, ElevenLabs, timing read-back,
  assembly and download, plus the safety rules. Read it before touching the browser.

## Workflow
Keep a task list. The user often isn't watching.

1. **Set up.** Copy the skill's `engine/` and `colab/` into a work folder, e.g.
   `/home/claude/videos/`. Make the project folder `/home/claude/videos/<topic>/` by copying
   `example_rc/`, then delete its `timing_bn.json`, which is the RC voice. `video.py` finds
   `../engine` by itself. Run `python engine/check_setup.py`.
2. **Solve first.** Work the problem fully and check every number by computing it, not in your
   head. If the user only asked for the solution, give it and stop. The video is a separate request.
3. **Narration (`lines.py`).** Follow the style rules in `references/scenes.md`. Bangla narration
   speaks technical terms and numbers as English words in Bangla script. Mark every on-screen item
   with `{key:...}`. Run `python engine/narration.py <project>` and fix any PROBLEM lines.
   Aim for 2:30–3:00 per language.
4. **Scenes (`video.py`).** Replace the example's TEXT, EQ, geometry and scenes. Write stills with
   the estimated timing and look at them, in landscape (`VIDEO_ORIENT=landscape VIDEO_CUT=full`)
   and portrait (`VIDEO_ORIENT=portrait VIDEO_CUT=short`), before any voice exists. A silent
   preview render is optional. Offer it if the user wants to see the look early.
5. **Voice.** Follow `references/voice_and_colab.md`: ElevenLabs website for Bangla, Edge in Colab
   for English. Read `timing_<lang>.json` back into the project folder.
6. **Schedule and render.**
   - Run `python video.py schedule` for each orientation. If the Short is over 178 s, add clip ids
     to `SHORT_DROP`. Drop side remarks, never solution steps.
   - Re-check 3–4 stills at highlight times.
   - Render both orientations in parallel with `render`, then run `pack`.
7. **Assemble in Colab.**
   - Upload `up/` and run `assemble.py`.
   - Check the `CHK` line: onsets should match the plan within about 0.1 s, at about −16 LUFS.
   - Download each mp4 from the Files panel (right-click → Download).
8. **Extras.**
   - Run `python engine/srt.py <project>` and send the `.srt` files with SendUserFile.
   - Make thumbnails with `VIDEO_ORIENT=landscape python video.py thumb` if `THUMB` is defined.
   - For upload text, write titles, a 2–3 sentence description, chapter times taken from the
     schedule's scene `abs` times, hashtags and tags.
9. **Deliver.** One short message:
   - what was made, with each video's length;
   - what changed;
   - honest caveats, e.g. estimated highlight timing, or a dropped Short line;
   - where the downloads went. Chrome's download folder; Istiak wants D:\ and Claude can't set it.

## Fixing one thing later
- **Wording of a line:**
  1. Edit `lines.py` and rerun `narration.py`.
  2. Upload the new `lines.json` to Colab.
  3. Regenerate only that line's voice. On ElevenLabs, generate the line again; `fetch_eleven`
     picks the newest take since `since`.
  4. Re-dump the timing, then reschedule, re-render, re-pack and re-assemble.

  Until the timing is refreshed, `schedule` prints a WARNING naming the edited line and estimates
  its timing.
- **Visual only:** re-render the affected scenes with `render s04 s05`, then pack and assemble.
  The voice doesn't change.
- **Subtitles only:** rerun `srt.py`.

## Rules that matter
- Never type passwords, API keys or tokens. Never approve permission prompts. Ask before any
  "Sign in with Google". The Colab secret `ELEVENLABS_API_KEY` is the user's to create.
- Every visual must be tied to the narration. No element appears long before its words, and every
  equation gets a highlight key.
- Show measurements and values when a point or quantity first appears. Use a grid
  (`R.GRID = True`) for geometry and graph proofs.
- Before the full render, draw stills at the busiest moments in both orientations and look at them.
  Render once.
- Normal voice speed. Eleven v4 has no speed control, and Edge's default `--rate=+0%` is normal.
