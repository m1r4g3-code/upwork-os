"""Animate a still (or first + last frame) with Veo 3.1 on Kie AI.

Reads KIE_AI_API from .env. Never prints the key.

    python scripts/kie_veo.py --first FRAME.png [--last END.png] --prompt "..." --out clip.mp4
        [--model veo3_fast|veo3_lite|veo3] [--resolution 720p|1080p] [--duration 8]
"""
import argparse
import base64
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.kie.ai/api/v1"
UPLOAD = "https://kieai.redpandaai.co/api/file-base64-upload"


def key():
    with open(os.path.join(ROOT, ".env"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("KIE_AI_API="):
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                if v:
                    return v
    sys.exit("KIE_AI_API missing in .env")


def call(url, payload=None, method=None, tries=8):
    data = json.dumps(payload).encode() if payload is not None else None
    for i in range(tries):
        req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"))
        req.add_header("Authorization", "Bearer " + key())
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read().decode())
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if i == tries - 1:
                raise
            print(f"  network error ({e}); retry {i + 1}/{tries - 1} in {10 * (i + 1)}s", flush=True)
            time.sleep(10 * (i + 1))


def upload(path):
    im = Image.open(path).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=93)
    b64 = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    import uuid
    parent = os.path.basename(os.path.dirname(os.path.abspath(path)))
    name = f"{parent[:30]}-{os.path.splitext(os.path.basename(path))[0][:20]}-{uuid.uuid4().hex[:10]}.jpg"
    res = call(UPLOAD, {"base64Data": b64, "uploadPath": "mercy-court", "fileName": name})
    if res.get("code") != 200:
        sys.exit(f"upload failed: {res.get('msg')}")
    return res["data"]["downloadUrl"]


def download(url, out, tries=8):
    import subprocess
    host = url.split("/")[2]
    for i in range(tries):
        try:
            urllib.request.urlretrieve(url, out)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            r = subprocess.run(["curl", "-sSL", "--retry", "3", "--max-time", "300", "-o", out, url], capture_output=True, text=True)
            if r.returncode == 0 and os.path.getsize(out) > 10000:
                return
            print(f"  download from {host} failed ({e}); retry {i + 1}/{tries - 1} in {15 * (i + 1)}s", flush=True)
            time.sleep(15 * (i + 1))
    sys.exit(f"download failed from {host}. Result URL: {url}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first")
    ap.add_argument("--resume", help="taskId of a job already created: just poll and download")
    ap.add_argument("--last")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="veo3_fast")
    ap.add_argument("--resolution", default="720p")
    ap.add_argument("--duration", type=int, default=8)
    a = ap.parse_args()

    log = os.path.join(ROOT, "logs", "kie_tasks.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if a.resume:
        tid = a.resume
    else:
        urls = [upload(a.first)] + ([upload(a.last)] if a.last else [])
        print(f"uploaded {len(urls)} frame(s)", flush=True)
        tid = None
    res = None if tid else call(f"{API}/jobs/createTask", {"model": "veo-3-1", "input": {
        "prompt": a.prompt, "generation_type": "FIRST_AND_LAST_FRAMES_2_VIDEO", "image_urls": urls,
        "model": a.model, "aspect_ratio": "16:9", "resolution": a.resolution, "duration": a.duration}})
    if res is not None:
        if res.get("code") != 200:
            sys.exit(f"create failed: {res.get('code')} {res.get('msg')}")
        tid = res["data"]["taskId"]
        with open(log, "a", encoding="utf-8") as fh:
            fh.write("\t".join([time.strftime("%Y-%m-%d %H:%M:%S"), tid, a.model, a.out]) + "\n")
    print(f"task {tid}", flush=True)

    t0, wait = time.time(), 5
    while True:
        time.sleep(wait)
        d = call(f"{API}/jobs/recordInfo?taskId={tid}")["data"]
        st = d.get("state")
        if st == "success":
            rj = d.get("response") or json.loads(d.get("resultJson") or "{}")
            urls = rj.get("resultUrls") or rj.get("data", {}).get("result_urls") or rj.get("origin_urls") or []
            if not urls:
                sys.exit(f"no result url: {json.dumps(rj)[:300]}")
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            download(urls[0], a.out)
            print(f"done in {time.time() - t0:.0f}s, credits {d.get('creditsConsumed')} -> {a.out}", flush=True)
            return
        if st == "fail":
            sys.exit(f"failed: {d.get('failCode')} {d.get('failMsg')}")
        print(f"  {st} {time.time() - t0:.0f}s", flush=True)
        wait = min(wait + 3, 20)


if __name__ == "__main__":
    main()
