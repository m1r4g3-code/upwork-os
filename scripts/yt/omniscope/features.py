"""OmniScope feature extractor (clean-room). Samples a Short the way pre-publish forecasters do:
30 frames weighted to the opening (3 fps to 5 s, 2 fps to 9.5 s, then 12/15/20/30/45 s) and the
first 30 s of audio, then measures what we have shown matters (Dec 2026 research):
  opening: frame-0 sharpness, is frame 0 a 'cover' (sharp + high saturation), time to first clear frame
  pacing: visual change between sampled frames, cuts in first 5 s
  look: brightness, contrast, saturation, subject fill (centre-weighted edges)
  audio: time to first sound, time to voice, hit on the first word, loudness, silence share
Usage: python features.py video.mp4 [--json]
"""
import json, subprocess, sys, numpy as np, cv2

SCHEDULE = [0, .33, .67, 1, 1.33, 1.67, 2, 2.33, 2.67, 3, 3.33, 3.67, 4, 4.33, 4.67, 5,
            5.5, 6, 6.5, 7, 7.5, 8, 8.5, 9, 9.5, 12, 15, 20, 30, 45]
SR = 16000

def frames(path):
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    out = []
    for t in SCHEDULE:
        t = min(t, max(0, dur - .5)); cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if ok:
            h, w = f.shape[:2]; s = 512 / max(h, w)
            out.append((t, cv2.resize(f, (int(w * s), int(h * s)))))
    # exact first frames for the opening check
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0); first = []
    for _ in range(int(fps * .6)):
        ok, f = cap.read()
        if not ok: break
        h, w = f.shape[:2]; s = 512 / max(h, w); first.append(cv2.resize(f, (int(w * s), int(h * s))))
    return out, first, fps, dur

def sharp(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); h = g.shape[0]
    return float(cv2.Laplacian(g[h // 4: 3 * h // 4], cv2.CV_64F).var())

def look(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV); g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(g, 80, 160); h, w = e.shape
    centre = e[h // 4: 3 * h // 4, w // 6: 5 * w // 6].mean() / (e.mean() + 1e-6)
    return dict(bright=float(g.mean()), contrast=float(g.std()), sat=float(hsv[..., 1].mean()), centre_focus=float(centre))

def first_word(path):
    """Start of the voice: Demucs vocal stem on the first 4 s, first 50 ms within 14 dB of the voice peak.
    (Whisper word timestamps snap the first word to 0.0, too coarse for openings.)"""
    import os, tempfile, glob
    try:
        d = tempfile.mkdtemp(prefix="omniscope_"); clip = os.path.join(d, "open.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", "4", "-i", path, "-ac", "2", "-ar", "44100", clip], check=True)
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", d, clip],
                       check=True, capture_output=True)
        v = glob.glob(os.path.join(d, "htdemucs", "open", "vocals.wav"))[0]
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True).stdout
        y = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        hop = 160; r = np.sqrt((np.lib.stride_tricks.sliding_window_view(y, 400)[::hop] ** 2).mean(1))
        thr = max(.02, r.max() * 10 ** (-14 / 20))           # 14 dB under the voice peak
        on = np.convolve(r > thr, np.ones(5), "same") >= 5
        return float(np.argmax(on) * hop / SR) if on.any() else None
    except Exception:
        return None

def audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-t", "30", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if len(x) < SR // 2: return {}
    hop = 160; n = 400
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop]
    rms = np.sqrt((fr ** 2).mean(1)) + 1e-9; db = 20 * np.log10(rms); t = np.arange(len(db)) * hop / SR
    spec = np.abs(np.fft.rfft(fr * np.hanning(n), axis=1)); f = np.fft.rfftfreq(n, 1 / SR)
    speech = spec[:, (f > 300) & (f < 3400)].sum(1) / (spec.sum(1) + 1e-9)
    peak = db.max()
    first_sound = float(t[np.argmax(db > peak - 40)])
    voice_at = first_word(path)
    hit = None
    if voice_at is not None:
        w = (t > voice_at - .15) & (t < voice_at + .15)
        if w.any(): hit = float(db[w].max() - np.median(db[(t > voice_at) & (t < voice_at + 3)]))
    return dict(first_sound_s=round(first_sound, 3), voice_at_s=voice_at and round(voice_at, 3),
                hit_on_first_word_db=hit and round(hit, 1), loudness_db=round(float(np.median(db[db > peak - 40])), 1),
                silence_share=round(float((db < peak - 40).mean()), 3))

def analyse(path):
    fs, first, fps, dur = frames(path)
    sh = [sharp(f) for _, f in fs]; firsts = [sharp(f) for f in first]
    med = float(np.median(sh)) or 1
    clear_i = next((i for i, v in enumerate(firsts) if v >= .5 * med), None)
    f0 = look(first[0]) if first else {}
    diffs = [float(cv2.absdiff(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)).mean())
             for (_, a), (_, b) in zip(fs, fs[1:])]
    open_d = diffs[:15]
    looks = [look(f) for _, f in fs[:16]]
    return dict(
        file=path, duration_s=round(dur, 2), fps=round(fps, 2),
        opening=dict(frame0_sharp=round(firsts[0] if firsts else 0, 1), median_sharp=round(med, 1),
                     frame0_vs_median=round((firsts[0] if firsts else 0) / med, 2),
                     first_clear_s=None if clear_i is None else round(clear_i / fps, 3),
                     frame0_is_cover=bool(firsts and firsts[0] >= .8 * med and f0.get("sat", 0) > 90),
                     frame0_sat=round(f0.get("sat", 0), 1), frame0_bright=round(f0.get("bright", 0), 1)),
        pacing=dict(change_first5s=round(float(np.mean(open_d)), 1), cuts_first5s=int(sum(d > 35 for d in open_d)),
                    change_after5s=round(float(np.mean(diffs[15:])) if diffs[15:] else 0, 1)),
        look={k: round(float(np.mean([l[k] for l in looks])), 2) for k in looks[0]} if looks else {},
        audio=audio(path))

if __name__ == "__main__":
    r = analyse(sys.argv[1]); print(json.dumps(r, indent=1))
