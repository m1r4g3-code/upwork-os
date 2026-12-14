"""YouTube channel analytics (read-only) for the OS.

First run opens a browser to authorize the YouTube channel account; the token is saved to token_youtube.json
(separate from the Gmail token). Read-only scopes: it can never upload, edit or delete anything.

  python scripts/yt_analytics.py                 # channel summary + last 10 videos
  python scripts/yt_analytics.py --video VIDEO_ID # deep dive: daily views, retention curve, traffic sources
  python scripts/yt_analytics.py --days 7

Note: impressions, impressions CTR and Shorts "viewed vs swiped away" are not exposed by YouTube's API.
For those, a screenshot of Studio > Analytics > Reach / Engagement is still needed.
"""
import argparse, datetime as dt, json, os, sys
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCOPES = ["https://www.googleapis.com/auth/youtube.readonly", "https://www.googleapis.com/auth/yt-analytics.readonly"]
TOKEN = os.path.join(ROOT, "token_youtube.json")

def auth():
    creds = Credentials.from_authorized_user_file(TOKEN, SCOPES) if os.path.exists(TOKEN) else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token: creds.refresh(Request())
        else: creds = InstalledAppFlow.from_client_secrets_file(os.path.join(ROOT, "credentials.json"), SCOPES).run_local_server(port=0)
        open(TOKEN, "w").write(creds.to_json())
    return build("youtube", "v3", credentials=creds), build("youtubeAnalytics", "v2", credentials=creds)

def report(ya, start, end, metrics, dims=None, filters=None, sort=None, maxr=None):
    q = dict(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics)
    if dims: q["dimensions"] = dims
    if filters: q["filters"] = filters
    if sort: q["sort"] = sort
    if maxr: q["maxResults"] = maxr
    r = ya.reports().query(**q).execute()
    cols = [h["name"] for h in r.get("columnHeaders", [])]
    return [dict(zip(cols, row)) for row in r.get("rows", [])]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--video"); ap.add_argument("--days", type=int, default=28); a = ap.parse_args()
    yt, ya = auth()
    ch = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    end = dt.date.today().isoformat(); start = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()
    print(f"CHANNEL  {ch['snippet']['title']}  subs {ch['statistics'].get('subscriberCount')}  views {ch['statistics'].get('viewCount')}  videos {ch['statistics'].get('videoCount')}")
    M = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained"
    if not a.video:
        up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        items = yt.playlistItems().list(part="contentDetails,snippet", playlistId=up, maxResults=10).execute()["items"]
        ids = [i["contentDetails"]["videoId"] for i in items]
        stats = {v["id"]: v for v in yt.videos().list(part="statistics,contentDetails,snippet", id=",".join(ids)).execute()["items"]}
        print(f"\nLAST {len(ids)} UPLOADS ({start} -> {end})")
        for vid in ids:
            v = stats[vid]; rows = report(ya, start, end, M, filters=f"video=={vid}"); r = rows[0] if rows else {}
            print(f"- {v['snippet']['title'][:60]:60} | {vid} | published {v['snippet']['publishedAt'][:16]} | dur {v['contentDetails']['duration']}")
            print(f"    views {r.get('views', 0)}  avg view {r.get('averageViewDuration', 0)}s ({r.get('averageViewPercentage', 0):.0f}%)  watch-min {r.get('estimatedMinutesWatched', 0)}  likes {r.get('likes', 0)}  comments {r.get('comments', 0)}  shares {r.get('shares', 0)}  subs+ {r.get('subscribersGained', 0)}")
        return
    vid = a.video; F = f"video=={vid}"
    v = yt.videos().list(part="snippet,statistics,contentDetails", id=vid).execute()["items"][0]
    print(f"\nVIDEO  {v['snippet']['title']}  ({v['contentDetails']['duration']})  public views {v['statistics'].get('viewCount')}")
    print("TOTALS", json.dumps(report(ya, start, end, M, filters=F)))
    print("\nDAILY"); [print(" ", r) for r in report(ya, start, end, "views,averageViewPercentage,subscribersGained", dims="day", filters=F, sort="day")]
    print("\nTRAFFIC SOURCES"); [print(" ", r) for r in report(ya, start, end, "views,estimatedMinutesWatched", dims="insightTrafficSourceType", filters=F, sort="-views")]
    print("\nCOUNTRIES"); [print(" ", r) for r in report(ya, start, end, "views,averageViewPercentage", dims="country", filters=F, sort="-views", maxr=10)]
    print("\nAUDIENCE RETENTION (share of the video watched -> share of viewers still watching)")
    for r in report(ya, start, end, "audienceWatchRatio,relativeRetentionPerformance", dims="elapsedVideoTimeRatio", filters=F, sort="elapsedVideoTimeRatio"):
        t = r["elapsedVideoTimeRatio"]
        if round(t * 100) % 5 == 0: print(f"  {t:4.2f}  watch {r['audienceWatchRatio']:.2f}  vs similar {r['relativeRetentionPerformance']:.2f}")

if __name__ == "__main__":
    try: main()
    except Exception as e: print("ERROR:", e); sys.exit(1)
