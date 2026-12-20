"""Subtitles (.srt) for every schedule in a project, timed to the real clips.

    python srt.py PROJECT_DIR

Reads lines.py (LINES, optional TIDY / TIDY_RE), timing_<lang>.json and schedule_<tag>.json;
writes subtitles_<tag>.srt. Long lines are split at sentence ends, then at commas
(70 characters a cue for 16:9, 42 for vertical), and each piece gets a share of its clip's time.
TIDY turns spoken words back into symbols: ("টুয়েন্টি নাইন", "29"), ("আর এফ", "Rf"), ...
Put longer phrases first: they are replaced in order.
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import narration  # noqa: E402


def fmt(t):
    ms = int(round(max(0.0, t) * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def pieces(text, maxlen):
    out = []
    for sent in re.split(r"(?<=[।?!.])\s+", text.strip()):
        if len(sent) <= maxlen:
            out.append(sent); continue
        cur = ""
        for part in re.split(r"(?<=,)\s+", sent):
            if cur and len(cur) + 1 + len(part) > maxlen:
                out.append(cur); cur = part
            else:
                cur = (cur + " " + part).strip()
        if cur:
            out.append(cur)
    return [p for p in out if p]


def make(project):
    L = narration.load_lines(project)
    tidy, tidy_re = getattr(L, "TIDY", []), getattr(L, "TIDY_RE", [])

    def clean(s):
        for a, b in tidy:
            s = s.replace(a, b)
        for pat, rep in tidy_re:
            s = re.sub(pat, rep, s)
        return s

    made = []
    for sf in sorted(glob.glob(os.path.join(project, "schedule_*.json"))):
        sch = json.load(open(sf))
        tag, lang = sch["tag"], sch["lang"]
        tfn = os.path.join(project, "timing_%s.json" % lang)
        tm = json.load(open(tfn, encoding="utf-8"))["clips"] if os.path.exists(tfn) else {}
        text = {c: clean(narration.parse(t)[0]) for c, t in L.LINES[lang]}
        maxlen = 42 if "_v_" in tag else 70
        cues = []
        for cid, t0 in sch["clips"]:
            if cid in tm:
                a, b = t0 + tm[cid]["w0"], t0 + tm[cid]["w1"]
            else:  # no real timing yet: use the schedule's own clip end
                sc = [s for s in sch["scenes"] if cid in s["clips"]][0]
                a, b = t0, t0 + sc["clips"][cid]["e"] - sc["clips"][cid]["t"]
            ps = pieces(text[cid], maxlen); tot = sum(len(p) for p in ps) or 1; x = a
            for p in ps:
                dt = (b - a) * len(p) / tot; cues.append((x, x + dt, p)); x += dt
        out = os.path.join(project, "subtitles_%s.srt" % tag)
        with open(out, "w", encoding="utf-8") as f:
            for i, (a, b, p) in enumerate(cues, 1):
                f.write("%d\n%s --> %s\n%s\n\n" % (i, fmt(a), fmt(b - 0.02), p))
        made.append((out, len(cues)))
        print(os.path.basename(out), len(cues), "cues")
    return made


if __name__ == "__main__":
    make(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "."))
