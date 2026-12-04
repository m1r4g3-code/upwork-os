"""Rank franchises by how reliably they produce outlier Shorts across different channels.

Usage: python scripts/yt/topic_radar.py <shorts.tsv> [--min-channels 3]
For each franchise (keyword list below, extend it for your niche): number of Shorts, number of channels that
covered it, hit rate (share of its Shorts at 3x+ channel median), flop rate (0.5x or under), median outlier score,
and channels with at least one 3x hit. A franchise that hits on many channels is a topic, not one creator's luck.
"""
import argparse, csv, re, statistics as st
from collections import defaultdict

FRANCHISES = {
    "Minions / Despicable Me": r"minion|despicable|\bgru\b",
    "Pokemon": r"pok[eé]mon|pikachu|charmander|cubone|\bash\b",
    "Toy Story": r"toy story|woody|buzz lightyear|\bsid\b|lotso",
    "Coraline": r"coraline|beldam|other mother",
    "Grinch / Seuss": r"grinch|whoville",
    "Harry Potter": r"harry potter|hogwarts|voldemort|weasley|dumbledore",
    "SpongeBob": r"spongebob|squidward|patrick star|krusty",
    "Tom and Jerry": r"tom and jerry|tom & jerry",
    "Incredibles": r"incredibles|edna|syndrome|frozone",
    "Frozen": r"frozen|\belsa\b|\banna\b|olaf",
    "Ice Age": r"ice age|scrat|\bsid the sloth\b|manny",
    "Sonic": r"sonic|tails|knuckles|shadow the hedgehog",
    "Mario / Nintendo": r"mario|luigi|bowser|zelda|kirby",
    "Shrek": r"shrek|donkey|fiona",
    "Cars": r"\bcars\b|lightning mcqueen|mater",
    "Coco": r"\bcoco\b|miguel|hector",
    "Inside Out": r"inside out|riley|bing bong",
    "Moana": r"moana|maui",
    "Zootopia": r"zootopia|judy hopps|nick wilde",
    "Simpsons": r"simpsons|homer|bart\b|marge",
    "South Park": r"south park|cartman|kenny",
    "Gumball": r"gumball",
    "Stranger Things": r"stranger things|vecna|eleven",
    "Marvel": r"marvel|avengers|iron man|spider-?man|doom|thanos|loki|wolverine",
    "Mr. Bean": r"mr\.? bean",
    "Among Us": r"among us|impostor",
    "FNAF": r"fnaf|freddy|five nights",
    "Monsters Inc": r"monsters,? inc|sulley|mike wazowski",
    "Up": r"\bup\b.*pixar|carl fredricksen|\bdug\b",
    "Nightmare Before Christmas": r"nightmare before|jack skellington|\bsally\b",
    "Kung Fu Panda": r"kung fu panda|\bpo\b|tai lung",
    "How to Train Your Dragon": r"train your dragon|toothless|hiccup",
    "Scooby-Doo": r"scooby",
    "Peppa Pig": r"peppa",
    "Teen Titans": r"teen titans|starfire|robin",
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("tsv"); ap.add_argument("--min-channels", type=int, default=3)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.tsv, encoding="utf-8"), delimiter="\t"))
    pats = {k: re.compile(v, re.I) for k, v in FRANCHISES.items()}
    agg = defaultdict(list)
    for r in rows:
        for k, p in pats.items():
            if p.search(r["title"]):
                agg[k].append(r)
    base_hit = sum(float(r["outlier_x"]) >= 3 for r in rows) / len(rows)
    print(f"{len(rows)} Shorts. Base rate: {base_hit:.0%} of all Shorts are 3x+ hits.\n")
    out = []
    for k, rs in agg.items():
        chans = {r["channel"].strip() for r in rs}
        if len(chans) < a.min_channels:
            continue
        x = [float(r["outlier_x"]) for r in rs]
        hit_ch = {r["channel"].strip() for r in rs if float(r["outlier_x"]) >= 3}
        out.append((sum(v >= 3 for v in x) / len(x), k, len(rs), len(chans), len(hit_ch),
                    sum(v <= 0.5 for v in x) / len(x), st.median(x)))
    print(f"{'franchise':28s} {'shorts':>6s} {'chans':>5s} {'hit ch':>6s} {'hit %':>6s} {'flop %':>6s} {'median x':>8s}")
    for hr, k, n, c, hc, fr, med in sorted(out, reverse=True):
        print(f"{k:28s} {n:6d} {c:5d} {hc:6d} {hr:6.0%} {fr:6.0%} {med:8.2f}")


if __name__ == "__main__":
    main()
