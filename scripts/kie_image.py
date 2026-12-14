"""Generate or edit a still with Nano Banana on Kie AI.

Reads KIE_AI_API from .env. Never prints the key.

    python scripts/kie_image.py --ref A.png [--ref B.png ...] --prompt "..." --out still.png
        [--model pro|std] [--resolution 1K|2K] [--aspect 16:9]
    python scripts/kie_image.py --credits

pro = nano-banana-pro (best for layout-faithful edits), std = google/nano-banana-edit (cheaper).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kie_veo as k  # noqa: E402  (reuses key, call, upload, download)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--prompt", default="")
    ap.add_argument("--out")
    ap.add_argument("--model", default="pro", choices=["pro", "std"])
    ap.add_argument("--resolution", default="2K")
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--credits", action="store_true")
    a = ap.parse_args()

    if a.credits:
        print("credits:", k.call(f"{k.API}/chat/credit")["data"])
        return
    if not a.out or not a.prompt:
        sys.exit("--out and --prompt are required")

    urls = [k.upload(p) for p in a.ref]
    if a.model == "pro":
        body = {"model": "nano-banana-pro", "input": {
            "prompt": a.prompt, "image_input": urls, "aspect_ratio": a.aspect,
            "resolution": a.resolution, "output_format": "png"}}
    else:
        body = {"model": "google/nano-banana-edit" if urls else "google/nano-banana", "input": {
            "prompt": a.prompt, **({"image_urls": urls} if urls else {}),
            "output_format": "png", "image_size": a.aspect}}
    res = k.call(f"{k.API}/jobs/createTask", body)
    if res.get("code") != 200:
        sys.exit(f"create failed: {res.get('code')} {res.get('msg')}")
    tid = res["data"]["taskId"]
    log = os.path.join(k.ROOT, "logs", "kie_tasks.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write("\t".join([time.strftime("%Y-%m-%d %H:%M:%S"), tid, body["model"], a.out]) + "\n")
    print(f"task {tid} ({body['model']}, {len(urls)} ref)", flush=True)

    t0, wait = time.time(), 4
    while True:
        time.sleep(wait)
        d = k.call(f"{k.API}/jobs/recordInfo?taskId={tid}")["data"]
        st = d.get("state")
        if st == "success":
            rj = json.loads(d.get("resultJson") or "{}")
            out_urls = rj.get("resultUrls") or []
            if not out_urls:
                sys.exit(f"no result url: {json.dumps(rj)[:300]}")
            os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
            k.download(out_urls[0], a.out)
            print(f"done in {time.time() - t0:.0f}s, credits {d.get('creditsConsumed')} -> {a.out}", flush=True)
            return
        if st == "fail":
            sys.exit(f"failed: {d.get('failCode')} {d.get('failMsg')}")
        print(f"  {st} {time.time() - t0:.0f}s", flush=True)
        wait = min(wait + 2, 12)


if __name__ == "__main__":
    main()
