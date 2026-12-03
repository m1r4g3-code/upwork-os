"""Insert breathing room after chosen reveal words in vo.wav and shift words.json to match.
Reads the v1 files so it can be re-run safely. Usage: python add_pauses.py"""
import json, os, re, subprocess
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
SR = 44100
PAUSE = 0.35
# (word, occurrence) -> pause goes right after that word ends
AFTER = [("dinosaurs", 1), ("cavemen", 1), ("egypt", 1), ("goggles", 3), ("nope", 1), ("cracks", 1), ("glass", 2), ("minions", 2)]
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(H, "vo_v1.wav"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
a = np.frombuffer(raw, np.float32)
w = json.load(open(os.path.join(H, "words_v1.json")))
seen, cut_at = {}, []
for i, x in enumerate(w):
    k = re.sub(r"[^a-z]", "", x["w"].lower()); seen[k] = seen.get(k, 0) + 1
    if (k, seen[k]) in AFTER:
        # insert in the middle of the existing gap after the word
        t = (x["e"] + w[i + 1]["s"]) / 2 if i + 1 < len(w) else x["e"] + 0.05
        cut_at.append((t, i))
assert len(cut_at) == len(AFTER), cut_at
parts, pos, shift = [], 0, 0.0
for t, i in cut_at:
    n = int(t * SR); parts += [a[pos:n], np.zeros(int(PAUSE * SR), np.float32)]; pos = n
parts.append(a[pos:])
out = np.concatenate(parts)
for t, i in cut_at:
    for x in w[i + 1:]:
        x["s"] = round(x["s"] + PAUSE, 3); x["e"] = round(x["e"] + PAUSE, 3)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", os.path.join(H, "vo.wav")], input=out.tobytes())
json.dump(w, open(os.path.join(H, "words.json"), "w"), indent=0)
print(f"inserted {len(cut_at)} pauses of {PAUSE}s, new length {len(out) / SR:.2f}s")
