"""Compact timing of the clips in vo_<lang>/ -> timing_<lang>.json, also printed as one line BEGIN{...}END.

    python timing_dump.py bn [en]

Read the printed line back from the Colab page (document.body.innerText, in chunks of ~850
characters) and save it as timing_<lang>.json in the project folder.
Per clip: d = file length, w0/w1 = first/last spoken moment, m = [[keys, start, end], ...] (seconds in the clip).
"""
import glob, json, os, subprocess, sys


def dur(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return round(float(out), 3)


for lang in sys.argv[1:]:
    folder = "vo_%s" % lang
    clips = {}
    for js in sorted(glob.glob(os.path.join(folder, "s[0-9][0-9]_c[0-9][0-9].json"))):
        d = json.load(open(js, encoding="utf-8"))
        cid = d["id"]
        w = d.get("words") or []
        clips[cid] = {
            "n": len(d.get("text", "")),  # spoken characters: lets the engine spot edited lines
            "d": dur(os.path.join(folder, cid + ".mp3")),
            "w0": round(w[0]["start"], 3) if w else 0.0,
            "w1": round(w[-1]["end"], 3) if w else 0.0,
            "est": d.get("estimated", False),
            "m": [["+".join(m["keys"]), round(m["start"], 3), round(m["end"], 3)] for m in d["marks"]],
        }
    res = {"lang": lang, "voice": json.load(open(os.path.join(folder, "settings.json")))["voice"], "clips": clips}
    s = json.dumps(res, separators=(",", ":"), ensure_ascii=True)
    open("timing_%s.json" % lang, "w").write(s)
    print("clips:", len(clips), "speech s: %.1f" % sum(c["d"] for c in clips.values()))
    print("BEGIN" + s + "END")
