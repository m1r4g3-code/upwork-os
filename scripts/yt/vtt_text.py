"""Turn YouTube .vtt subtitles (auto or manual) into clean timestamped text, with basic script stats.
Usage: python scripts/yt/vtt_text.py <dir_with_vtt> [--prefer orig]
Writes <name>.txt next to each chosen .vtt (one line per ~10 s chunk: [mm:ss] text) and prints
words, minutes, wpm and the first 30 s of each video.
"""
import sys, os, re, glob, html

TS = re.compile(r"(\d+):(\d+):(\d+)\.(\d+) -->")


def parse(path):
    cues, t = [], None
    for line in open(path, encoding="utf-8"):
        m = TS.match(line)
        if m:
            h, mi, s, ms = map(int, m.groups()); t = h * 3600 + mi * 60 + s + ms / 1000; continue
        line = line.strip()
        if not line or t is None or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")): continue
        line = html.unescape(re.sub(r"<[^>]+>", "", line)).strip()
        if line: cues.append((t, line))
    words, last = [], ""
    for t, line in cues:  # auto subs repeat the previous line; keep only new text
        if line == last: continue
        new = line[len(last):].strip() if line.startswith(last) else line
        last = line
        for w in new.split(): words.append((t, w))
    out, prev = [], None
    for t, w in words:  # drop exact rolling duplicates
        if prev and prev[1] == w and abs(prev[0] - t) < 0.01: continue
        out.append((t, w)); prev = (t, w)
    return out


def pick(files, prefer):
    by = {}
    for f in files:
        key = os.path.basename(f).split(".")[0]
        by.setdefault(key, []).append(f)
    for key, fs in by.items():
        fs.sort(key=lambda f: (prefer not in f, ".en.vtt" not in f))
        yield key, fs[0]


def main():
    d = sys.argv[1]
    prefer = sys.argv[sys.argv.index("--prefer") + 1] if "--prefer" in sys.argv else "orig"
    for key, f in pick(glob.glob(os.path.join(d, "*.vtt")), prefer):
        w = parse(f)
        if not w: continue
        dur = w[-1][0] or 1
        lines, cur, start = [], [], 0
        for t, word in w:
            if cur and t - start >= 10:
                lines.append(f"[{int(start // 60):02d}:{int(start % 60):02d}] " + " ".join(cur)); cur, start = [], t
            if not cur: start = t
            cur.append(word)
        if cur: lines.append(f"[{int(start // 60):02d}:{int(start % 60):02d}] " + " ".join(cur))
        open(os.path.join(d, key + ".txt"), "w", encoding="utf-8").write("\n".join(lines))
        hook = " ".join(x for t, x in w if t < 30)
        print(f"{key}: {len(w)} words, {dur / 60:.1f} min, {len(w) / (dur / 60):.0f} wpm\n  0-30s: {hook}\n")


if __name__ == "__main__":
    main()
