"""Generate sound effects with ElevenLabs (text to sound). Reads ELEVENLABS_API_KEY from .env, never prints it.
    python scripts/eleven_sfx.py --out DIR --name NAME --prompt "..." --seconds 1.5 [--takes 3] [--influence 0.6]
Writes DIR/NAME-1.mp3, NAME-2.mp3 ... (one request per take)."""
import argparse, json, os, sys, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def key():
    for l in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
        if l.strip().startswith("ELEVENLABS_API_KEY"):
            return l.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("ELEVENLABS_API_KEY missing in .env")


def gen(prompt, seconds, influence):
    body = json.dumps({"text": prompt, "duration_seconds": seconds, "prompt_influence": influence}).encode()
    r = urllib.request.Request("https://api.elevenlabs.io/v1/sound-generation", data=body, method="POST",
                               headers={"xi-api-key": key(), "Content-Type": "application/json", "Accept": "audio/mpeg"})
    return urllib.request.urlopen(r, timeout=180).read()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--name", required=True); ap.add_argument("--prompt", required=True)
    ap.add_argument("--seconds", type=float, default=1.5); ap.add_argument("--takes", type=int, default=3); ap.add_argument("--influence", type=float, default=0.6)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    for i in range(1, a.takes + 1):
        try:
            data = gen(a.prompt, a.seconds, a.influence)
            p = os.path.join(a.out, f"{a.name}-{i}.mp3"); open(p, "wb").write(data); print("ok", p, len(data))
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, e.read()[:300].decode("utf-8", "replace")); sys.exit(1)
