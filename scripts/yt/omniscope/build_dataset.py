"""Build OmniScope's training set: sample niche Shorts across the outlier range, download only the
first 46 s (all the forecast looks at), extract features, append to dataset.jsonl.
Usage: python build_dataset.py <niche.tsv> <workdir> [n=150]"""
import csv, json, os, random, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
from features import analyse
tsv, work = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 150
os.makedirs(work, exist_ok=True); out = os.path.join(work, "dataset.jsonl")
done = set()
if os.path.exists(out):
    done = {json.loads(l)["id"] for l in open(out, encoding="utf-8")}
rows = [r for r in csv.DictReader(open(tsv, encoding="utf-8", errors="ignore"), delimiter="\t")
        if r.get("views", "").isdigit() and r.get("outlier_x")]
rows.sort(key=lambda r: float(r["outlier_x"]))
random.seed(42)
step = max(1, len(rows) // n); pick = [rows[i] for i in range(0, len(rows), step)][:n]
# optional worker split "k/N": this process handles every N-th row starting at k
if len(sys.argv) > 4:
    k, N = map(int, sys.argv[4].split("/")); pick = pick[k::N]


def download(url, f, limit=180):
    """yt-dlp with a hard timeout. On Windows subprocess.run(timeout=) can hang when ffmpeg children keep
    the pipes open, so output goes to DEVNULL and the whole process tree is killed on timeout."""
    p = subprocess.Popen(["yt-dlp", "-q", "--no-warnings", "--js-runtimes", "node", "--socket-timeout", "30",
                          "-f", "bv*[height<=854]+ba/b[height<=854]/b", "--download-sections", "*0-46",
                          "--merge-output-format", "mp4", "-o", f, url],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if p.wait(timeout=limit) != 0: raise RuntimeError("yt-dlp exit %s" % p.returncode)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        raise
    finally:
        for x in os.listdir(work):
            if x.startswith(os.path.basename(f)) and x.endswith(".part"):
                try: os.remove(os.path.join(work, x))
                except OSError: pass


for r in pick:
    vid = r["url"].rstrip("/").split("/")[-1]
    if vid in done: continue
    f = os.path.join(work, vid + ".mp4")
    try:
        if not os.path.exists(f):
            download(r["url"], f)
        feat = analyse(f)
        rec = dict(id=vid, channel=r["channel"], subs=r.get("subs"), median=float(r["median"] or 0), views=int(r["views"]),
                   outlier_x=float(r["outlier_x"]), title=r["title"], **{k: feat[k] for k in ("opening", "pacing", "look", "audio")})
        open(out, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
        print("ok", vid, r["outlier_x"], flush=True)
        os.remove(f)
    except Exception as e:
        print("fail", vid, type(e).__name__, flush=True)
