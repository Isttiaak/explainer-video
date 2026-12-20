"""Narration helpers: highlight markup, estimated timing, and the files the voice step needs.

lines.py (in the project folder) holds the narration:
    TITLE  = "RC phase-shift oscillator"
    SCENES = {"s01": "প্রশ্ন", ...}
    LINES  = {"bn": [("s01_c01", "এবারের প্রশ্নটা একটা {osc:আর সি ফেজ শিফট অসিলেটর} নিয়ে।"), ...],
              "en": [...]}            # same clip ids in every language
    TIDY   = [("টুয়েন্টি নাইন", "29"), ...]          # optional: spoken -> written swaps for subtitles
    TIDY_RE = [(r"(?<![^\\s,(])এফ(?=[\\s,।])", "f")]   # optional regex swaps, applied after TIDY

Words inside {KEY:...} light up on screen while they are spoken. Several keys: {a+b:...}.

CLI (run from anywhere):
    python narration.py PROJECT_DIR
        -> PROJECT_DIR/lines.json               (upload to Colab: the voice scripts read it)
        -> PROJECT_DIR/voiceover_<lang>.txt     (numbered lines to paste into ElevenLabs)
        -> prints clip count, characters and an estimated length per language
"""
import importlib.util, json, os, re, sys

MARK = re.compile(r"\{([^:{}]+):([^{}]+)\}")
RATE = {"bn": 14.5, "en": 15.0}  # spoken characters per second (Mehedi ~14.5, Andrew ~15)


def parse(text):
    """Spoken text and the highlight spans [(keys, start_char, end_char)]."""
    out, spans, pos = "", [], 0
    for m in MARK.finditer(text):
        out += text[pos:m.start()]
        a = len(out)
        out += m.group(2)
        spans.append((m.group(1).split("+"), a, len(out)))
        pos = m.end()
    out += text[pos:]
    return out, spans


def char_weights(plain):
    """Speaking weight per character: pauses after punctuation take extra time."""
    w = []
    for ch in plain:
        if ch in "।.?!:":
            w.append(7.0)
        elif ch == ",":
            w.append(4.0)
        elif ch == " ":
            w.append(0.8)
        else:
            w.append(1.0)
    return w


def estimate(plain, spans, dur, lead=0.0, tail=0.0):
    """Mark times spread over the clip in proportion to the weighted characters."""
    w = char_weights(plain)
    tot = sum(w) or 1.0
    cum = [0.0]
    for x in w:
        cum.append(cum[-1] + x)
    span = max(0.1, dur - lead - tail)
    t = lambda k: round(lead + span * cum[k] / tot, 3)  # noqa: E731
    return [{"keys": keys, "start": t(a), "end": t(b)} for keys, a, b in spans]


def load_lines(project):
    fn = os.path.join(project, "lines.py")
    spec = importlib.util.spec_from_file_location("lines_%d" % abs(hash(fn)), fn)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def export_lines_json(L, path):
    data = {"title": getattr(L, "TITLE", ""), "scenes": L.SCENES,
            "lines": {lang: [[c, t] for c, t in rows] for lang, rows in L.LINES.items()}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def export_eleven_script(L, lang, path):
    rows = L.LINES[lang]
    total = 0
    with open(path, "w", encoding="utf-8") as f:
        title = getattr(L, "TITLE", "Explainer video")
        f.write("%s - %s VOICEOVER FOR ELEVENLABS\n" % (title.upper(), {"bn": "BANGLA", "en": "ENGLISH"}.get(lang, lang)))
        f.write("=" * 62 + "\n\n")
        f.write("Voice: %s      Model: Eleven v4 (default settings, normal speed)\n\n"
                % ("Mehedi - Calm Bangla Narrator" if lang == "bn" else "any English narrator"))
        f.write("Paste ONE numbered line at a time, in order, and generate. Paste only the text, not the number.\n")
        f.write("Keep the wording exactly as written so the on-screen highlights line up.\n")
        cur = None
        for i, (cid, text) in enumerate(rows, 1):
            if cid[:3] != cur:
                cur = cid[:3]
                f.write("\n---- Scene %d: %s ----\n\n" % (int(cur[1:]), L.SCENES.get(cur, "")))
            plain, _ = parse(text)
            total += len(plain)
            f.write("%02d   %s\n\n" % (i, plain))
        f.write("\n(%d lines, %d characters, about %d ElevenLabs credits)\n" % (len(rows), total, total))
    return total


def check(L):
    """Problems that would break timing or highlights, as a list of strings."""
    probs = []
    langs = list(L.LINES)
    ids0 = [c for c, _ in L.LINES[langs[0]]]
    for lang in langs:
        ids = [c for c, _ in L.LINES[lang]]
        if ids != sorted(ids) or len(set(ids)) != len(ids):
            probs.append("%s: clip ids must be unique and in order (s01_c01, s01_c02, ...)" % lang)
        if ids != ids0:
            probs.append("%s: clip ids differ from %s (use the same ids in every language)" % (lang, langs[0]))
        for cid, text in L.LINES[lang]:
            if not re.fullmatch(r"s\d\d_c\d\d", cid):
                probs.append("%s %s: id must look like s01_c01" % (lang, cid))
            if cid[:3] not in L.SCENES:
                probs.append("%s %s: scene %s missing from SCENES" % (lang, cid, cid[:3]))
            if text.count("{") != text.count("}") or len(MARK.findall(text)) != text.count("{"):
                probs.append("%s %s: broken {KEY:words} markup" % (lang, cid))
    return probs


if __name__ == "__main__":
    project = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    L = load_lines(project)
    for p in check(L):
        print("PROBLEM:", p)
    export_lines_json(L, os.path.join(project, "lines.json"))
    for lang, rows in L.LINES.items():
        n = export_eleven_script(L, lang, os.path.join(project, "voiceover_%s.txt" % lang))
        speech = sum(len(parse(t)[0]) for _, t in rows) / RATE.get(lang, 14.5)
        est = speech + len(rows) * 0.35 + len(L.SCENES) * 1.2
        print("%s: %d clips, %d chars, about %d:%02d long" % (lang, len(rows), n, est // 60, est % 60))
    print("wrote lines.json and voiceover_<lang>.txt in", project)
