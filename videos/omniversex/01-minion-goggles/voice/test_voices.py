"""Generate the same passage with several ElevenLabs voices and score each against the measured hit profile.
Target (median of 10 Shorts over 1M views, scripts/yt/voice_profile.py): pitch 5.3 st, range 13.3 st, 205 wpm,
~13.7 pauses/min, hook ~1.1x faster than the rest. Typical male narrator f0 130-145 Hz.
Usage: python test_voices.py [--takes N]
"""
import base64, json, os, re, sys, urllib.request, urllib.error, concurrent.futures as cf
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "scripts", "yt"))
from voice_profile import profile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
KEY = re.search(r"ELEVENLABS_API_KEY\s*=\s*(\S+)", open(os.path.join(ROOT, ".env"), encoding="utf-8").read()).group(1).strip("\"'")
OUT = os.path.join(os.path.dirname(__file__), "tests")
os.makedirs(OUT, exist_ok=True)

TEXT = ("Every Minion you have ever seen is wearing goggles. And nobody ever tells you why. "
        "Easy answer: Gru handed them out as lab safety gear. Makes sense. These guys set things on fire for fun.")
VOICES = {
    "brian": "nPczCjzI2devNBz1zQrb", "adam": "pNInz6obpgDQGcFmaJgB", "chris": "iP95p4xoKVk53GoZ742B",
    "eric": "cjVigY5qzO86Huf0OWal", "liam": "TX3LPaxmHKxFdv7VOQHJ", "roger": "CwhRBWXzGAHq8TQ4Fs17",
    "charlie": "IKne3meq5aSn9XLyUdCD", "callum": "N2lVS1w4EtoT3dr4eOWO",
}
SETTINGS = {"stability": 0.4, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}
if "--round2" in sys.argv:
    SETTINGS["speed"] = 1.1
    VOICES = {k: VOICES[k] for k in ("charlie", "liam", "chris", "roger")}
    OUT = OUT + "2"; os.makedirs(OUT, exist_ok=True)
TARGET = {"pitch_st": (5.3, 1.0), "range_st": (13.3, 3.0), "wpm": (205, 25), "pauses_pm": (13.7, 6), "hook_wpm_ratio": (1.1, 0.25)}


def tts(vid, name, take):
    body = json.dumps({"text": TEXT, "model_id": "eleven_multilingual_v2", "voice_settings": SETTINGS}).encode()
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128",
                                 data=body, headers={"xi-api-key": KEY, "Content-Type": "application/json"})
    import time
    for attempt in range(6):
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=120).read()); break
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 5: raise
            time.sleep(4 * (attempt + 1))
    base = os.path.join(OUT, f"{name}-{take}")
    open(base + ".mp3", "wb").write(base64.b64decode(r["audio_base64"]))
    al = r["alignment"]
    # characters -> words with start times
    words, cur, st = [], "", None
    for ch, t in zip(al["characters"], al["character_start_times_seconds"]):
        if ch.isspace():
            if cur: words.append((st, cur)); cur = ""
        else:
            if not cur: st = t
            cur += ch
    if cur: words.append((st, cur))
    os.system(f'ffmpeg -y -v error -i "{base}.mp3" -ac 1 -ar 16000 "{base}.wav"')
    p = profile(base + ".wav", words=words)
    if "--round2" in sys.argv:
        # cap every pause at ~0.22 s the way editors do, then re-measure on the trimmed take
        os.system(f'ffmpeg -y -v error -i "{base}.mp3" -af "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.22:stop_threshold=-45dB" "{base}-trim.mp3"')
        os.system(f'ffmpeg -y -v error -i "{base}-trim.mp3" -ac 1 -ar 16000 "{base}-trim.wav"')
        q = profile(base + "-trim.wav", text=TEXT)
        p["wpm_raw"], p["wpm"] = p["wpm"], q["wpm"]
        p["pauses_pm"] = None
    score = sum(abs((p.get(k) or v) - v) / tol for k, (v, tol) in TARGET.items())
    p.update({"voice": name, "take": take, "dist": round(score, 2), "f0_ok": 115 <= p["f0_hz"] <= 160})
    return p


def main():
    takes = int(sys.argv[sys.argv.index("--takes") + 1]) if "--takes" in sys.argv else 1
    jobs = [(vid, n, t) for n, vid in VOICES.items() for t in range(1, takes + 1)]
    with cf.ThreadPoolExecutor(2) as ex:
        res = list(ex.map(lambda j: tts(*j), jobs))
    res.sort(key=lambda r: r["dist"])
    json.dump(res, open(os.path.join(OUT, "scores.json"), "w"), indent=1)
    for r in res:
        print(f'{r["voice"]:8s} t{r["take"]} dist={r["dist"]:5.2f} f0={r["f0_hz"]:6.1f} pitch={r["pitch_st"]:.2f} range={r["range_st"]:.1f} '
              f'wpm={r["wpm"]} pauses={r.get("pauses_pm")} hook={r.get("hook_wpm_ratio")} energy={r["energy_db_std"]}')


if __name__ == "__main__":
    main()
