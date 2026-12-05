"""Full voiceover for Short 03 (2026-12-05: speed 1.0 body / 1.1 hook to land near the hits' ~176-185 wpm; Shorts 01-02 ran ~199) with Liam (take profile chosen 2026-12-03).
Per beat: 3 takes -> keep the one closest to the hit profile -> trim pauses to 0.2 s using the word alignment.
Then joins beats and writes vo.wav, vo.mp3 and words.json (global word times) for re-timing the edit.
"""
import base64, json, os, re, sys, time, subprocess, urllib.request, urllib.error, concurrent.futures as cf
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "yt"))
from voice_profile import profile

KEY = re.search(r"ELEVENLABS_API_KEY\s*=\s*(\S+)", open(os.path.join(ROOT, ".env"), encoding="utf-8").read()).group(1).strip("\"'")
VOICE = "TX3LPaxmHKxFdv7VOQHJ"   # Liam
BASE = {"stability": 0.4, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True, "speed": 1.0}
TARGET = {"pitch_st": (5.3, 1.0), "range_st": (13.3, 3.0)}
GAP = 0.2          # max pause inside a beat
BEAT_GAP = 0.16    # silence between beats
SR = 44100
OUT = os.path.join(HERE, "vo")
os.makedirs(OUT, exist_ok=True)

shots = json.load(open(os.path.join(HERE, "..", "shots.json"), encoding="utf-8"))
beats = []
for s in shots:
    if beats and beats[-1]["beat"] == s["beat"]:
        beats[-1]["text"] += " " + s["line"]
    else:
        beats.append({"beat": s["beat"], "text": s["line"]})


def call(text, prev, nxt, speed):
    vs = dict(BASE, speed=speed)
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2", "voice_settings": vs,
                       "previous_text": prev, "next_text": nxt}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps?output_format=mp3_44100_128",
                                 data=body, headers={"xi-api-key": KEY, "Content-Type": "application/json"})
    for a in range(8):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=120).read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or a == 7: raise
            time.sleep(4 * (a + 1))


def decode(mp3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def words_of(al):
    ws, cur, st, en = [], "", None, None
    for ch, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur: ws.append([cur, st, en]); cur = ""
        else:
            if not cur: st = a
            cur += ch
            if ch.isalnum() or ch == "'":   # punctuation carries the following silence; end the word on its last letter
                en = b
    if cur: ws.append([cur, st, en])
    return ws


def trim(audio, ws):
    """Shorten every gap between words to GAP. Returns new audio and re-timed words."""
    out, new, t_out, pos = [], [], 0.0, 0
    lead = max(0.0, ws[0][1] - 0.04)
    pos = int(lead * SR)
    for i, (w, a, b) in enumerate(ws):
        # speech of this word
        seg_end = b
        if i + 1 < len(ws):
            gap = ws[i + 1][1] - b
            keep = min(gap, GAP)
            seg_end = b + keep / 2
        else:
            seg_end = min(len(audio) / SR, b + 0.12)
        start_t = t_out + (a - pos / SR)
        piece = audio[pos:int(seg_end * SR)]
        out.append(piece)
        new.append([w, round(start_t, 3), round(start_t + (b - a), 3)])
        t_out += len(piece) / SR
        if i + 1 < len(ws):
            gap = ws[i + 1][1] - b
            keep = min(gap, GAP)
            pos = int((ws[i + 1][1] - keep / 2) * SR)
    return np.concatenate(out), new


def take(bi, k):
    b = beats[bi]
    prev = " ".join(x["text"] for x in beats[max(0, bi - 2):bi])
    nxt = beats[bi + 1]["text"] if bi + 1 < len(beats) else ""
    speed = 1.1 if b["beat"].startswith("1") else 1.0
    r = call(b["text"], prev, nxt, speed)
    mp3 = os.path.join(OUT, f"b{bi:02d}-t{k}.mp3")
    open(mp3, "wb").write(base64.b64decode(r["audio_base64"]))
    audio = decode(mp3)
    ws = words_of(r["alignment"])
    a2, ws2 = trim(audio, ws)
    wav = os.path.join(OUT, f"b{bi:02d}-t{k}-trim.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", wav], input=a2.tobytes())
    p = profile(wav, text=b["text"])
    dist = sum(abs(p[key] - v) / tol for key, (v, tol) in TARGET.items())
    return {"beat": bi, "take": k, "dist": round(dist, 2), "wav": wav, "words": ws2, "dur": len(a2) / SR, **p}


def main():
    jobs = [(bi, k) for bi in range(len(beats)) for k in (1, 2, 3)]
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda j: take(*j), jobs))
    best = {}
    for r in res:
        if r["beat"] not in best or r["dist"] < best[r["beat"]]["dist"]:
            best[r["beat"]] = r
    # top-up: weak beats get more takes (up to 9) until one is close to the hit profile
    for rnd in (4, 7):
        weak = [bi for bi in range(len(beats)) if best[bi]["dist"] > 1.5]
        if not weak: break
        more = [(bi, k) for bi in weak for k in range(rnd, rnd + 3)]
        with cf.ThreadPoolExecutor(2) as ex:
            extra = list(ex.map(lambda j: take(*j), more))
        res += extra
        for r in extra:
            if r["dist"] < best[r["beat"]]["dist"]:
                best[r["beat"]] = r
    full, words, t = [], [], 0.0
    for bi in range(len(beats)):
        r = best[bi]
        a = decode(r["wav"])
        for w, s, e in r["words"]:
            words.append({"w": w, "s": round(t + s, 3), "e": round(t + e, 3), "beat": bi})
        full.append(a); t += len(a) / SR
        if bi + 1 < len(beats):
            full.append(np.zeros(int(BEAT_GAP * SR), dtype=np.float32)); t += BEAT_GAP
        print(f'beat {bi} {beats[bi]["beat"]:12s} take {r["take"]} dist {r["dist"]} pitch {r["pitch_st"]} range {r["range_st"]} '
              f'wpm {r["wpm"]} dur {r["dur"]:.2f}  | others: ' + ", ".join(f't{x["take"]}={x["dist"]}' for x in res if x["beat"] == bi))
    audio = np.concatenate(full)
    wav = os.path.join(HERE, "vo.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=7", "-ar", str(SR), wav], input=audio.tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-b:a", "192k", os.path.join(HERE, "vo.mp3")])
    json.dump(words, open(os.path.join(HERE, "words.json"), "w"), indent=0)
    p = profile(wav, text=" ".join(b["text"] for b in beats))
    print(f"TOTAL {t:.2f}s  {len(words)} words  full-take profile: {p}")


if __name__ == "__main__":
    main()
