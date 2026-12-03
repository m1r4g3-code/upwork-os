"""Measured teardown of a YouTube Short.

Usage: python scripts/yt/short_dissect.py <short_url_or_id> <out_dir>

Measures:
  engagement  views, likes, comments, like/view, comment/view, age, views/day
  editing     cut timestamps (ffmpeg scene detect), shot count, median/mean shot,
              cuts per second overall and in the first 3 s
  voice       word-level transcript (faster-whisper), WPM, time to first word,
              hook sentence (first sentence), questions, "you" count, longest pause
  audio       integrated loudness (LUFS) and loudness range
  visuals     contact sheet: first frame of every shot, labelled with time
Writes <out_dir>/<id>/report.json, transcript.txt, shots.jpg.
"""
import json, os, re, subprocess, sys, statistics, datetime


def sh(args, timeout=600):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def contact_sheet(mp4, starts, out, w=160, cols=8):
    """One frame per shot (taken 0.15 s into the shot), labelled with its start time."""
    from PIL import Image, ImageDraw
    import tempfile
    tiles = []
    with tempfile.TemporaryDirectory() as td:
        for i, s in enumerate(starts):
            p = os.path.join(td, f"{i}.jpg")
            sh(["ffmpeg", "-y", "-v", "error", "-ss", f"{s + 0.15:.2f}", "-i", mp4,
                "-frames:v", "1", "-vf", f"scale={w}:-2", p], 60)
            if os.path.exists(p):
                im = Image.open(p).convert("RGB")
                dr = ImageDraw.Draw(im)
                dr.rectangle([0, 0, 52, 16], fill=(0, 0, 0))
                dr.text((3, 2), f"{s:5.2f}s", fill=(255, 230, 0))
                tiles.append(im)
    if not tiles:
        return
    h = tiles[0].height
    rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (cols * w, rows * h), (0, 0, 0))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * w, (i // cols) * h))
    sheet.save(out, quality=85)


def vid_id(s):
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{11})", s)
    return m.group(1) if m else s


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src, out = sys.argv[1], sys.argv[2]
    vid = vid_id(src)
    d = os.path.join(out, vid)
    os.makedirs(d, exist_ok=True)
    url = f"https://www.youtube.com/shorts/{vid}"

    # 1. metadata + download
    meta_raw = sh(["yt-dlp", "--skip-download", "-J", url]).stdout
    meta = json.loads(meta_raw) if meta_raw.strip() else {}
    mp4 = os.path.join(d, "v.mp4")
    if not os.path.exists(mp4):
        sh(["yt-dlp", "-q", "-f", "bv*[height<=720]+ba/b", "-S", "res:720",
            "--merge-output-format", "mp4", "-o", mp4, url])
    dur = float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "csv=p=0", mp4]).stdout.strip() or 0)

    # 2. cuts
    r = sh(["ffmpeg", "-hide_banner", "-i", mp4, "-vf",
            "select='gt(scene,0.28)',showinfo", "-an", "-f", "null", "-"])
    cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    cuts = [c for i, c in enumerate(cuts) if c > 0.15 and (i == 0 or c - cuts[i - 1] > 0.12)]
    bounds = [0.0] + cuts + [dur]
    shots = [round(b - a, 2) for a, b in zip(bounds, bounds[1:]) if b - a > 0.05]

    # 3. transcript
    from faster_whisper import WhisperModel
    wav = os.path.join(d, "a.wav")
    sh(["ffmpeg", "-y", "-v", "error", "-i", mp4, "-ac", "1", "-ar", "16000", wav])
    model = WhisperModel("small.en", compute_type="int8")
    segs, _ = model.transcribe(wav, word_timestamps=True, vad_filter=False)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)})
    text = " ".join(w["w"] for w in words)
    speech_span = (words[-1]["e"] - words[0]["s"]) if words else 0
    pauses = [round(b["s"] - a["e"], 2) for a, b in zip(words, words[1:])]
    sentences = re.split(r"(?<=[.?!])\s+", text)
    open(os.path.join(d, "transcript.txt"), "w", encoding="utf-8").write(
        "\n".join(f"[{w['s']:6.2f}] {w['w']}" for w in words) + "\n\n" + text)

    # 4. loudness
    lr = sh(["ffmpeg", "-hide_banner", "-i", mp4, "-af", "ebur128", "-f", "null", "-"]).stderr
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", lr)
    lra = re.findall(r"LRA:\s+([\d.]+) LU", lr)

    # 5. contact sheet (first frame of each shot, max 40)
    starts = bounds[:-1][:40]
    contact_sheet(mp4, starts, os.path.join(d, "shots.jpg"))

    up = meta.get("upload_date")
    age = (datetime.date.today() - datetime.datetime.strptime(up, "%Y%m%d").date()).days if up else None
    v, l, c = meta.get("view_count") or 0, meta.get("like_count") or 0, meta.get("comment_count") or 0
    rep = {
        "id": vid, "title": meta.get("title"), "channel": meta.get("channel"),
        "subs": meta.get("channel_follower_count"), "upload_date": up, "age_days": age,
        "views": v, "likes": l, "comments": c,
        "like_per_view_pct": round(100 * l / v, 2) if v else None,
        "comment_per_1k_views": round(1000 * c / v, 2) if v else None,
        "views_per_day": round(v / age) if age else None,
        "views_per_sub": round(v / meta["channel_follower_count"], 1) if meta.get("channel_follower_count") else None,
        "duration_s": round(dur, 2),
        "description": (meta.get("description") or "")[:400], "tags": meta.get("tags"),
        "shots": len(shots), "cuts": cuts,
        "median_shot_s": statistics.median(shots) if shots else None,
        "mean_shot_s": round(statistics.mean(shots), 2) if shots else None,
        "cuts_per_s": round(len(cuts) / dur, 2) if dur else None,
        "cuts_first_3s": sum(1 for x in cuts if x < 3),
        "words": len(words),
        "wpm": round(60 * len(words) / speech_span) if speech_span else None,
        "first_word_at_s": words[0]["s"] if words else None,
        "speech_ends_at_s": words[-1]["e"] if words else None,
        "hook_sentence": sentences[0] if sentences else "",
        "first_3s_words": " ".join(w["w"] for w in words if w["s"] < 3),
        "last_sentence": sentences[-1] if sentences else "",
        "questions": text.count("?"),
        "you_count": len(re.findall(r"\byou(r)?\b", text, re.I)),
        "longest_pause_s": max(pauses) if pauses else 0,
        "pauses_over_0_4s": sum(1 for p in pauses if p > 0.4),
        "lufs": float(lufs[-1]) if lufs else None, "lra": float(lra[-1]) if lra else None,
        "transcript": text,
    }
    json.dump(rep, open(os.path.join(d, "report.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps({k: rep[k] for k in rep if k not in ("transcript", "cuts", "description", "tags")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
