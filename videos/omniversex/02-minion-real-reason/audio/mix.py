"""Mix voice + music + sound design for Short 02 into mix.wav (same rules as Short 01 v6: 3 whooshes max).

Rules (from the measured Hidden Pixel edit + editor guides): each transition type has its own sound, sound matches the
movement, pops/clicks for graphics, glitch with RGB split, riser + impact for reveals, contrast instead of repetition.
Timing: shots.json, voice/words.json, edit/timeline.json (transition types, overlay times + types, fx events).
"""
import json, os, re, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(HERE)
KIT = os.path.join(P, "..", "_kit")
shots = {s["id"]: s for s in json.load(open(os.path.join(P, "shots.json"), encoding="utf-8"))}
words = json.load(open(os.path.join(P, "voice", "words.json")))
tlj = json.load(open(os.path.join(P, "edit", "timeline.json"), encoding="utf-8"))
TOTAL = max(s["start"] + s["dur"] for s in shots.values())


def f(name):
    p = os.path.join(KIT, "sfx", name if "." in name else name + ".wav")
    assert os.path.exists(p), p
    return p


# loudest moment of each file, so the peak lands on the event
PEAK = {"tvon": 0.01, "glitch": 0.15, "paper": 0.19, "deepwhoosh": 0.16, "swish": 0.04, "thud": 0.01, "roar": 0.13,
        "fire": 0.12, "drone": 0.6, "creep": 0.9, "ding": 0.01, "bounce": 0.01, "uiclick": 0.01, "impact": 0.11,
        "whoosh-2.mp3": 0.10, "swoosh-1.mp3": 0.21, "scratch-1.mp3": 0.07, "sig-2.mp3": 0.01, "crack-1.mp3": 0.02,
        "riser-2.mp3": 1.34, "impact-1.mp3": 0.70, "boom-2.mp3": 0.01, "click-1.mp3": 0.22, "bell-1.mp3": 0.01}


def word(token, after=0.0, edge="e"):
    for w in words:
        if w["s"] >= after and re.sub(r"[^a-z]", "", w["w"].lower()) == token:
            return w[edge]
    raise KeyError(token)


events = []
def add(name, t, v):
    events.append((f(name), t - PEAK.get(name, 0), v))

# opening
add("boom-2.mp3", 0.0, 0.55)
# transitions: one sound family per move
TR_SOUND = {"zoomblur": ("deepwhoosh", 0.6), "whip": ("swish", 0.6), "whipV": ("swish", 0.6),
            "smear": ("whoosh-2.mp3", 0.5), "spin": ("swoosh-1.mp3", 0.55), "punch": ("thud", 0.5)}
whooshy = []
for s in tlj["shots"]:
    if s["start"] < 0.05:
        continue
    if s["tr"] == "tv":
        add("tvon", s["start"], 0.5); add("glitch", s["start"] + 0.02, 0.55)
    elif s["tr"] == "punch" and s["id"] in ("C2", "C3", "C4", "H2", "H3", "H4"):
        add("thud", s["start"], 0.5)
    elif s["tr"] in TR_SOUND and s["tr"] != "punch":
        whooshy.append(s)
# v6 (user: frequent identical whooshes sounded robotic): 11 whooshes cut to 3, spread out,
# each a different sample, quieter. The other moves ride on the music.
WH_PICK = [("deepwhoosh", 0.38), ("swoosh-1.mp3", 0.34), ("whoosh-2.mp3", 0.30)]
keep = [whooshy[round(i * (len(whooshy) - 1) / 2)] for i in range(3)] if len(whooshy) >= 3 else whooshy
for (name, vol), s in zip(WH_PICK, keep):
    add(name, s["start"], vol)
for e in tlj["fx"]:
    if e["type"] == "paper":
        add("paper", e["t"] + 0.08, 0.85)
    pass  # key-word pulses play no tick (too busy)
# graphics: circles bounce in, arrows click in
for o in tlj["overlays"]:
    add("bounce" if o["type"] == "circle" else "uiclick", o["t"], 0.45 if o["type"] == "circle" else 0.5)
# dinosaur roar; signature sting after each "...Goggles." beat
add("roar", word("dinosaurs"), 0.4)
for sid in ("C3", "C5"):
    add("sig-2.mp3", word("goggles", shots[sid]["start"]) + 0.06, 0.6)
# fire / explosions
add("fire", shots["D2"]["start"], 0.45)
# "Except..." kills suspect 2: record scratch, comic stop
add("scratch-1.mp3", word("except", edge="s"), 0.5)
# into the dark: low drone under "Living in the dark"
events.append((f("drone"), shots["F4"]["start"] + 0.05, 0.32))
# the real why: riser into "sunglasses", sub drop on the word, sting in the pause after it
sg = word("sunglasses", edge="s")
add("riser-2.mp3", sg - 0.02, 0.3)
add("impact-1.mp3", sg, 0.6)
add("sig-2.mp3", word("sunglasses") + 0.08, 0.6)
# payoff: creepy swell into the darkest basement, sub drop on "basement"
add("creep", shots["H6"]["start"] + 0.9, 0.4)
add("impact-1.mp3", word("basement", edge="s"), 0.55)

MUSIC, MUSIC_START = os.path.join(KIT, "music", "warm-nights-slowed-reverb.wav"), 38.4   # "Warm Nights (Slowed + Reverb)" from the fuller section
inputs = ["-i", os.path.join(P, "voice", "vo.wav"), "-ss", str(MUSIC_START), "-i", MUSIC]
for path, _, _ in events:
    inputs += ["-i", path]
fc = [f"[0:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=whole_dur={TOTAL:.3f}[vo]",
      f"[1:a]atrim=0:{TOTAL:.3f},aformat=sample_rates=44100:channel_layouts=stereo,volume=0.36,"
      f"afade=t=in:st=0:d=0.3,afade=t=out:st={TOTAL - 0.8:.3f}:d=0.8[mu]"]
labels = ["[vo]", "[mu]"]
for i, (path, t, v) in enumerate(events):
    ms = int(round(max(0, t) * 1000))
    fc.append(f"[{i + 2}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={v},adelay={ms}|{ms}[e{i}]")
    labels.append(f"[e{i}]")
fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.2:LRA=9[out]")
out = os.path.join(HERE, "mix.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(fc), "-map", "[out]",
                "-ar", "44100", "-t", f"{TOTAL:.3f}", out], check=True)
kinds = {}
for path, _, _ in events:
    k = os.path.basename(path).split(".")[0].split("-")[0]; kinds[k] = kinds.get(k, 0) + 1
print(f"mix.wav {TOTAL:.2f}s, {len(events)} sound events, {len(kinds)} different sounds: {kinds}")
