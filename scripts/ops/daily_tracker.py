#!/usr/bin/env python3
"""
Daily Outreach Rhythm Tracker.

Tracks how many cold outreach messages are sent each day.
Computes streak, weekly stats, and target progress.
Integrates with heartbeat.py for daily rhythm visibility.

Storage: logs/outreach_rhythm.json

Usage:
  python scripts/daily_tracker.py --log 5          # log 5 sends for today
  python scripts/daily_tracker.py --log 1 --reply  # log 1 send + mark 1 reply
  python scripts/daily_tracker.py --status          # today's stats
  python scripts/daily_tracker.py --weekly          # last 7 days
  python scripts/daily_tracker.py --reset-today     # clear today's count (if logged wrong)
"""

import sys
import json
import argparse
from pathlib import Path
from datetime import datetime, date, timedelta

ROOT      = Path(__file__).resolve().parents[2]
LOGS_DIR  = ROOT / "logs"
DATA_FILE = LOGS_DIR / "outreach_rhythm.json"

DAILY_TARGET = 10  # messages per day


# ─── Storage ─────────────────────────────────────────────────────────────────

def load() -> dict:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        return {"days": {}, "total_sent": 0, "total_replied": 0}
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"days": {}, "total_sent": 0, "total_replied": 0}


def save(data: dict) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ─── Logic ───────────────────────────────────────────────────────────────────

def today_str() -> str:
    return date.today().isoformat()


def log_sends(n: int, replies: int = 0) -> dict:
    data = load()
    td   = today_str()
    if td not in data["days"]:
        data["days"][td] = {"sent": 0, "replied": 0}
    data["days"][td]["sent"]    += n
    data["days"][td]["replied"] += replies
    data["total_sent"]          += n
    data["total_replied"]       += replies
    save(data)
    return data["days"][td]


def compute_streak(days: dict) -> int:
    """Consecutive calendar days with at least 1 send (ending today or yesterday)."""
    today = date.today()
    streak = 0
    for i in range(365):
        d = (today - timedelta(days=i)).isoformat()
        day_data = days.get(d, {})
        if day_data.get("sent", 0) > 0:
            streak += 1
        else:
            break
    return streak


def get_weekly(days: dict) -> list:
    """Last 7 days of data, most recent first."""
    today = date.today()
    result = []
    for i in range(7):
        d = (today - timedelta(days=i)).isoformat()
        day_data = days.get(d, {"sent": 0, "replied": 0})
        result.append({"date": d, **day_data})
    return result


def status_text(verbose: bool = False) -> str:
    data   = load()
    days   = data.get("days", {})
    td     = today_str()
    today_data = days.get(td, {"sent": 0, "replied": 0})
    sent   = today_data.get("sent", 0)
    replied = today_data.get("replied", 0)
    streak = compute_streak(days)
    remaining = max(0, DAILY_TARGET - sent)
    weekly = get_weekly(days)
    week_sent = sum(d.get("sent", 0) for d in weekly)
    week_replied = sum(d.get("replied", 0) for d in weekly)
    reply_rate = round((week_replied / week_sent * 100)) if week_sent > 0 else 0

    lines = []
    lines.append(f"Streak: {streak} day{'s' if streak != 1 else ''} | Today: {sent}/{DAILY_TARGET} sent | Replies today: {replied}")
    lines.append(f"This week: {week_sent} sent, {week_replied} replied ({reply_rate}%)")
    if remaining > 0:
        lines.append(f"Target: {remaining} more to hit {DAILY_TARGET} today.")
    else:
        lines.append(f"Target: daily target hit.")

    if verbose:
        lines.append("\nLast 7 days:")
        for day in weekly:
            bar = "#" * day["sent"] + "-" * max(0, DAILY_TARGET - day["sent"])
            bar = bar[:DAILY_TARGET]
            lines.append(f"  {day['date']}  {day['sent']:>2} sent  {day['replied']} replied  [{bar}]")

    return "\n".join(lines)


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Upwork OS — Daily Outreach Rhythm Tracker")
    parser.add_argument("--log",         type=int, default=0, help="Log N sends for today")
    parser.add_argument("--reply",       action="store_true", help="Also log 1 reply (use with --log)")
    parser.add_argument("--status",      action="store_true", help="Show today's rhythm")
    parser.add_argument("--weekly",      action="store_true", help="Show last 7 days")
    parser.add_argument("--reset-today", action="store_true", help="Clear today's count")
    args = parser.parse_args()

    if args.log > 0:
        replies = 1 if args.reply else 0
        result  = log_sends(args.log, replies)
        print(f"Logged {args.log} send{'s' if args.log != 1 else ''}" +
              (f" + {replies} reply" if replies else "") +
              f". Today: {result['sent']}/{DAILY_TARGET}")
        print(status_text())
        return

    if args.reset_today:
        data = load()
        td   = today_str()
        if td in data["days"]:
            removed = data["days"].pop(td)
            data["total_sent"]   -= removed.get("sent", 0)
            data["total_replied"] -= removed.get("replied", 0)
            save(data)
            print(f"Cleared today's count ({removed.get('sent',0)} sends).")
        else:
            print("No data for today to clear.")
        return

    # Default: show status
    verbose = args.weekly or args.status
    print(status_text(verbose=verbose))


if __name__ == "__main__":
    main()
