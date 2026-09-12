#!/usr/bin/env python3
"""
upworkmrr_scraper.py -- upworkmrr.com leaderboard and profile scraper.

Opens the page in Chrome (real browser, bypasses Cloudflare Turnstile),
watches clipboard for Ctrl+A + Ctrl+C, then parses the data.

USAGE:
  # Skill leaderboard (n8n, claude, ai-automation, etc.)
  python scripts/upworkmrr_scraper.py --skill n8n
  python scripts/upworkmrr_scraper.py --skill claude

  # Country leaderboard
  python scripts/upworkmrr_scraper.py --country nigeria

  # Profile lookup (paste Upwork URL into the search box when Chrome opens)
  python scripts/upworkmrr_scraper.py --profile https://www.upwork.com/freelancers/~011b48d2eabbfa6361

  # Compare multiple profiles
  python scripts/upworkmrr_scraper.py --compare
"""

import sys
import re
import time
import json
import webbrowser
import argparse
from pathlib import Path
from datetime import datetime

try:
    import pyperclip
except ImportError:
    print("ERROR: pyperclip not installed. Run:  pip install pyperclip")
    sys.exit(1)

BASE_URL = "https://www.upworkmrr.com"
ROOT = Path(__file__).parent.parent.parent


# ---------------------------------------------------------------------------
# Clipboard watcher
# ---------------------------------------------------------------------------

def watch_clipboard(timeout=180, prompt_label="leaderboard", min_length=300) -> str:
    old = pyperclip.paste()
    print()
    print("  +------------------------------------------------------------+")
    print(f"  |  Chrome is open on the {prompt_label:<30}  |")
    print("  |  When the page loads:                                      |")
    print("  |    1. Click a blank area on the page (NOT the search box)  |")
    print("  |    2. Press Ctrl+A  (select all)                           |")
    print("  |    3. Press Ctrl+C  (copy)                                 |")
    print("  |  Script auto-detects. No Enter needed.                     |")
    print("  +------------------------------------------------------------+")
    print()
    print("  Watching clipboard...", end="", flush=True)

    for _ in range(timeout):
        time.sleep(1)
        current = pyperclip.paste()
        if current != old and len(current) > min_length:
            print(" got it!")
            return current
        sys.stdout.write(".")
        sys.stdout.flush()

    print()
    print("  Timeout — no clipboard content detected.")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_profile(text: str) -> dict:
    """
    Parse clipboard text from a upworkmrr profile page.
    Handles the layout seen in screenshots:
      Name, Title, Country Rate JSS Reviews Since
      MRR $X / World #N / Country #N
      RECENT EARNINGS $X ...
      TOTAL EARNINGS $X ...
      AVG. PER PROJECT $X ...
      RECENT PROJECTS N ...
      TOTAL PROJECTS N ...
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    result = {}

    # Strip navigation boilerplate
    noise = {"UpworkMRR", "Skill Leaderboards", "Country Leaderboards", "About",
             "Back to Leaderboard", "NAVIGATION", "Leaderboard", "All Skills",
             "All Countries", "Lancer.app", "POPULAR SKILLS", "TOP COUNTRIES",
             "FROM THE MAKER", "Video", "Share", "Upwork"}

    clean = [l for l in lines if l not in noise and not l.startswith("©") and
             not l.startswith("Built by") and not l.startswith("LinkedIn") and
             not l.startswith("YouTube") and not l.startswith("Instagram") and
             len(l) > 1]

    # Name is usually first clean line
    if clean:
        result["name"] = clean[0]

    # Title (pipe-separated)
    for line in clean[1:4]:
        if "|" in line:
            result["title"] = line
            break

    # Rate, JSS, reviews, since
    for line in clean:
        rate_m = re.search(r'\$(\d+)/hr', line)
        if rate_m:
            result["rate"] = f"${rate_m.group(1)}/hr"
        jss_m = re.search(r'(\d+)% JSS', line)
        if jss_m:
            result["jss"] = f"{jss_m.group(1)}%"
        reviews_m = re.search(r'(\d+\.\d+)\s*\((\d+)\)', line)
        if reviews_m:
            result["rating"] = reviews_m.group(1)
            result["reviews"] = reviews_m.group(2)
        since_m = re.search(r'Since\s+(\w+\s+\d{4})', line)
        if since_m:
            result["since"] = since_m.group(1)
        country_m = re.search(r'NG\s+(.+?),\s+Nigeria', line)
        if country_m:
            result["location"] = f"{country_m.group(1)}, Nigeria"

    # Stat blocks: label -> value -> world rank -> country rank
    stat_labels = ["MRR", "RECENT EARNINGS", "TOTAL EARNINGS",
                   "AVG. PER PROJECT", "RECENT PROJECTS", "TOTAL PROJECTS"]
    stat_keys   = ["mrr", "recent_earnings", "total_earnings",
                   "avg_per_project", "recent_projects", "total_projects"]

    stats = {}
    i = 0
    while i < len(clean):
        line = clean[i].upper()
        for label, key in zip(stat_labels, stat_keys):
            if label in line and label == clean[i].upper():
                # Next line should be the value
                if i + 1 < len(clean):
                    val = clean[i + 1]
                    stat = {"value": val}
                    # Look for World and Country rank in following lines
                    for j in range(i + 2, min(i + 6, len(clean))):
                        wm = re.search(r'#([\d,]+)\s*/\s*([\d,]+)', clean[j])
                        if wm:
                            if "world" not in stat:
                                stat["world_rank"] = clean[j]
                            elif "country" not in stat:
                                stat["country_rank"] = clean[j]
                    # Try specific world/country lines
                    for j in range(i + 2, min(i + 8, len(clean))):
                        if re.search(r'#[\d,]+\s*/\s*[\d,]+', clean[j]):
                            if "world_rank" not in stat:
                                stat["world_rank"] = clean[j]
                            elif "country_rank" not in stat:
                                stat["country_rank"] = clean[j]
                                break
                    stats[key] = stat
        i += 1

    result["stats"] = stats
    return result


def parse_leaderboard(text: str, skill_or_country: str) -> list:
    """
    Parse clipboard text from a leaderboard page.
    The table columns are: # FREELANCER MRR LIFETIME JOBS PER_JOB JOINED
    After Ctrl+A Ctrl+C the text comes in line-by-line.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # Find where the actual data starts (after column headers)
    header_idx = None
    for i, line in enumerate(lines):
        if any(kw in line.upper() for kw in ["FREELANCER", "MRR", "MONTHLY RECURRING"]):
            header_idx = i
            break

    if header_idx is None:
        # Try to find first numbered rank
        for i, line in enumerate(lines):
            if re.match(r'^\d+$', line) and i + 1 < len(lines):
                header_idx = i - 1
                break

    data_lines = lines[header_idx + 1:] if header_idx is not None else lines

    # Remove footer noise
    footer_markers = ["All earnings data", "NAVIGATION", "POPULAR SKILLS",
                      "TOP COUNTRIES", "© 2026", "Built by"]
    clean = []
    for line in data_lines:
        if any(line.startswith(m) for m in footer_markers):
            break
        # Skip pure column header repetitions
        if line.upper() in ["MRR", "LIFETIME", "JOBS", "PER JOB", "JOINED",
                             "FREELANCER", "#", "RANK BY SELECTED METRIC",
                             "MONTHLY RECURRING REVENUE (6-MONTH AVG)",
                             "ALL-TIME LIFETIME EARNINGS ON UPWORK",
                             "TOTAL NUMBER OF COMPLETED CONTRACTS",
                             "AVERAGE EARNINGS PER CONTRACT",
                             "YEAR JOINED UPWORK"]:
            continue
        clean.append(line)

    # Parse rows: pattern is rank / name / $MRR / $lifetime / jobs / $per_job / year / country_flag
    freelancers = []
    i = 0
    while i < len(clean):
        # Rank is a bare number
        if re.match(r'^\d+$', clean[i]):
            rank = int(clean[i])
            entry = {"rank": rank}
            i += 1
            # Name — next non-numeric, non-dollar line
            if i < len(clean) and not re.match(r'^\$', clean[i]) and not re.match(r'^\d+$', clean[i]):
                entry["name"] = clean[i]
                i += 1
            # MRR
            if i < len(clean) and re.match(r'^\$[\d,]+', clean[i]):
                entry["mrr"] = clean[i]
                i += 1
            # Lifetime
            if i < len(clean) and re.match(r'^\$[\d,]+', clean[i]):
                entry["lifetime"] = clean[i]
                i += 1
            # Jobs
            if i < len(clean) and re.match(r'^\d+$', clean[i]):
                entry["jobs"] = clean[i]
                i += 1
            # Per job
            if i < len(clean) and re.match(r'^\$[\d,]+', clean[i]):
                entry["per_job"] = clean[i]
                i += 1
            # Joined year
            if i < len(clean) and re.match(r'^20\d\d$', clean[i]):
                entry["joined"] = clean[i]
                i += 1
            # Country code (2-letter)
            if i < len(clean) and re.match(r'^[A-Z]{2}$', clean[i]):
                entry["country"] = clean[i]
                i += 1
            if "name" in entry:
                freelancers.append(entry)
        else:
            i += 1

    return freelancers


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

def display_profile(data: dict, label: str = ""):
    print()
    print("=" * 62)
    if label:
        print(f"  PROFILE: {label}")
    print(f"  {data.get('name', 'Unknown')}")
    print(f"  {data.get('title', '')}")
    loc = data.get('location', '')
    rate = data.get('rate', '')
    jss = data.get('jss', '')
    reviews = data.get('reviews', '')
    rating = data.get('rating', '')
    since = data.get('since', '')
    meta = " | ".join(x for x in [loc, rate, jss,
                                    f"{rating} ({reviews} reviews)" if reviews else "",
                                    f"Since {since}" if since else ""] if x)
    print(f"  {meta}")
    print("-" * 62)
    stats = data.get("stats", {})
    stat_display = [
        ("MRR",             stats.get("mrr", {})),
        ("Recent Earnings", stats.get("recent_earnings", {})),
        ("Total Earnings",  stats.get("total_earnings", {})),
        ("Avg Per Project", stats.get("avg_per_project", {})),
        ("Recent Projects", stats.get("recent_projects", {})),
        ("Total Projects",  stats.get("total_projects", {})),
    ]
    for label_s, s in stat_display:
        if s:
            world = s.get("world_rank", "")
            country = s.get("country_rank", "")
            print(f"  {label_s:<18} {s.get('value',''):>10}   "
                  f"World: {world:<22} Nigeria: {country}")
    print("=" * 62)


def display_leaderboard(rows: list, title: str):
    print()
    print("=" * 80)
    print(f"  {title}")
    print(f"  {len(rows)} rows parsed")
    print("-" * 80)
    print(f"  {'#':>4}  {'Name':<28}  {'MRR':>10}  {'Lifetime':>12}  {'Jobs':>5}  {'Per Job':>8}  {'CC'}")
    print("-" * 80)
    for row in rows:
        print(f"  {row.get('rank',''):>4}  {row.get('name',''):28.28}  "
              f"{row.get('mrr',''):>10}  {row.get('lifetime',''):>12}  "
              f"{row.get('jobs',''):>5}  {row.get('per_job',''):>8}  "
              f"{row.get('country','')}")
    print("=" * 80)


# ---------------------------------------------------------------------------
# Flows
# ---------------------------------------------------------------------------

def flow_skill(skill: str):
    slug = skill.lower().replace(" ", "-")
    url = f"{BASE_URL}/skills/{slug}"
    webbrowser.open(url)
    time.sleep(2)
    text = watch_clipboard(prompt_label=f"n8n leaderboard" if skill == "n8n" else f"{skill} leaderboard")
    rows = parse_leaderboard(text, skill)
    display_leaderboard(rows, f"upworkmrr — {skill} skill leaderboard")
    # Save
    out = ROOT / "outputs" / "intel" / f"{datetime.now().strftime('%Y-%m-%d')}-upworkmrr-{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"skill": skill, "rows": rows}, indent=2))
    print(f"\n  Saved -> {out}")


def flow_country(country: str):
    slug = country.lower().replace(" ", "-")
    url = f"{BASE_URL}/countries/{slug}"
    webbrowser.open(url)
    time.sleep(2)
    text = watch_clipboard(prompt_label=f"{country} leaderboard")
    rows = parse_leaderboard(text, country)
    display_leaderboard(rows, f"upworkmrr — {country} country leaderboard")
    out = ROOT / "outputs" / "intel" / f"{datetime.now().strftime('%Y-%m-%d')}-upworkmrr-{slug}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"country": country, "rows": rows}, indent=2))
    print(f"\n  Saved -> {out}")


def flow_profile(upwork_url: str, label: str = "", person_id: str = ""):
    """
    Opens the upworkmrr profile page directly.
    If person_id is given, goes straight to /freelancer/{id}.
    Otherwise opens homepage for manual search.
    """
    if person_id:
        target_url = f"{BASE_URL}/freelancer/{person_id}"
    elif upwork_url.startswith(BASE_URL):
        # already a upworkmrr URL
        target_url = upwork_url
    else:
        target_url = None

    print()
    if target_url:
        print(f"  Opening: {target_url}")
        webbrowser.open(target_url)
        time.sleep(2)
    else:
        print("  ================================================================")
        print(f"  Upwork URL: {upwork_url}")
        print("  1. Chrome will open upworkmrr.com")
        print("  2. Find the search box and paste the Upwork URL (Ctrl+V)")
        print("  3. Press Enter — wait for the profile page to load")
        print("  ================================================================")
        input("  Press Enter to open Chrome...")
        webbrowser.open(BASE_URL)
        time.sleep(3)

    text = watch_clipboard(prompt_label="profile page", timeout=300, min_length=300)
    data = parse_profile(text)
    display_profile(data, label=label or upwork_url)
    return data


def flow_compare():
    """Compare Emmanuel, Oba, and Cyrus side by side."""
    # person_id = numeric upworkmrr ID (from upworkmrr.com/freelancer/{id})
    # Leave person_id blank if unknown — will fall back to homepage search
    profiles = [
        ("Emmanuel (You)", "https://www.upwork.com/freelancers/~011b48d2eabbfa6361", "1938897317521168012"),
        ("Oba",            "https://www.upwork.com/freelancers/~01aadc86ab0654f5d8", ""),
        ("Cyrus",          "https://www.upwork.com/freelancers/~015d16f34a8eeb1ea7", ""),
    ]
    results = []
    for label, url, pid in profiles:
        print(f"\n>>> Next profile: {label}")
        data = flow_profile(url, label=label, person_id=pid)
        results.append(data)
        if label != profiles[-1][0]:
            input("\n  Press Enter when ready for next profile... ")

    # Side-by-side summary
    print()
    print("=" * 80)
    print("  COMPARISON SUMMARY")
    print("-" * 80)
    metrics = ["mrr", "total_earnings", "recent_earnings", "total_projects"]
    metric_labels = ["MRR", "Total Earned", "Recent Earned", "Total Jobs"]
    labels = [p[0] for p in profiles]
    print(f"  {'Metric':<20} " + "  ".join(f"{l:<20}" for l in labels))
    print("-" * 80)
    for m, ml in zip(metrics, metric_labels):
        vals = []
        for r in results:
            v = r.get("stats", {}).get(m, {}).get("value", "--")
            vals.append(v)
        print(f"  {ml:<20} " + "  ".join(f"{v:<20}" for v in vals))
    print("=" * 80)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="upworkmrr.com scraper — real Chrome, clipboard-based")
    parser.add_argument("--skill",    help="Skill leaderboard (e.g. n8n, claude)")
    parser.add_argument("--country",  help="Country leaderboard (e.g. nigeria)")
    parser.add_argument("--profile",  help="Upwork profile URL to look up on upworkmrr")
    parser.add_argument("--id",       help="upworkmrr person_id (numeric) — opens profile directly, e.g. 1938897317521168012")
    parser.add_argument("--compare",  action="store_true",
                        help="Compare Emmanuel, Oba, Cyrus side by side")
    args = parser.parse_args()

    if args.compare:
        flow_compare()
    elif args.id:
        flow_profile("", person_id=args.id)
    elif args.profile:
        flow_profile(args.profile)
    elif args.skill:
        flow_skill(args.skill)
    elif args.country:
        flow_country(args.country)
    else:
        parser.print_help()
        print()
        print("Quick examples:")
        print("  python scripts/upworkmrr_scraper.py --skill n8n")
        print("  python scripts/upworkmrr_scraper.py --skill claude")
        print("  python scripts/upworkmrr_scraper.py --country nigeria")
        print("  python scripts/upworkmrr_scraper.py --profile https://www.upwork.com/freelancers/~011b48d2eabbfa6361")
        print("  python scripts/upworkmrr_scraper.py --compare")


if __name__ == "__main__":
    main()
