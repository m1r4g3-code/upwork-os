"""Pull recent Shorts from a list of channels and score each video against its channel median.
Usage: python scripts/yt/niche_outliers.py channels.txt out_dir [--n 150]
channels.txt: one channel URL (or @handle) per line.
Writes out_dir/shorts.tsv (channel, subs, median, views, outlier_x, title, url)."""
import subprocess, sys, statistics, os, concurrent.futures as cf, argparse

def run(args, t=600):
    try:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=t).stdout
    except subprocess.TimeoutExpired:
        return ""

def pull(ch, n, tab="shorts"):
    url = ch if ch.startswith("http") else f"https://www.youtube.com/{ch}"
    out = run(["yt-dlp", "--js-runtimes", "node", "--flat-playlist", "-I", f"1:{n}", "--print",
               "%(playlist_channel)s\t%(view_count)s\t%(title)s\t%(url)s\t%(duration)s", url.rstrip("/") + "/" + tab])
    rows = []
    for line in out.splitlines():
        p = line.split("\t")
        if len(p) >= 4 and p[1].isdigit():
            rows.append((p[0], int(p[1]), p[2].strip(), p[3], p[4] if len(p) > 4 else ""))
    subs = ""
    if rows:
        subs = run(["yt-dlp", "--js-runtimes", "node", "--skip-download", "--print", "%(channel_follower_count)s", rows[0][3]], 60).strip()
    return ch, subs, rows

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(); ap.add_argument("channels"); ap.add_argument("out"); ap.add_argument("--n", type=int, default=150); ap.add_argument("--tab", default="shorts")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    chans = [l.strip() for l in open(a.channels, encoding="utf-8") if l.strip()]
    with cf.ThreadPoolExecutor(6) as ex, open(os.path.join(a.out, "shorts.tsv"), "w", encoding="utf-8") as f:
        f.write("channel\tsubs\tmedian\tviews\toutlier_x\ttitle\turl\tduration\n")
        for ch, subs, rows in ex.map(lambda c: pull(c, a.n, a.tab), chans):
            if not rows:
                print("EMPTY", ch); continue
            med = statistics.median(r[1] for r in rows) or 1
            print(f"{rows[0][0]:30s} subs={subs:>9s} n={len(rows):3d} median={med:>9.0f}")
            for name, v, t, u, du in rows:
                f.write(f"{name}\t{subs}\t{med:.0f}\t{v}\t{v/med:.1f}\t{t}\t{u}\t{du}\n")

if __name__ == "__main__":
    main()
