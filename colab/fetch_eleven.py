"""Pull narration clips made on the ElevenLabs website from History into Colab, and time every highlight.

Why the website: on the Free plan, library voices (e.g. "Mehedi - Calm Bangla Narrator") are refused
over the API (HTTP 402), but the website can use them. The API key only needs to READ history.

In a Colab cell (the notebook must have access to the secret ELEVENLABS_API_KEY, added by the user):
    from google.colab import userdata
    import fetch_eleven
    fetch_eleven.run(userdata.get("ELEVENLABS_API_KEY"), lang="bn", since=<unix time before generating>)

Needs lines.json in the current folder. Optional ref_timing_<lang>.json (timing_<lang>.json from an
Edge run of the same lines): its word marks are stretched onto each ElevenLabs clip when exact
alignment is not available; without it the marks are spread by character weight.

Key permissions: "Speech history: read" is required. "Forced alignment" is optional (exact word
timing); without it the marks are estimated, which is usually within a fraction of a second.

Writes vo_<lang>/<clip>.mp3 + <clip>.json + settings.json (an older vo_<lang> is moved to vo_<lang>_old).
Then:  python timing_dump.py <lang>
"""
import difflib, json, os, re, shutil, subprocess

import requests

API = "https://api.elevenlabs.io/v1"
MARK = re.compile(r"\{([^:{}]+):([^{}]+)\}")


def parse(text):
    out, spans, pos = "", [], 0
    for m in MARK.finditer(text):
        out += text[pos:m.start()]
        a = len(out)
        out += m.group(2)
        spans.append((m.group(1).split("+"), a, len(out), m.group(2)))
        pos = m.end()
    out += text[pos:]
    return out, spans


def norm(s):
    return " ".join((s or "").split())


def item_text(i):
    """Website (v4) generations keep the text inside 'dialogue', not 'text'."""
    return i.get("text") or " ".join((x.get("text") or "") for x in (i.get("dialogue") or []))


def speech_bounds(mp3):
    """First and last moment of speech (silencedetect at -40 dB)."""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                               capture_output=True, text=True).stdout)
    log = subprocess.run(["ffmpeg", "-v", "info", "-i", mp3, "-af", "silencedetect=n=-40dB:d=0.12", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
    a = ends[0] if starts and starts[0] < 0.05 and ends else 0.0
    b = starts[-1] if starts and (not ends or starts[-1] > ends[-1]) else dur
    return a, b, dur


def char_weights(plain):
    return [7.0 if ch in "।.?!:" else 4.0 if ch == "," else 0.8 if ch == " " else 1.0 for ch in plain]


def times_from_chars(plain, chars):
    joined = "".join(c["text"] for c in chars)
    res = {}
    for a, b, n in difflib.SequenceMatcher(None, plain, joined, autojunk=False).get_matching_blocks():
        for k in range(n):
            res[a + k] = (chars[b + k]["start"], chars[b + k]["end"])
    return res


def marks_from_chars(plain, spans, ct):
    words, pos = [], 0
    for w in plain.split():
        a = plain.index(w, pos); b = a + len(w); pos = b
        ts = [ct[k] for k in range(a, b) if k in ct]
        if ts:
            words.append({"text": w, "start": round(min(t[0] for t in ts), 3), "end": round(max(t[1] for t in ts), 3)})
    marks = []
    for keys, s, e, wtxt in spans:
        ts = [ct[k] for k in range(s, e) if k in ct]
        if ts:
            marks.append({"keys": keys, "start": round(min(t[0] for t in ts), 3), "end": round(max(t[1] for t in ts), 3),
                          "words": wtxt})
    return words, marks


def history(H):
    items, after = [], None
    while True:
        p = {"page_size": 100}
        if after:
            p["start_after_history_item_id"] = after
        r = requests.get(API + "/history", headers=H, params=p, timeout=60); r.raise_for_status(); d = r.json()
        items += d.get("history", [])
        if not d.get("has_more"):
            return items
        after = d.get("last_history_item_id")


def run(key, lang="bn", since=0, voice_name="Mehedi - Calm Bangla Narrator", lines="lines.json"):
    H = {"xi-api-key": key}
    items = history(H)
    print("history items:", len(items))
    rows = json.load(open(lines, encoding="utf-8"))["lines"][lang]
    ref_fn = "ref_timing_%s.json" % lang
    ref = json.load(open(ref_fn, encoding="utf-8"))["clips"] if os.path.exists(ref_fn) else {}
    new = "vo_%s_new" % lang
    os.makedirs(new, exist_ok=True)
    missing, exact, est = [], 0, 0
    for cid, text in rows:
        plain, spans = parse(text)
        cand = sorted([i for i in items if norm(item_text(i)) == norm(plain) and i.get("date_unix", 0) >= since],
                      key=lambda i: i.get("date_unix", 0))
        if not cand:
            missing.append(cid); continue
        mp3 = os.path.join(new, cid + ".mp3")
        a = requests.get(API + "/history/%s/audio" % cand[-1]["history_item_id"], headers=H, timeout=60)
        a.raise_for_status(); open(mp3, "wb").write(a.content)
        words = marks = None
        with open(mp3, "rb") as f:
            r = requests.post(API + "/forced-alignment", headers=H, files={"file": (cid + ".mp3", f, "audio/mpeg")},
                              data={"text": plain}, timeout=180)
        if r.status_code == 200:
            ct = times_from_chars(plain, r.json().get("characters", []))
            if ct:
                words, marks = marks_from_chars(plain, spans, ct); exact += 1
        elif exact == 0 and est == 0:
            print("  exact alignment refused (%d); estimating marks" % r.status_code)
        estimated = False
        if words is None:
            b0, b1, _ = speech_bounds(mp3)
            if cid in ref:  # stretch the Edge marks of the same sentence onto this clip's speech span
                rc = ref[cid]; a0, a1 = rc["w0"], rc["w1"]
                k = (b1 - b0) / max(0.05, a1 - a0)
                marks = [{"keys": kk.split("+"), "start": round(b0 + (s0 - a0) * k, 3),
                          "end": round(b0 + (e0 - a0) * k, 3), "words": ""} for kk, s0, e0 in rc["m"]]
            else:  # spread by character weight over the speech span
                w = char_weights(plain); tot = sum(w) or 1; cum = [0.0]
                for x in w:
                    cum.append(cum[-1] + x)
                tt = lambda q: round(b0 + (b1 - b0) * cum[q] / tot, 3)  # noqa: E731
                marks = [{"keys": keys, "start": tt(s), "end": tt(e), "words": wt} for keys, s, e, wt in spans]
            words = [{"text": plain, "start": round(b0, 3), "end": round(b1, 3)}]
            est += 1; estimated = True
        json.dump({"id": cid, "text": plain, "words": words, "marks": marks, "estimated": estimated},
                  open(os.path.join(new, cid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"voice": "elevenlabs:" + voice_name, "rate": "+0%", "pitch": "+0Hz"},
              open(os.path.join(new, "settings.json"), "w"))
    print("missing:", missing, "| aligned exactly:", exact, "| estimated:", est)
    if missing:
        print("FETCH_INCOMPLETE  (generate these lines on the website with exactly this text, then run again)")
        return missing
    final = "vo_%s" % lang
    if os.path.exists(final):
        shutil.rmtree(final + "_old", ignore_errors=True); shutil.move(final, final + "_old")
    shutil.move(new, final)
    print("FETCH_DONE")
    return []
