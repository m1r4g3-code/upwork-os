"""Compare hit and flop Shorts from a script corpus (script_corpus.py) on measurable script, packaging and timing
features. Every comparison is paired inside a channel: for each channel, (hit median - flop median), then the
median of those differences across channels, plus how many channels agree in sign. That cancels channel size,
voice and edit style.

Usage: python scripts/yt/script_stats.py <corpus_dir> [--dump texts.md]
"""
import argparse, glob, json, os, re, statistics as st
from collections import defaultdict
from datetime import datetime, timezone

CTA = re.compile(r"\b(subscribe|subscribed|follow (me|for)|like (this|the) video|hit (the )?like|comment (below|down)|"
                 r"let me know|in the comments|part \d|part two)\b", re.I)
TWIST = re.compile(r"\b(but|actually|turns out|except|however|wait|truth|real reason|secret|nobody|no one)\b", re.I)
YOU = re.compile(r"\b(you|your|you're|you've)\b", re.I)
NUM = re.compile(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million)\b", re.I)
STOP = set("the a an of to in and is was why what if how did does do this that his her their its are on for with "
           "every always real reason really actually".split())


def feats(r):
    ws = r["words"]; text = r["text"]; dur = r["duration"] or 0
    f = {}
    if not ws or not dur:
        return None
    n = len(ws)
    spoken = max(0.1, ws[-1]["s"] - ws[0]["s"])
    first10 = " ".join(w["w"] for w in ws[:10]).lower()
    last15 = " ".join(w["w"] for w in ws[-15:]).lower()
    tw = {w for w in re.findall(r"[a-z']+", r["title"].lower()) if w not in STOP and len(w) > 2}
    f["duration_s"] = dur
    f["words"] = n
    f["wpm"] = n / spoken * 60
    f["first_word_s"] = ws[0]["s"]
    f["question_marks_per_100w"] = text.count("?") / n * 100
    f["you_per_100w"] = len(YOU.findall(text)) / n * 100
    f["twist_words_per_100w"] = len(TWIST.findall(text)) / n * 100
    f["numbers_per_100w"] = len(NUM.findall(text)) / n * 100
    f["title_words_in_first10"] = sum(w in first10 for w in tw) / max(1, len(tw))
    f["hook_is_question"] = 1.0 if "?" in " ".join(w["w"] for w in ws[:15]) else 0.0
    m = CTA.search(text)
    f["has_cta"] = 1.0 if m else 0.0
    if m:
        # time of the CTA: first word whose position matches the match start
        pos = len(text[:m.start()].split())
        f["cta_at_frac"] = ws[min(pos, n - 1)]["s"] / dur
    f["ends_with_question"] = 1.0 if "?" in last15 else 0.0
    f["ends_with_cta"] = 1.0 if CTA.search(last15) else 0.0
    f["title_len_words"] = len(r["title"].split())
    f["title_has_question"] = 1.0 if "?" in r["title"] else 0.0
    f["title_caps_word"] = 1.0 if re.search(r"\b[A-Z]{3,}\b", r["title"]) else 0.0
    f["title_emoji"] = 1.0 if re.search(r"[\U0001F300-\U0001FAFF]", r["title"]) else 0.0
    if r.get("upload_ts"):
        h = datetime.fromtimestamp(r["upload_ts"], timezone.utc).hour
        f["upload_hour_utc"] = h
    if r.get("likes") and r.get("views"):
        f["like_rate_pct"] = r["likes"] / r["views"] * 100
    if r.get("comments") is not None and r.get("views"):
        f["comment_per_1k"] = r["comments"] / r["views"] * 1000
    return f


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("corpus"); ap.add_argument("--dump")
    a = ap.parse_args()
    recs = [json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(a.corpus, "*.json"))]
    by = defaultdict(lambda: {"hit": [], "flop": []})
    used = 0
    for r in recs:
        f = feats(r)
        if f:
            by[r["channel"]][r["group"]].append(f); used += 1
    chans = [c for c, g in by.items() if g["hit"] and g["flop"]]
    print(f"{used} Shorts with captions, {len(chans)} channels with both hits and flops\n")
    keys = sorted({k for c in chans for g in by[c].values() for f in g for k in f})
    print(f"{'feature':26s} {'hit med':>8s} {'flop med':>8s} {'paired diff':>11s}  agree")
    for k in keys:
        diffs, H, F = [], [], []
        for c in chans:
            h = [f[k] for f in by[c]["hit"] if k in f]; fl = [f[k] for f in by[c]["flop"] if k in f]
            H += h; F += fl
            if h and fl:
                diffs.append(st.mean(h) - st.mean(fl))
        if len(diffs) < 4:
            continue
        pos = sum(d > 0 for d in diffs); neg = sum(d < 0 for d in diffs)
        print(f"{k:26s} {st.median(H):8.2f} {st.median(F):8.2f} {st.median(diffs):+11.2f}  {max(pos, neg)}/{len(diffs)}"
              f" {'hits higher' if pos > neg else 'flops higher' if neg > pos else 'tie'}")
    if a.dump:
        with open(a.dump, "w", encoding="utf-8") as o:
            for c in sorted(chans):
                for g in ("hit", "flop"):
                    for r in sorted([r for r in recs if r["channel"] == c and r["group"] == g and r["words"]],
                                    key=lambda r: -r["outlier_x"]):
                        o.write(f"## [{g.upper()} {r['outlier_x']}x] {c} | {r['title']} | {r['duration']} s\n{r['text']}\n\n")
        print("texts ->", a.dump)


if __name__ == "__main__":
    main()
