"""Join the uploaded video parts, lay the voice clips on the schedule, and mux the final mp4s (in Colab).

    python assemble.py bn_h_full=RC_oscillator_16x9_bangla.mp4 bn_v_short=RC_oscillator_shorts_bangla.mp4

Needs, per tag: video_<tag>.mp4.partNN (or video_<tag>.mp4), schedule_<tag>.json, md5.json, and the
clips in vo_<lang>/ (lang comes from the schedule). Loudness is normalised to -16 LUFS.
Prints MADE ... and a CHK line per video: first speech onsets (compare with the schedule) and LUFS.
"""
import glob, hashlib, json, os, re, subprocess, sys, wave

import numpy as np

SR = 44100


def decode(mp3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def check(fn):
    log = subprocess.run(["ffmpeg", "-v", "info", "-t", "40", "-i", fn, "-af", "silencedetect=n=-40dB:d=0.25",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    ends = [round(float(x), 2) for x in re.findall(r"silence_end: ([0-9.]+)", log)][:6]
    ln = subprocess.run(["ffmpeg", "-v", "info", "-i", fn, "-af", "ebur128", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    lufs = re.findall(r"I:\s+(-?[0-9.]+) LUFS", ln)
    return ends, (lufs[-1] if lufs else None)


md5s = json.load(open("md5.json")) if os.path.exists("md5.json") else {}
for arg in sys.argv[1:]:
    tag, out = arg.split("=", 1)
    parts = sorted(glob.glob("video_%s.mp4.part*" % tag))
    video = "video_%s.mp4" % tag
    if parts:
        with open(video, "wb") as o:
            for p in parts:
                o.write(open(p, "rb").read())
    h = hashlib.md5(open(video, "rb").read()).hexdigest()
    ok = md5s.get(tag) in (None, h)
    print(tag, "video md5", "OK" if ok else "MISMATCH: upload the parts again")
    if not ok:
        continue
    sch = json.load(open("schedule_%s.json" % tag))
    total = sch["total"]
    n = int(round(total * SR))
    mix = np.zeros(n + SR * 3, dtype=np.float32)
    for cid, t in sch["clips"]:
        a = decode("vo_%s/%s.mp3" % (sch["lang"], cid))
        i = int(round(t * SR))
        mix[i:i + len(a)] += a
    mix = np.clip(mix[:n], -1, 1)
    wav = "voice_%s.wav" % tag
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k",
                    "-ar", "48000", "-t", "%.3f" % total, "-movflags", "+faststart", out], check=True)
    d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                        "-of", "compact", out], capture_output=True, text=True).stdout.split()
    print("MADE", out, "%.1f MB" % (os.path.getsize(out) / 1e6), " ".join(d))
    ends, lufs = check(out)
    first = [round(t, 2) for _, t in sch["clips"][:6]]
    print("CHK", tag, "speech_starts", ends, "planned", first, "LUFS", lufs)
