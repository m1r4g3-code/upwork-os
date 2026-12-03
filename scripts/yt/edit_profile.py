"""Measure the editing of a Short: transition types at every cut, how much the picture moves, and sound design density.

Usage: python scripts/yt/edit_profile.py <video.mp4> [--words words.json|transcript.txt] [--label name]
Prints one JSON line.

Per cut (cut list from ffmpeg scene detection, window of +-4 frames at 30 fps):
  flash   a frame in the window is much brighter than both shots (white flash / light hit)
  black   a near-black frame in the window (dip to black)
  blur    sharpness in the window drops well below both shots (zoom blur, whip, smear)
  punch   strong motion that decays over the first frames after the cut (zoom punch / slam in)
  hard    none of the above
Motion: share of frames whose frame-to-frame difference shows camera or zoom movement.
Sound: onsets (spectral flux peaks) that fall outside spoken words = sound effects per minute,
       and the share of cuts that have an onset within 100 ms (cuts "hit" with a sound).
"""
import json, re, subprocess, sys, os
import numpy as np
import cv2

FPS = 30


def frames(path, w=180):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={w}:-2,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    h = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", path], capture_output=True, text=True).stdout.split(",")[1]) \
        if False else None
    # work out the frame height from the byte count
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split(",")
    ow, oh = int(probe[0]), int(probe[1])
    hh = int(round(oh * w / ow / 2) * 2)
    n = len(raw) // (w * hh)
    return np.frombuffer(raw[: n * w * hh], np.uint8).reshape(n, hh, w).astype(np.float32) / 255


def audio(path, sr=22050):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32), sr


def onsets(a, sr, hop=256):
    win = np.hanning(1024)
    frames_ = np.lib.stride_tricks.sliding_window_view(a, 1024)[::hop] * win
    spec = np.abs(np.fft.rfft(frames_, axis=1))
    spec = np.log1p(spec)
    flux = np.maximum(0, np.diff(spec, axis=0)).sum(axis=1)
    flux = (flux - np.median(flux)) / (np.std(flux) + 1e-9)
    t = (np.arange(len(flux)) + 1) * hop / sr
    peaks = [i for i in range(2, len(flux) - 2) if flux[i] > 2.5 and flux[i] == flux[i - 2:i + 3].max()]
    out, last = [], -1
    for i in peaks:
        if t[i] - last > 0.12:
            out.append(t[i]); last = t[i]
    return np.array(out)


def load_words(path):
    if path.endswith(".json"):
        w = json.load(open(path))
        return [(x["s"], x["e"]) for x in w]
    ws = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\[\s*([\d.]+)\]\s+(.*)", line.strip())
        if m:
            ws.append(float(m.group(1)))
        elif ws and not line.strip():
            break
    return [(s, min(s + 0.32, ws[i + 1] if i + 1 < len(ws) else s + 0.32)) for i, s in enumerate(ws)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = sys.argv[1]
    label = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else os.path.basename(path)
    words = load_words(sys.argv[sys.argv.index("--words") + 1]) if "--words" in sys.argv else []
    F = frames(path)
    n = len(F)
    dur = n / FPS
    luma = F.mean(axis=(1, 2))
    sharp = np.array([cv2.Laplacian(f, cv2.CV_32F).var() for f in F])
    diff = np.r_[0, np.abs(np.diff(F, axis=0)).mean(axis=(1, 2))]
    # cuts: big jumps in frame difference that stand out from the neighbourhood
    med = np.median(diff) + 1e-6
    cut_idx = [i for i in range(2, n - 2) if diff[i] > max(0.08, 6 * med) and diff[i] == diff[i - 2:i + 3].max()]
    kinds = {"flash": 0, "black": 0, "blur": 0, "punch": 0, "hard": 0}
    sharp_med = np.median(sharp) + 1e-6
    for c in cut_idx:
        lo, hi = max(0, c - 4), min(n, c + 5)
        before, after = luma[max(0, c - 8):max(1, c - 4)].mean(), luma[min(n - 1, c + 4):min(n, c + 8)].mean()
        win = luma[lo:hi]
        if win.max() > max(before, after) + 0.18 or win.max() > 0.85:
            kinds["flash"] += 1
        elif win.min() < 0.05 and min(before, after) > 0.08:
            kinds["black"] += 1
        elif sharp[lo:hi].min() < 0.35 * sharp_med:
            kinds["blur"] += 1
        elif c + 4 < n and diff[c + 1:c + 4].mean() > 2.5 * med:
            kinds["punch"] += 1
        else:
            kinds["hard"] += 1
    cuts_t = np.array(cut_idx) / FPS
    moving = float(np.mean(diff[1:] > 2.0 * med))
    a, sr = audio(path)
    on = onsets(a, sr)
    in_word = lambda t: any(s - 0.03 <= t <= e + 0.03 for s, e in words)
    sfx = [t for t in on if not in_word(t)] if words else list(on)
    cut_hit = float(np.mean([np.any(np.abs(on - t) < 0.1) for t in cuts_t])) if len(cuts_t) else 0
    out = {"label": label, "dur": round(dur, 1), "cuts": len(cut_idx), "cuts_per_min": round(60 * len(cut_idx) / dur, 1),
           **{f"{k}_pct": round(100 * v / max(1, len(cut_idx))) for k, v in kinds.items()},
           "moving_pct": round(100 * moving), "onsets_per_min": round(60 * len(on) / dur, 1),
           "sfx_per_min": round(60 * len(sfx) / dur, 1) if words else None, "cuts_with_sound_pct": round(100 * cut_hit)}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
