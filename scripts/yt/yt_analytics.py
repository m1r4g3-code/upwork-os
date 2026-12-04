"""Direct YouTube Data + Analytics API access for our own channel (read only).

First run opens a browser to sign in with the Google account that owns the channel; the token is saved
to .yt_token.json (gitignored) and later runs are silent.

Usage:
  python scripts/yt/yt_analytics.py channel                 channel totals + last 28 days
  python scripts/yt/yt_analytics.py videos [--days 90]      per-video views, avg % viewed, subs gained
  python scripts/yt/yt_analytics.py video <id>              one video: retention curve + traffic sources
  add --json to any command for machine-readable output
"""
import argparse, datetime as dt, json, os, sys
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CLIENT = os.path.join(ROOT, "credentials.json")
TOKEN = os.path.join(ROOT, ".yt_token.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.readonly",
          "https://www.googleapis.com/auth/yt-analytics.readonly",
          "https://www.googleapis.com/auth/youtube.force-ssl"]  # comments: read + reply


def creds():
    c = None
    if os.path.exists(TOKEN):
        saved = json.load(open(TOKEN)).get("scopes", [])
        if set(SCOPES) <= set(saved):  # re-consent when a scope was added
            c = Credentials.from_authorized_user_file(TOKEN, SCOPES)
    if c and c.expired and c.refresh_token:
        c.refresh(Request())
    if not c or not c.valid:
        c = InstalledAppFlow.from_client_secrets_file(CLIENT, SCOPES).run_local_server(port=0, open_browser=True)
    open(TOKEN, "w").write(c.to_json())
    return c


def apis():
    c = creds()
    return build("youtube", "v3", credentials=c), build("youtubeAnalytics", "v2", credentials=c)


def table(resp):
    cols = [h["name"] for h in resp.get("columnHeaders", [])]
    return [dict(zip(cols, r)) for r in resp.get("rows", []) or []]


def report(ya, start, end, metrics, **kw):
    return table(ya.reports().query(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics, **kw).execute())


def channel(yt, ya, days=28):
    ch = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    end = dt.date.today(); start = end - dt.timedelta(days=days)
    last = report(ya, start.isoformat(), end.isoformat(),
                  "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost")
    return dict(id=ch["id"], title=ch["snippet"]["title"], stats=ch["statistics"],
                uploads=ch["contentDetails"]["relatedPlaylists"]["uploads"], last_days=days, last=last[0] if last else {})


def uploads(yt, playlist, limit=200):
    ids, tok = [], None
    while len(ids) < limit:
        r = yt.playlistItems().list(part="contentDetails", playlistId=playlist, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        tok = r.get("nextPageToken")
        if not tok: break
    meta = {}
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()["items"]:
            meta[v["id"]] = dict(title=v["snippet"]["title"], published=v["snippet"]["publishedAt"][:10],
                                 duration=v["contentDetails"]["duration"], views=int(v["statistics"].get("viewCount", 0)))
    return meta


def videos(yt, ya, days=90):
    ch = channel(yt, ya)
    meta = uploads(yt, ch["uploads"])
    end = dt.date.today(); start = end - dt.timedelta(days=days)
    rows = report(ya, start.isoformat(), end.isoformat(),
                  "views,averageViewDuration,averageViewPercentage,likes,subscribersGained",
                  dimensions="video", sort="-views", maxResults=200)
    for r in rows:
        r.update(meta.get(r["video"], {}))
    return dict(channel=ch["title"], days=days, videos=rows)


def video(yt, ya, vid):
    v = yt.videos().list(part="snippet,statistics,contentDetails", id=vid).execute()["items"][0]
    start = v["snippet"]["publishedAt"][:10]; end = dt.date.today().isoformat()
    f = f"video=={vid}"
    totals = report(ya, start, end, "views,averageViewDuration,averageViewPercentage,likes,subscribersGained", filters=f)
    # Shorts: views count every start/replay; engagedViews keeps the older count. Their ratio is the API's closest
    # stand-in for Studio's "viewed vs swiped away". Optional: older API projects may reject the metric.
    try:
        ev = report(ya, start, end, "engagedViews", filters=f)
        if totals and ev:
            totals[0]["engagedViews"] = ev[0].get("engagedViews")
            if totals[0].get("views"):
                totals[0]["engaged_share"] = round(ev[0]["engagedViews"] / totals[0]["views"], 3)
    except Exception as e:
        totals and totals[0].setdefault("engagedViews", f"unavailable: {type(e).__name__}")
    traffic = report(ya, start, end, "views", dimensions="insightTrafficSourceType", filters=f, sort="-views")
    retention = report(ya, start, end, "audienceWatchRatio,relativeRetentionPerformance",
                       dimensions="elapsedVideoTimeRatio", filters=f)
    daily = report(ya, start, end, "views", dimensions="day", filters=f, sort="day")
    return dict(id=vid, title=v["snippet"]["title"], published=start, totals=totals[0] if totals else {},
                traffic=traffic, retention=retention, daily=daily)


def comments(yt, vid):
    r = yt.commentThreads().list(part="snippet,replies", videoId=vid, maxResults=100, order="time").execute()
    out = []
    for t in r["items"]:
        s = t["snippet"]["topLevelComment"]["snippet"]
        out.append(dict(id=t["id"], author=s["authorDisplayName"], text=s["textOriginal"], likes=s["likeCount"],
                        at=s["publishedAt"], replies=[x["snippet"]["textOriginal"] for x in t.get("replies", {}).get("comments", [])]))
    return out


def reply(yt, parent_id, text):
    """Post a public reply as the channel. Only run with text the owner approved."""
    return yt.comments().insert(part="snippet", body={"snippet": {"parentId": parent_id, "textOriginal": text}}).execute()["id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["channel", "videos", "video", "comments", "reply"])
    ap.add_argument("id", nargs="?")
    ap.add_argument("text", nargs="?")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    yt, ya = apis()
    if a.cmd == "comments":
        for c in comments(yt, a.id):
            print(f"{c['id']}  {c['at'][:16]}  {c['author']}  (+{c['likes']}): {c['text']}  | replies: {c['replies']}")
        return
    if a.cmd == "reply":
        print("posted", reply(yt, a.id, a.text)); return
    out = channel(yt, ya) if a.cmd == "channel" else videos(yt, ya, a.days) if a.cmd == "videos" else video(yt, ya, a.id)
    if a.json:
        print(json.dumps(out, indent=1)); return
    if a.cmd == "channel":
        s = out["stats"]
        print(f"{out['title']}  subs {s.get('subscriberCount')}  views {s.get('viewCount')}  videos {s.get('videoCount')}")
        print(f"last {out['last_days']} days: {out['last']}")
    elif a.cmd == "videos":
        print(f"{out['channel']}: last {out['days']} days")
        for r in out["videos"]:
            print(f"{r['views']:>9,}  {r['averageViewPercentage']:5.1f}% viewed  {r['averageViewDuration']:>4}s  "
                  f"+{r['subscribersGained']} subs  {r.get('published', '')}  {r.get('title', r['video'])}")
    else:
        print(out["title"], out["published"], out["totals"])
        print("traffic:", ", ".join(f"{t['insightTrafficSourceType']} {t['views']}" for t in out["traffic"]))
        print("retention (share of video -> share still watching):")
        for r in out["retention"][::5]:
            print(f"  {r['elapsedVideoTimeRatio']:.2f}  {r['audienceWatchRatio']:.2f}")


if __name__ == "__main__":
    main()
