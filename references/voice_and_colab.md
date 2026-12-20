# Voice, Colab and download: the browser playbook

The Claude workspace cannot reach the Edge voice service or the ElevenLabs API, so voice work runs in
Google Colab (and on the ElevenLabs website), driven through Claude in Chrome. Load the
`chrome-browser` skill first. Load all the Chrome tools in one ToolSearch call:
tabs_context_mcp, navigate, computer, find, javascript_tool, browser_batch, file_upload, tabs_create_mcp.

## Safety: what Claude never does here
- Never types a password, an API key or a token. The user creates the Colab secret
  `ELEVENLABS_API_KEY` themselves and gives the notebook access to it. Code reads it with
  `userdata.get(...)`; Claude never prints it.
- If ElevenLabs or Colab shows a sign-in page, ask before clicking "Sign in with Google". Never type
  credentials. If Google asks for a password, the user does it.
- Never approve permission or access prompts for the user. That covers Colab's "Grant access" to a
  secret and the ElevenLabs key permission settings.
- In Colab's session manager, end only the sessions Claude started.

## Colab basics
- **Notebook.** Reuse the user's notebook that already has access to the `ELEVENLABS_API_KEY`
  secret. Ask the user if you don't know which one it is. Edge voices need no secret, so any
  notebook works for them.
- **Connect.** Click Connect (top right) and wait 30–60 s, until the RAM/Disk meter shows.
  - If it says "Too many sessions", open Manage sessions, end the old session Claude started
    (trash icon), close the dialog and Connect again.
  - If it hangs on "Connecting", reload the page and Connect again.
- **Files panel.** It's the folder icon in the left rail. The hidden upload input can be found with
  `find("hidden file upload input element in Files panel")` (a `file-input label "upload"`). Upload
  with `file_upload` (origin `https://colab.research.google.com`):
  - At most 3.8 MB per call.
  - Wait about 8 s between calls.
  - Files land in /content.
  - Big videos go up as the 3.6 MB `.partNN` files that `video.py pack` makes.
- **Setting a cell's code.** Typing loses indentation, so set it with JavaScript:
  `monaco.editor.getEditors().find(e => e.getValue().startsWith('<current first line>')).setValue('<code>')`
- **Running a cell.** Click the cell's run button (about x=455, y=204 for the first cell with the
  Files panel open; check with a screenshot). Ctrl+Enter is unreliable right after uploads.
- **Reading output.** Use `javascript_tool` on `document.body.innerText`. The tool truncates output
  at about 1000 characters:
  - Stash long text first: `window._x = ...; window._x.length`.
  - Then read it in `slice(0,850)`, `slice(850,1700)`, ... pieces.
  - If a result comes back as `[BLOCKED: Cookie/query string data]`, filter to the lines you need.
    Replace odd characters (`.replace(/[^\w .:|=,\-\[\]]/g,'_')`) and read again.
- **Shell commands.** IPython replaces `$name` in `!` commands with Python variables. Write loops in
  Python with `subprocess` instead of shell `$f` loops.
- **Time limits.** A JavaScript call must finish within about 45 s, so use separate wait actions.
- **Runtime resets.** The runtime resets after about 90 min idle, and /content is wiped.
  Re-upload the scripts if `ls` shows them gone.

## Getting the voice

### Bangla, premium (default): ElevenLabs website, voice "Mehedi – Calm Bangla Narrator"
On the Free plan, library voices are refused over the API (HTTP 402), so the lines are generated on
the website. The API key is used only to read History.

1. Open `https://elevenlabs.io/app/speech-synthesis/text-to-speech` in a new tab and screenshot it.
   If the page shows sign-in, see Safety above.
2. Set the voice:
   - Open the voice picker on the right panel, the "Voice" row.
   - Type `Mehedi` in the search box.
   - Hover the "Mehedi - Calm Bangla Narrator" row, then click **Use**.
3. Check the settings:
   - Model is **Eleven v4**.
   - Eleven v4 has no Speed slider, so it always speaks at normal speed. Don't hunt for one.
   - Leave Stability, Similarity, Clone strength and Audio effects as they are.
4. Note the start time: `javascript_tool` → `Math.floor(Date.now()/1000)`. That value is `since`.
5. Generate each line by itself, in order, with `browser_batch`, 4 lines per batch. Longer batches
   have dropped the connection. Per line:
   - Click the editor text (about 528,193).
   - Press `ctrl+a`.
   - Type the exact plain line from `voiceover_bn.txt`, without the number.
   - Press `ctrl+Return`.
   - Wait 10 s (12–13 s if the line is over ~110 characters).

   Each generation makes 2 takes and costs about 1 credit per character. Take a screenshot at the
   end of each batch.
6. In Colab:
   - Upload `lines.json`, `fetch_eleven.py` and `timing_dump.py`. Optionally also upload
     `ref_timing_bn.json` (a `timing_bn.json` from an Edge run of the same lines).
   - Run:
     ```python
     from google.colab import userdata
     import importlib, sys, os
     os.chdir("/content"); sys.path.insert(0, "/content")
     import fetch_eleven; importlib.reload(fetch_eleven)
     fetch_eleven.run(userdata.get("ELEVENLABS_API_KEY"), lang="bn", since=<start time - 60>)
     !python timing_dump.py bn
     ```
   - `FETCH_DONE` means all clips are there. If you see `FETCH_INCOMPLETE ['s03_c01']`, generate
     those lines again on the website, then rerun.
   - The note "exact alignment refused (401)" means the key lacks the Forced Alignment permission.
     Highlight times are then estimated, usually within a fraction of a second. If the user wants
     exact highlights, they can add that permission to the key themselves.
   - HTTP 401 on `/history` means the key lacks "Speech history: read". The user must add it.

### English: Edge `en-US-AndrewNeural` (free) in Colab
Upload `lines.json`, `voiceover_edge.py` and `timing_dump.py`, then run:
```
!pip -q install edge-tts
!python voiceover_edge.py --lang en
!python timing_dump.py en
```

### Free Bangla fallback: Edge `bn-BD-PradeepNeural`
Same as English, with `--lang bn`. The user thought Pradeep's Bangla wasn't good enough, so use it
only when asked for a free version. Its `timing_bn.json` is exact (word boundaries), so keep a copy
as `ref_timing_bn.json` for a later ElevenLabs run.

## Reading the timing back into the workspace
`timing_dump.py` prints one line `BEGIN{...}END`. Pull it out and save it:
```js
const t=document.body.innerText; const a=t.lastIndexOf('BEGIN{'), b=t.indexOf('END', a);
window._td=t.slice(a+5,b).replace(/\s*\n\s*/g,''); window._td.length
```
Then read `window._td.slice(0,850)`, `slice(850,1700)`, and so on. Paste the chunks together into
`PROJECT/timing_<lang>.json` with a quoted heredoc. Check that `json.load` works and that the clip
count equals the number of lines.

## Assembling and downloading
1. On the workspace side, for each tag (e.g. `bn_h_full`, `bn_v_short`), run `video.py pack`. That
   writes `up/`: the video parts, `md5.json` and the schedules.
2. Upload the `up/` files to Colab, one 3.6 MB part per call, with small files together. The voice
   clips are already in `vo_<lang>/` from the voice step. If the runtime reset, fetch them again.
3. Upload `assemble.py` and run:
   `!python assemble.py bn_h_full=<Topic>_16x9_bangla.mp4 bn_v_short=<Topic>_shorts_bangla.mp4`
   - It checks md5 and prints `MADE ...` and `CHK ... speech_starts [...] planned [...] LUFS -16`.
   - The onsets should match the planned times within about 0.1 s.
4. To download, click Refresh in the Files panel, right-click each mp4 and choose Download.
   - `files.download()` has been unreliable, so don't use it.
   - The user's request for the video files counts as permission to download them.
   - Chrome saves to its own download folder. The user wants files on D:\ but Claude can't set
     that, so say so and point to Chrome Settings → Downloads.
