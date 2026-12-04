"""Build a script corpus from a niche TSV (made by niche_outliers.py): per channel, the top-N and bottom-N Shorts
by outlier score, with captions (YouTube auto subs, word-timed json3) and metadata (duration, upload time, likes,
comments). Comparing hits and flops inside the same channel holds voice, edit style and audience constant.

Usage: python scripts/yt/script_corpus.py <shorts.tsv> <out_dir> [--n 4] [--min-views 0]
Writes out_dir/<id>.json  {id, channel, title, views, outlier_x, group, duration, upload_ts, likes, comments,
                           words: [{w, s}], text}
"""
import argparse, csv, glob, json, os, subprocess, sys, concurrent.futures as cf
from collections import defaultdict


def run(args, timeout=120):
    # Popen + hard kill: subprocess.run(timeout) does not kill yt-dlp's child processes on Windows
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         errors="replace")
    try:
        out, _ = p.communicate(timeout=timeout)
        return out
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True) if os.name == "nt" else p.kill()
        return ""


def words_from_json3(path):
    ev = json.load(open(path, encoding="utf-8")).get("events", [])
    out = []
    for e in ev:
        t0 = e.get("tStartMs", 0)
        for seg in e.get("segs", []) or []:
            w = seg.get("utf8", "").strip()
            if w and w != "\n":
                out.append({"w": w, "s": round((t0 + seg.get("tOffsetMs", 0)) / 1000, 2)})
    return out


def fetch(row, out_dir):
    vid = row["url"].rstrip("/").split("/")[-1]
    dst = os.path.join(out_dir, vid + ".json")
    if os.path.exists(dst):
        return vid, "cached"
    tmp = os.path.join(out_dir, "_tmp", vid)
    os.makedirs(tmp, exist_ok=True)
    meta = run(["yt-dlp", "-j", "--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", "en.*,en",
                "--sub-format", "json3", "--socket-timeout", "30", "-o", os.path.join(tmp, "%(id)s.%(ext)s"),
                "--no-simulate", row["url"]])
    try:
        m = json.loads(meta.strip().splitlines()[0])
    except Exception:
        return vid, "no-meta"
    subs = sorted(glob.glob(os.path.join(tmp, "*.json3")), key=lambda p: (".en-orig." not in p, ".en." not in p))
    words = words_from_json3(subs[0]) if subs else []
    rec = dict(id=vid, channel=row["channel"].strip(), title=row["title"], views=int(float(row["views"])),
               outlier_x=float(row["outlier_x"]), group=row["_group"], duration=m.get("duration"),
               upload_ts=m.get("timestamp"), likes=m.get("like_count"), comments=m.get("comment_count"),
               words=words, text=" ".join(w["w"] for w in words))
    json.dump(rec, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    return vid, f"{len(words)} words"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tsv"); ap.add_argument("out_dir")
    ap.add_argument("--n", type=int, default=4); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    by = defaultdict(list)
    for r in csv.DictReader(open(a.tsv, encoding="utf-8"), delimiter="\t"):
        by[r["channel"].strip()].append(r)
    pick = []
    for ch, rows in by.items():
        if len(rows) < 30:
            continue
        rows.sort(key=lambda r: float(r["outlier_x"]))
        for r in rows[-a.n:]:
            r["_group"] = "hit"; pick.append(r)
        for r in rows[:a.n]:
            r["_group"] = "flop"; pick.append(r)
    print(len(pick), "videos from", len({r['channel'] for r in pick}), "channels", flush=True)
    with cf.ThreadPoolExecutor(a.workers) as ex:
        for vid, st in ex.map(lambda r: fetch(r, a.out_dir), pick):
            print(vid, st, flush=True)


if __name__ == "__main__":
    main()
