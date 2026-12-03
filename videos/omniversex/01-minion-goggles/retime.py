"""Re-time shots.json to voice/words.json: each shot starts 0.06 s before the first word of its line.
Keeps each shot's source 'in' and speed, recomputes start/dur/out. Warns when a shot runs past a known source limit."""
import json
LIMIT = {"O": 73.88, "P": 75.98, "N": 69.25, "K": 61.3, "K2": 70.85, "A2": 125.45}   # last clean source second before that source cuts
sh = json.load(open("shots.json", encoding="utf-8"))
w = json.load(open("voice/words.json"))
i, starts = 0, []
for s in sh:
    starts.append(w[i]["s"]); i += len(s["line"].split())
assert i == len(w), (i, len(w))
END = round(w[-1]["e"] + 0.5, 3)
for k, s in enumerate(sh):
    st = 0.0 if k == 0 else round(starts[k] - 0.06, 3)
    en = round(starts[k + 1] - 0.06, 3) if k + 1 < len(sh) else END
    s["start"], s["dur"] = st, round(en - st, 3)
    s["out"] = round(s["in"] + s["dur"] * s.get("speed", 1) + 0.02, 3)
    lim = LIMIT.get(s["id"])
    flag = f"  OVER source limit {lim} -> use speed {round((lim - s['in']) / s['dur'], 2)}" if lim and s["out"] > lim else ""
    print(f'{s["id"]:3s} {st:6.2f} dur {s["dur"]:5.2f} {s["src"]:8s} {s["in"]:7.2f}-{s["out"]:7.2f} x{s.get("speed", 1)}{flag}')
json.dump(sh, open("shots.json", "w", encoding="utf-8"), indent=1)
