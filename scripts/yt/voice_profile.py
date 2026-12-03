"""Measure a narrator's delivery: pitch, pitch movement, pace, pauses, energy, and how the hook differs from the rest.

Usage:
  python scripts/yt/voice_profile.py <dissect_dir> [<dissect_dir> ...]      (dirs made by short_dissect.py: a.wav + transcript.txt)
  python scripts/yt/voice_profile.py --wav file.wav --text "spoken text"    (a generated take, no transcript needed)
Prints one JSON object per input.

Measures (voice in a music mix is noisy, so every stat is a median or a percentile range):
  f0_hz            median pitch of voiced frames
  pitch_st         std of pitch in semitones around the median  (expressiveness)
  range_st         p90 - p10 pitch in semitones                 (how wide the melody goes)
  wpm              words per minute over the spoken span
  wpm_var          std of per-sentence wpm / mean                (does the pace change)
  pauses_pm        gaps > 0.25 s per minute                      (breathing room)
  energy_db_std    std of loudness in dB over voiced frames      (dynamics, punch)
  hook_pitch_st    hook (first 3 s of speech) median pitch minus the rest, in semitones
  hook_wpm_ratio   hook wpm / rest wpm
"""
import json, os, re, sys
import numpy as np
import parselmouth


def pitch_track(wav):
    snd = parselmouth.Sound(wav)
    p = snd.to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=400)
    f0 = p.selected_array["frequency"]
    t = p.xs()
    inten = snd.to_intensity(time_step=0.01)
    it, iv = inten.xs(), inten.values[0]
    return t, f0, it, iv


def words_from_transcript(path):
    ws = []
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\[\s*([\d.]+)\]\s+(.*)", line.strip())
        if m:
            ws.append((float(m.group(1)), m.group(2)))
        elif ws and not line.strip():
            break
    return ws


def profile(wav, words=None, text=None):
    t, f0, it, iv = pitch_track(wav)
    voiced = f0 > 0
    if words:
        s0, s1 = words[0][0], words[-1][0] + 0.4
        n = len(words)
    else:
        idx = np.where(voiced)[0]
        s0, s1 = (t[idx[0]], t[idx[-1]]) if len(idx) else (0, 1)
        n = len((text or "").split())
    span = max(0.1, s1 - s0)
    sel = voiced & (t >= s0) & (t <= s1)
    fv = f0[sel]
    med = float(np.median(fv)) if len(fv) else 0
    st = 12 * np.log2(fv / med) if med else np.array([0])
    hook = voiced & (t >= s0) & (t < s0 + 3)
    rest = voiced & (t >= s0 + 3) & (t <= s1)
    hook_st = 12 * np.log2(np.median(f0[hook]) / np.median(f0[rest])) if hook.sum() > 10 and rest.sum() > 10 else 0
    # energy over voiced frames
    vi = np.interp(t[sel], it, iv) if len(it) else np.array([0])
    out = {
        "f0_hz": round(med, 1),
        "pitch_st": round(float(np.std(st)), 2),
        "range_st": round(float(np.percentile(st, 90) - np.percentile(st, 10)), 2),
        "wpm": round(60 * n / span),
        "energy_db_std": round(float(np.std(vi)), 2),
        "hook_pitch_st": round(float(hook_st), 2),
    }
    if words:
        starts = [w[0] for w in words]
        gaps = np.diff(starts)
        # a gap is a pause if the next word starts well after a normal word length
        pauses = int(np.sum(gaps > 0.25 + 0.32))
        out["pauses_pm"] = round(60 * pauses / span, 1)
        # sentence pace variation
        sent, cur = [], [words[0]]
        for w in words[1:]:
            cur.append(w)
            if re.search(r"[.?!]$", w[1]):
                sent.append(cur); cur = []
        rates = [60 * (len(s) - 1) / (s[-1][0] - s[0][0]) for s in sent if len(s) > 3 and s[-1][0] > s[0][0]]
        out["wpm_var"] = round(float(np.std(rates) / np.mean(rates)), 2) if len(rates) > 2 else None
        hw = [w for w in words if w[0] < s0 + 3]
        rw = [w for w in words if w[0] >= s0 + 3]
        if len(hw) > 2 and len(rw) > 5:
            out["hook_wpm_ratio"] = round((len(hw) / 3) / (len(rw) / (s1 - s0 - 3)), 2)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a and a[0] == "--wav":
        print(json.dumps(profile(a[1], text=a[3] if len(a) > 3 else ""))); return
    for d in a:
        r = json.load(open(os.path.join(d, "report.json"), encoding="utf-8"))
        p = profile(os.path.join(d, "a.wav"), words=words_from_transcript(os.path.join(d, "transcript.txt")))
        p.update({"id": os.path.basename(d.rstrip("/\\")), "views": r["views"], "channel": r["channel"]})
        print(json.dumps(p, ensure_ascii=False))


if __name__ == "__main__":
    main()
