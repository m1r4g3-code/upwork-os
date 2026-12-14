"""Generate voiceover lines with ElevenLabs. Reads ELEVENLABS_API_KEY from .env, never prints it.
    python scripts/eleven_tts.py --script FILE.md --out DIR [--only a03 a07]
Lines in the script look like:  a01: text ...
"""
import argparse, json, os, re, sys, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOICE = "DbbNuBL7lf62XwY7arQb"   # Hugo - Serious and Professional (shared library)
SETTINGS = {"stability": 0.97, "similarity_boost": 0.92, "style": 0.37, "use_speaker_boost": True, "speed": 1.0}

def key():
    for l in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
        if l.startswith("ELEVENLABS_API_KEY="):
            return l.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("ELEVENLABS_API_KEY missing in .env")

def req(url, payload=None, method=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"),
                               headers={"xi-api-key": key(), "Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=180).read()

def ensure_voice():
    mine = json.loads(req("https://api.elevenlabs.io/v2/voices?page_size=100"))["voices"]
    if any(v["voice_id"] == VOICE for v in mine):
        return
    sv = json.loads(req("https://api.elevenlabs.io/v1/shared-voices?search=Hugo%20Serious&page_size=30"))["voices"]
    owner = next(v["public_owner_id"] for v in sv if v["voice_id"] == VOICE)
    req(f"https://api.elevenlabs.io/v1/voices/add/{owner}/{VOICE}", {"new_name": "Hugo - Serious and Professional"})
    print("voice added to the account")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True); ap.add_argument("--out", required=True); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    lines = re.findall(r"^(a\d\d): (.+)$", open(a.script, encoding="utf-8").read(), re.M)
    ensure_voice()
    os.makedirs(a.out, exist_ok=True)
    for lid, text in lines:
        if a.only and lid not in a.only:
            continue
        audio = req(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}?output_format=mp3_44100_128",
                    {"text": text, "model_id": "eleven_multilingual_v2", "voice_settings": SETTINGS})
        open(os.path.join(a.out, f"{lid}.mp3"), "wb").write(audio)
        print(lid, len(text), "chars", flush=True)

if __name__ == "__main__":
    main()
