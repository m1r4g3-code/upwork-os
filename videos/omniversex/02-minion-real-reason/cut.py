"""Cut shots.json into 9:16 clips (blurred-bg framing, audio removed) and join them.
Usage: python cut.py <src_dir>   -> clips/<id>.mp4 + roughcut.mp4"""
import json, os, subprocess, sys
SRC = sys.argv[1]; W, H, FG_H = 1080, 1920, 860
shots = json.load(open("shots.json", encoding="utf-8"))
ONLY = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
os.makedirs("clips", exist_ok=True)
for s in shots:
    if ONLY and s["id"] not in ONLY: continue
    sp = s.get("speed", 1.0); zh = int(FG_H * s.get("zoom", 1.0)) // 2 * 2
    vf = (f"[0:v]setpts=(PTS-STARTPTS)/{sp},fps=30,split[a][b];"
          f"[a]scale=-2:{H // 4},crop={W // 4}:{H // 4},boxblur=8:2,scale={W}:{H},eq=brightness=-0.12[bg];"
          f"[b]scale=-2:{zh},crop={W}:{FG_H}[fg];"
          f"[bg][fg]overlay=0:(H-h)/2,format=yuv420p[v]")
    out = f"clips/{s['id']}.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(s["in"]), "-to", str(s["out"]),
                    "-i", os.path.join(SRC, s["src"] + ".mp4"), "-filter_complex", vf, "-map", "[v]",
                    "-an", "-c:v", "libx264", "-crf", "18", "-preset", "fast", out], check=True)
with open("clips/list.txt", "w") as f:
    for s in shots: f.write(f"file '{s['id']}.mp4'\n")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "clips/list.txt",
                "-c", "copy", "roughcut.mp4"], check=True)
d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "roughcut.mp4"],
                   capture_output=True, text=True).stdout.strip()
print("roughcut.mp4", d, "s,", len(shots), "shots")
