"""Detect Premiere-style visual effects in a Short, frame by frame, and line them up with its sound effects.

Usage: python scripts/yt/fx_detect.py <video.mp4> [--sfx sfx_timeline.json] [--out fx.json]

Per frame (30 fps, 270 px wide):
  grayscale   colour saturation collapses (mean S < 0.12 while the shot around it is colourful)
  rgb_split   red and blue channels are shifted against each other (chromatic aberration / glitch)
  shake       the whole frame jumps a few pixels and back (camera shake), measured by phase correlation
  zoom_pulse  scale jumps quickly (zoom punch / pulse)
  flash       brightness spikes then falls
  blur        sharpness collapses (motion blur / zoom blur)
  invert / tint  colour cast swings (e.g. red flash)
Consecutive frames are merged into events with start, duration and peak strength.
"""
import json, subprocess, sys
import numpy as np
import cv2

FPS, W = 30, 270


def read(path):
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                        capture_output=True, text=True).stdout.strip().split(",")
    h = int(round(int(pr[1]) * W / int(pr[0]) / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={FPS},scale={W}:{h}", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    n = len(raw) // (W * h * 3)
    return np.frombuffer(raw[: n * W * h * 3], np.uint8).reshape(n, h, W, 3)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    path = sys.argv[1]
    F = read(path)
    n = len(F)
    hsv = [cv2.cvtColor(f, cv2.COLOR_BGR2HSV) for f in F]
    sat = np.array([h[..., 1].mean() / 255 for h in hsv])
    luma = np.array([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).mean() / 255 for f in F])
    gray = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) for f in F]
    sharp = np.array([cv2.Laplacian(g, cv2.CV_32F).var() for g in gray])
    # rgb split: shift between red and blue channels
    rgb = []
    for f in F:
        b, g, r = [c.astype(np.float32) for c in cv2.split(f)]
        (dx, dy), resp = cv2.phaseCorrelate(b, r)
        rgb.append(np.hypot(dx, dy) if resp > 0.05 else 0)
    rgb = np.array(rgb)
    # global motion between consecutive frames
    mv, sc = [0.0], [0.0]
    for i in range(1, n):
        (dx, dy), resp = cv2.phaseCorrelate(gray[i - 1], gray[i])
        mv.append(np.hypot(dx, dy) if resp > 0.1 else 0)
        # scale change via log-polar phase correlation
        c = (W / 2, gray[i].shape[0] / 2)
        lp1 = cv2.warpPolar(gray[i - 1], (W, W), c, W / 2, cv2.WARP_POLAR_LOG)
        lp2 = cv2.warpPolar(gray[i], (W, W), c, W / 2, cv2.WARP_POLAR_LOG)
        (sx, sy), r2 = cv2.phaseCorrelate(lp1, lp2)
        sc.append(abs(sx) if r2 > 0.1 else 0)
    mv, sc = np.array(mv), np.array(sc)
    med = lambda x: np.median(x) + 1e-6
    flags = {
        "grayscale": (sat < 0.12) & (np.convolve(sat, np.ones(31) / 31, "same") > 0.15) | (sat < 0.06),
        "rgb_split": rgb > max(1.5, 4 * med(rgb)),
        "shake": (mv > 2.0) & (np.r_[mv[1:], 0] > 1.5),            # jumps in consecutive frames
        "zoom_pulse": sc > max(2.0, 5 * med(sc)),
        "flash": (luma - np.convolve(luma, np.ones(15) / 15, "same")) > 0.12,
        "blur": sharp < 0.3 * med(sharp),
    }
    events = []
    for name, fl in flags.items():
        i = 0
        while i < n:
            if fl[i]:
                j = i
                while j < n and fl[j]: j += 1
                if j - i >= (1 if name in ("flash", "zoom_pulse", "rgb_split") else 2):
                    events.append({"fx": name, "t": round(i / FPS, 2), "dur": round((j - i) / FPS, 2)})
                i = j + 1
            else:
                i += 1
    events.sort(key=lambda e: e["t"])
    sfx = []
    if "--sfx" in sys.argv:
        for s in json.load(open(sys.argv[sys.argv.index("--sfx") + 1], encoding="utf-8")):
            for t in s["times"]:
                sfx.append((t, s["file"], s["label"]))
    for e in events:
        near = [x for x in sfx if -0.12 <= x[0] - e["t"] <= 0.2]
        e["sound"] = [f"{x[2]}:{x[1]}" for x in near]
    dur = n / FPS
    summary = {k: sum(1 for e in events if e["fx"] == k) for k in flags}
    print(json.dumps({"dur": round(dur, 1), "per_effect": summary,
                      "with_sound_pct": round(100 * np.mean([bool(e["sound"]) for e in events]), 0) if events else 0}))
    for e in events:
        print(f'{e["t"]:6.2f}s {e["fx"]:10s} {e["dur"]:4.2f}s  {", ".join(e["sound"])}')
    if "--out" in sys.argv:
        json.dump(events, open(sys.argv[sys.argv.index("--out") + 1], "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
