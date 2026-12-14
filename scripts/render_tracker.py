"""Live tracker for a HyperFrames render.

Reads the render log (the file `npx hyperframes render ... > render.log` writes)
and redraws a progress panel every 2 seconds: stage, bar, frames, speed,
time left for the stage, elapsed time. Exits when the render finishes or fails.

    python scripts/render_tracker.py videos/mercy-court-v2/render.log
"""
import json
import os
import re
import sys
import time

STAGES = {
    "compile": "Preparing composition",
    "extract_video": "Extracting video frames",
    "process_audio": "Mixing voiceover + music",
    "start_browsers": "Starting render workers",
    "capture": "Capturing frames",
    "encode": "Encoding video",
    "assemble": "Adding audio, finishing file",
}
BAR = 40
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def fmt_time(sec):
    if sec is None or sec < 0:
        return "--:--"
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def read_state(path):
    """Last progress event, last human line, and final status from the log."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = ANSI.sub("", fh.read())
    except FileNotFoundError:
        return None, "", None
    event, human, status = None, "", None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("@hf-progress"):
            try:
                event = json.loads(line[len("@hf-progress"):].strip())
            except ValueError:
                pass
        elif "%" in line and ("█" in line or "░" in line):
            human = line.split("%", 1)[1].strip()
        if line.startswith("EXIT"):
            status = "done" if line.strip() == "EXIT 0" else "failed"
        if "Render failed" in line or line.startswith("Failed"):
            status = "failed"
    if status is None and re.search(r"rendered in", text):
        status = "done"
    return event, human, status


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "render.log"
    name = os.path.basename(os.path.dirname(os.path.abspath(path))) or "render"
    t0 = time.time()
    stage_seen = {}          # stage code -> (first time seen, first done count)
    os.system("")            # enable ANSI colors in Windows consoles
    while True:
        event, human, status = read_state(path)
        now = time.time()
        lines = [f"  HYPERFRAMES RENDER TRACKER  ·  {name}", ""]
        if event is None:
            lines.append("  Waiting for the render to start…")
        else:
            code = event.get("code", "")
            pct = float(event.get("pct", 0))
            done, total = event.get("done"), event.get("total")
            fill = int(BAR * pct / 100)
            lines.append(f"  Overall   [{'█' * fill}{'░' * (BAR - fill)}] {pct:5.1f}%")
            lines.append(f"  Stage     {STAGES.get(code, code or '…')}")
            if done is not None and total:
                if code not in stage_seen:
                    stage_seen[code] = (now, done)
                ts, d0 = stage_seen[code]
                rate = (done - d0) / (now - ts) if now - ts > 3 and done > d0 else None
                left = (total - done) / rate if rate else None
                sfill = int(BAR * done / total)
                unit = "s" if code == "assemble" else ""
                lines.append(f"  Progress  [{'█' * sfill}{'░' * (BAR - sfill)}] {done:g}{unit} / {total:g}{unit}")
                lines.append(f"  Speed     {rate:.1f}/s" if rate else "  Speed     measuring…")
                lines.append(f"  Stage ETA {fmt_time(left)}")
            elif human:
                lines.append(f"  Detail    {human}")
        lines.append(f"  Elapsed   {fmt_time(now - t0)}  (since tracker opened)")
        lines.append("")
        if status == "done":
            lines.append("  ✓ RENDER COMPLETE. The video file is ready.")
        elif status == "failed":
            lines.append("  ✗ RENDER FAILED. Check render.log for the reason.")
        else:
            lines.append("  Keep the laptop plugged in and awake.  Ctrl+C closes this tracker only.")
        sys.stdout.write("\x1b[2J\x1b[H" + "\n".join(lines) + "\n")
        sys.stdout.flush()
        if status:
            break
        time.sleep(2)
    input("\n  Press Enter to close.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
