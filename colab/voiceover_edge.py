#!/usr/bin/env python3
"""Free narration with Microsoft Edge neural voices, one clip per line, with word timings.

Runs in Google Colab (the Claude workspace cannot reach the Edge voice service), or on any PC:
    pip install edge-tts
    python voiceover_edge.py --lang en                 # en-US-AndrewNeural
    python voiceover_edge.py --lang bn                 # bn-BD-PradeepNeural (free Bangla fallback)
    python voiceover_edge.py --lang bn --rate=-8%      # slower
    python voiceover_edge.py --lang bn --only s05 s07_c02 --force    # redo some clips
    python voiceover_edge.py --list-voices --lang bn

Reads lines.json (made by engine/narration.py) from the current folder.
Writes vo_<lang>/<clip>.mp3 + <clip>.json (words and highlight marks) + settings.json.
Then:  python timing_dump.py <lang>

edge-tts uses the read-aloud service built into Microsoft Edge: free but unofficial, so it can
change or stop working; fine for classroom videos.
"""
import argparse, asyncio, json, os, re, shutil, sys, time

try:
    import edge_tts
except ImportError:
    sys.exit("edge-tts is not installed. Run:  pip install edge-tts")

MARK = re.compile(r"\{([^:{}]+):([^{}]+)\}")
DEFAULT_VOICE = {"bn": "bn-BD-PradeepNeural", "en": "en-US-AndrewNeural"}


def parse(text):
    """Spoken text and highlight spans [(keys, start_char, end_char, words)]."""
    out, spans, pos = "", [], 0
    for m in MARK.finditer(text):
        out += text[pos:m.start()]
        a = len(out)
        out += m.group(2)
        spans.append((m.group(1).split("+"), a, len(out), m.group(2)))
        pos = m.end()
    out += text[pos:]
    return out, spans


def char_times_from_words(plain, words):
    """Give every character covered by a spoken word that word's (start, end) seconds."""
    res, pos = {}, 0
    for w in words:
        t = w["text"].strip()
        if not t:
            continue
        k = plain.find(t, pos)
        if k < 0 or k - pos > 40:  # not found nearby: skip this word rather than jump ahead
            continue
        for i in range(k, k + len(t)):
            res[i] = (w["start"], w["end"])
        pos = k + len(t)
    return res


async def synth(plain, voice, rate, pitch, mp3_path):
    com = edge_tts.Communicate(plain, voice, rate=rate, pitch=pitch, boundary="WordBoundary")
    words = []
    with open(mp3_path + ".part", "wb") as f:
        async for ch in com.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                s = ch["offset"] / 1e7
                words.append({"text": ch["text"], "start": s, "end": s + ch["duration"] / 1e7})
    os.replace(mp3_path + ".part", mp3_path)
    return words


def make_clip(cid, text, voice, rate, pitch, out):
    plain, spans = parse(text)
    mp3 = os.path.join(out, cid + ".mp3")
    for attempt in range(5):
        try:
            words = asyncio.run(synth(plain, voice, rate, pitch, mp3))
            break
        except Exception as e:  # network hiccups, throttling
            wait = 3 * (attempt + 1)
            print("   problem: %s — retrying in %ds" % (str(e)[:120], wait))
            time.sleep(wait)
    else:
        raise RuntimeError("could not make %s" % cid)
    ct = char_times_from_words(plain, words)
    estimated = False
    if not ct:  # no word timings came back: estimate from position in the line
        estimated = True
        dur = os.path.getsize(mp3) * 8 / 48000.0  # Edge sends 48 kbit/s mp3
        n = max(1, len(plain))
        ct = {i: (dur * i / n, dur * (i + 1) / n) for i in range(len(plain))}
    marks = []
    for keys, s, e, w in spans:
        ts = [ct[i] for i in range(s, e) if i in ct]
        if ts:
            marks.append({"keys": keys, "start": min(t[0] for t in ts), "end": max(t[1] for t in ts), "words": w})
        else:
            print("   note: no timing for highlight", "+".join(keys))
    with open(os.path.join(out, cid + ".json"), "w", encoding="utf-8") as f:
        json.dump({"id": cid, "text": plain, "voice": voice, "rate": rate, "estimated": estimated,
                   "marks": marks, "words": words}, f, ensure_ascii=False, indent=1)
    return len(words), estimated


async def show_voices(lang):
    for v in await edge_tts.list_voices():
        if v["Locale"].lower().startswith(lang):
            print("%-34s %-7s %s" % (v["ShortName"], v["Gender"], v["Locale"]))


def main():
    p = argparse.ArgumentParser(description="Free Edge-voice narration, one clip per line.")
    p.add_argument("--lang", choices=["bn", "en"], default="bn")
    p.add_argument("--voice", help="e.g. bn-BD-PradeepNeural, bn-BD-NabanitaNeural, en-US-AndrewNeural")
    p.add_argument("--rate", default="+0%", help="speed, e.g. -8%% or +5%%")
    p.add_argument("--pitch", default="+0Hz", help="e.g. -2Hz")
    p.add_argument("--only", nargs="*", help="clip ids or prefixes, e.g. s06 s07_c02")
    p.add_argument("--force", action="store_true", help="remake clips that already exist")
    p.add_argument("--lines", default="lines.json")
    p.add_argument("--zip", action="store_true", help="also zip the folder (for running on a PC)")
    p.add_argument("--list-voices", action="store_true")
    a = p.parse_args()
    if a.list_voices:
        asyncio.run(show_voices(a.lang)); return
    rows = json.load(open(a.lines, encoding="utf-8"))["lines"][a.lang]
    voice = a.voice or DEFAULT_VOICE[a.lang]
    out = "vo_%s" % a.lang
    os.makedirs(out, exist_ok=True)
    sel = [(c, t) for c, t in rows if not a.only or any(c.startswith(o) for o in a.only)]
    print("Voice %s, rate %s — %d clips into %s/" % (voice, a.rate, len(sel), out))
    est_any = False
    for cid, text in sel:
        if not a.force and all(os.path.exists(os.path.join(out, cid + x)) for x in (".mp3", ".json")):
            print(cid, "exists, skipped"); continue
        print(cid, "...", parse(text)[0][:55])
        _, est = make_clip(cid, text, voice, a.rate, a.pitch, out)
        est_any |= est
    with open(os.path.join(out, "settings.json"), "w") as f:
        json.dump({"lang": a.lang, "voice": voice, "rate": a.rate, "pitch": a.pitch}, f, indent=1)
    if a.zip:
        print("zip:", shutil.make_archive(out, "zip", out))
    if est_any:
        print("Some clips had no word timings; their highlights will be approximate.")
    print("EDGE_DONE")


if __name__ == "__main__":
    main()
