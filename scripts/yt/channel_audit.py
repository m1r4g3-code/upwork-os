"""Pull every upload of a channel and measure it: views, likes, comments, length, age, views per day,
and how far each video sits above or below the channel median (separately for Shorts and long form).
Usage: python scripts/yt/channel_audit.py @handle out_dir
Writes out_dir/<handle>/videos.json and videos.tsv, and prints a summary.
"""
import sys, os, json, re, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import yt_analytics as y


def secs(iso):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m: return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def main():
    handle, out = sys.argv[1], sys.argv[2]
    yt, _ = y.apis()
    ch = yt.channels().list(part="snippet,statistics,contentDetails", forHandle=handle).execute()["items"][0]
    pl = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=pl, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        tok = r.get("nextPageToken")
        if not tok: break
    now = dt.datetime.now(dt.timezone.utc)
    rows = []
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()["items"]:
            s, sn = v["statistics"], v["snippet"]
            pub = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00"))
            L = secs(v["contentDetails"]["duration"])
            age = max((now - pub).total_seconds() / 86400, 0.1)
            views = int(s.get("viewCount", 0))
            rows.append(dict(id=v["id"], title=sn["title"], published=sn["publishedAt"][:10], length_s=L,
                             kind="short" if L <= 180 else "long", views=views,
                             likes=int(s.get("likeCount", 0)), comments=int(s.get("commentCount", 0)),
                             age_days=round(age, 1), views_per_day=round(views / age, 1),
                             tags=sn.get("tags", []), description=sn.get("description", "")[:600]))
    for kind in ("short", "long"):
        grp = [r for r in rows if r["kind"] == kind and r["age_days"] >= 30] or [r for r in rows if r["kind"] == kind]
        med = st.median([r["views"] for r in grp]) if grp else 0
        for r in rows:
            if r["kind"] == kind:
                r["x_median"] = round(r["views"] / med, 2) if med else None
    d = os.path.join(out, handle.lstrip("@"))
    os.makedirs(d, exist_ok=True)
    meta = dict(handle=handle, id=ch["id"], title=ch["snippet"]["title"], stats=ch["statistics"],
                pulled=now.isoformat()[:16], videos=sorted(rows, key=lambda r: r["published"]))
    json.dump(meta, open(os.path.join(d, "videos.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(os.path.join(d, "videos.tsv"), "w", encoding="utf-8") as f:
        f.write("published\tkind\tlength_s\tviews\tx_median\tlikes\tcomments\tviews_per_day\ttitle\turl\n")
        for r in meta["videos"]:
            f.write(f"{r['published']}\t{r['kind']}\t{r['length_s']}\t{r['views']}\t{r['x_median']}\t{r['likes']}\t"
                    f"{r['comments']}\t{r['views_per_day']}\t{r['title']}\thttps://youtu.be/{r['id']}\n")
    print(f"{meta['title']} ({handle}): {ch['statistics'].get('subscriberCount')} subs, {len(rows)} videos")
    for kind in ("long", "short"):
        g = [r for r in rows if r["kind"] == kind]
        if not g: continue
        v = sorted(r["views"] for r in g)
        print(f"  {kind}: n={len(g)} median views {int(st.median(v)):,}  top {v[-1]:,}  "
              f"median length {int(st.median(r['length_s'] for r in g))} s")
    print(f"  written: {d}")


if __name__ == "__main__":
    main()
