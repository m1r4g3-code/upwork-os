"""Pull the sound effects out of a Short.

Usage: python scripts/yt/sfx_extract.py <no_vocals.wav> <out_dir> [--video v.mp4] [--words transcript.txt]
Input is the music+effects stem (run `python -m demucs --two-stems=vocals ...` first to remove the voice).

Steps
  1. Loudness envelope (10 ms). A sound effect is a jump of 6 dB or more above the local music bed (1.5 s median).
  2. Each event runs from its onset until it falls back near the bed (max 2.5 s).
  3. Each event gets a fingerprint (average log spectrum in 24 bands) and features: length, where its peak is,
     low-end share, brightness, noisiness. Events whose fingerprints match (cosine > 0.93) are the same sound.
  4. Labels from the shape: riser (builds to the end), impact (heavy low end, decays), whoosh (noisy, swells),
     pop/click (very short), ding (tonal and bright), glitch (stuttering), other.
  5. Writes out_dir/sfx-XX-<label>.wav (the loudest instance of each unique sound) and out_dir/sfx_timeline.json.
"""
import json, os, re, subprocess, sys
import numpy as np

SR = 44100
HOP = 441  # 10 ms


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def env_db(a):
    n = len(a) // HOP
    fr = a[: n * HOP].reshape(n, HOP)
    return 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-7)


def bands(seg):
    if len(seg) < 2048:
        seg = np.pad(seg, (0, 2048 - len(seg)))
    win = np.hanning(2048)
    fr = np.lib.stride_tricks.sliding_window_view(seg, 2048)[::512] * win
    sp = np.abs(np.fft.rfft(fr, axis=1)) + 1e-9
    freqs = np.fft.rfftfreq(2048, 1 / SR)
    edges = np.geomspace(40, 16000, 25)
    cols = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (freqs >= lo) & (freqs < hi)
        if not m.any():   # very narrow low bands: take the nearest bin
            m = np.zeros_like(freqs, bool); m[np.argmin(np.abs(freqs - (lo + hi) / 2))] = True
        cols.append(sp[:, m].mean(axis=1))
    B = np.array(cols).T
    return B, sp, freqs


def features(seg):
    B, sp, freqs = bands(seg)
    fp = np.log(B.mean(axis=0))
    fp = fp - fp.mean()
    total = sp.sum(axis=1)
    low = sp[:, freqs < 150].sum(axis=1) / total
    cent = (sp * freqs).sum(axis=1) / total
    flat = np.exp(np.log(sp).mean(axis=1)) / sp.mean(axis=1)
    e = 20 * np.log10(np.sqrt(np.convolve(seg ** 2, np.ones(HOP) / HOP, "same")) + 1e-7)
    peak_pos = float(np.argmax(e) / max(1, len(e)))
    # stutter: how many separate bursts inside the event
    above = e > e.max() - 10
    bursts = int(np.sum(np.diff(above.astype(int)) == 1))
    return fp, {"dur": round(len(seg) / SR, 2), "peak_pos": round(peak_pos, 2), "low": round(float(low.mean()), 2),
                "bright_hz": int(np.median(cent)), "noisy": round(float(np.median(flat)), 2), "bursts": bursts}


def label(f):
    if f["dur"] < 0.16:
        return "pop-click"
    if f["peak_pos"] > 0.6 and f["dur"] > 0.7:
        return "riser"
    if f["bursts"] >= 3 and f["dur"] < 1.0:
        return "glitch"
    if f["low"] > 0.35 and f["peak_pos"] < 0.4:
        return "impact"
    if f["noisy"] < 0.08 and f["bright_hz"] > 1500:
        return "ding"
    if f["noisy"] > 0.15:
        return "whoosh"
    return "other"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    words = []
    if "--words" in sys.argv:
        for line in open(sys.argv[sys.argv.index("--words") + 1], encoding="utf-8"):
            m = re.match(r"\[\s*([\d.]+)\]\s+(.*)", line.strip())
            if m: words.append((float(m.group(1)), m.group(2)))
    cuts = []
    if "--video" in sys.argv:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-i", sys.argv[sys.argv.index("--video") + 1], "-vf",
                            "select='gt(scene,0.28)',showinfo", "-an", "-f", "null", "-"], capture_output=True, text=True)
        cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    a = load(src)
    e = env_db(a)
    k = 150  # 1.5 s bed window
    bed = np.array([np.median(e[max(0, i - k // 2): i + k // 2]) for i in range(len(e))])
    rise = e - bed
    events, i = [], 0
    while i < len(e) - 2:
        if rise[i] > 6 and e[i] > -50 and (i == 0 or rise[i - 1] <= 6):
            st = max(0, i - 3)
            j = i
            while j < len(e) - 1 and (rise[j] > 2.5 or j - i < 5) and j - i < 250:
                j += 1
            events.append((st, j)); i = j
        else:
            i += 1
    # a riser starts quietly: extend start back while the level keeps climbing
    items = []
    for st, en in events:
        s0 = st
        while s0 > 0 and e[s0 - 1] < e[s0] - 0.3 and st - s0 < 150 and rise[s0 - 1] > 0:
            s0 -= 1
        seg = a[s0 * HOP: en * HOP]
        if len(seg) < SR * 0.04:
            continue
        fp, f = features(seg)
        f["t"] = round(s0 * HOP / SR, 2)
        f["level_db"] = round(float(e[s0:en].max()), 1)
        f["label"] = label(f)
        near_cut = min(cuts, key=lambda c: abs(c - f["t"])) if cuts else None
        f["on_cut"] = bool(near_cut is not None and abs(near_cut - f["t"]) < 0.15)
        w_before = [w for w in words if w[0] <= f["t"]]
        f["after_word"] = w_before[-1][1] if w_before else ""
        items.append((fp, seg, f))
    # group identical sounds
    groups = []
    for fp, seg, f in items:
        for g in groups:
            if f["label"] == g["label"] and float(np.dot(fp, g["fp"]) / (np.linalg.norm(fp) * np.linalg.norm(g["fp"]) + 1e-9)) > 0.93:
                g["uses"].append(f); break
        else:
            groups.append({"fp": fp, "label": f["label"], "uses": [f], "seg": seg})
        g = next(g for g in groups if f in g["uses"])
        if f["level_db"] >= max(u["level_db"] for u in g["uses"]):
            g["seg"] = seg
    for g in groups:
        ts = sorted(u["t"] for u in g["uses"])
        gaps = np.diff(ts)
        g["music_beat"] = bool(len(ts) >= 4 and np.std(gaps) / (np.mean(gaps) + 1e-9) < 0.35)
    summary = []
    for n, g in enumerate(sorted(groups, key=lambda g: g["uses"][0]["t"]), 1):
        name = f"sfx-{n:02d}-{g['label']}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", "afade=t=out:st=%.3f:d=0.04" % max(0, len(g["seg"]) / SR - 0.04), os.path.join(out, name)],
                       input=g["seg"].astype(np.float32).tobytes())
        summary.append({"file": name, "label": g["label"], "music_beat": g["music_beat"], "uses": len(g["uses"]), "times": [u["t"] for u in g["uses"]],
                        "dur": g["uses"][0]["dur"], "on_cut": sum(u["on_cut"] for u in g["uses"]),
                        "after_words": [u["after_word"] for u in g["uses"]], **{k: g["uses"][0][k] for k in ("low", "bright_hz", "noisy", "peak_pos")}})
    json.dump(summary, open(os.path.join(out, "sfx_timeline.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    total = sum(s["uses"] for s in summary)
    print(f"{total} sound effect hits, {len(summary)} unique sounds, {60 * total / (len(a) / SR):.1f} per minute")
    for s in summary:
        print(f'{s["file"]:22s} {"BEAT " if s["music_beat"] else ""}x{s["uses"]:<2d} {s["dur"]:4.2f}s on_cut {s["on_cut"]}/{s["uses"]}  at {s["times"][:8]}  after {s["after_words"][:4]}')


if __name__ == "__main__":
    main()
