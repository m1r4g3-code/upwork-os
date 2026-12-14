"""
linkedin_analytics.py — LinkedIn Campaign Analytics

Fetches ad campaign data from a LinkedIn Ad Account.
Requires Marketing Developer Platform approval (r_ads + r_ads_reporting scopes).

Usage:
  # List all ad accounts you have access to
  python scripts/linkedin_analytics.py --accounts

  # Campaign summary for an account (last 30 days)
  python scripts/linkedin_analytics.py --account <account_id>

  # Campaign analytics for specific date range
  python scripts/linkedin_analytics.py --account <account_id> --start 2026-09-01 --end 2026-09-26

  # Single campaign breakdown
  python scripts/linkedin_analytics.py --campaign <campaign_id> --account <account_id>

  # Organic page analytics (does NOT need MDP — just r_organization_social)
  python scripts/linkedin_analytics.py --page <organization_id>
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent.parent))
from scripts.linkedin_auth import get_valid_token, authorize

BASE = "https://api.linkedin.com/v2"
ADS  = "https://api.linkedin.com/rest"

HEADERS_V2 = {
    "X-Restli-Protocol-Version": "2.0.0",
    "LinkedIn-Version": "202406",
}


def _auth_headers() -> dict:
    token = get_valid_token()
    if not token:
        print("Token expired or missing. Re-authorizing...")
        token = authorize()
    return {"Authorization": f"Bearer {token}", **HEADERS_V2}


def _get(url: str, params: dict = None) -> dict:
    resp = requests.get(url, headers=_auth_headers(), params=params, timeout=15)
    if resp.status_code == 403:
        print(f"403 Forbidden — this endpoint requires Marketing Developer Platform approval.")
        print(f"URL: {url}")
        sys.exit(1)
    if not resp.ok:
        print(f"API error {resp.status_code}: {resp.text}")
        sys.exit(1)
    return resp.json()


# ── Ad accounts ───────────────────────────────────────────────────────────────

def list_ad_accounts():
    data = _get(f"{ADS}/adAccountsV2", params={"q": "search", "search.type.values[0]": "BUSINESS"})
    accounts = data.get("elements", [])
    if not accounts:
        print("No ad accounts found. You may need Marketing Developer Platform approval,")
        print("or this LinkedIn profile has no ad account.")
        return

    print(f"\n{'ID':<20} {'Name':<40} {'Status'}")
    print("-" * 75)
    for a in accounts:
        acct_id = a.get("id", "")
        name    = a.get("name", "")
        status  = a.get("status", "")
        print(f"{acct_id:<20} {name:<40} {status}")


# ── Campaign summary ──────────────────────────────────────────────────────────

def list_campaigns(account_id: str):
    data = _get(
        f"{ADS}/adCampaignsV2",
        params={
            "q":         "search",
            "search.account.values[0]": f"urn:li:sponsoredAccount:{account_id}",
        }
    )
    campaigns = data.get("elements", [])
    if not campaigns:
        print(f"No campaigns found for account {account_id}.")
        return []

    print(f"\n{'Campaign ID':<20} {'Name':<50} {'Status':<15} {'Objective'}")
    print("-" * 100)
    for c in campaigns:
        cid       = str(c.get("id", ""))
        name      = c.get("name", "")[:48]
        status    = c.get("status", "")
        objective = c.get("objectiveType", "")
        print(f"{cid:<20} {name:<50} {status:<15} {objective}")

    return [str(c["id"]) for c in campaigns]


# ── Analytics ─────────────────────────────────────────────────────────────────

def _date_range(start_str: str, end_str: str) -> tuple[dict, dict]:
    s = datetime.strptime(start_str, "%Y-%m-%d")
    e = datetime.strptime(end_str,   "%Y-%m-%d")
    return (
        {"year": s.year, "month": s.month, "day": s.day},
        {"year": e.year, "month": e.month, "day": e.day},
    )


def campaign_analytics(account_id: str, start: str, end: str, campaign_id: str = None):
    sd, ed = _date_range(start, end)

    params = {
        "q":                  "analytics",
        "pivot":              "CAMPAIGN",
        "dateRange.start.year":  sd["year"],
        "dateRange.start.month": sd["month"],
        "dateRange.start.day":   sd["day"],
        "dateRange.end.year":    ed["year"],
        "dateRange.end.month":   ed["month"],
        "dateRange.end.day":     ed["day"],
        "timeGranularity":    "ALL",
        "accounts[0]":        f"urn:li:sponsoredAccount:{account_id}",
        "fields":             "impressions,clicks,costInLocalCurrency,costInUsd,conversions,opens,sends",
    }

    if campaign_id:
        params["campaigns[0]"] = f"urn:li:sponsoredCampaign:{campaign_id}"

    data = _get(f"{ADS}/adAnalyticsV2", params=params)
    elements = data.get("elements", [])

    if not elements:
        print(f"No analytics data found for {start} to {end}.")
        return

    print(f"\nCampaign Analytics: {start} to {end}")
    print(f"Account: {account_id}")
    if campaign_id:
        print(f"Campaign: {campaign_id}")
    print("-" * 80)

    totals = {"impressions": 0, "clicks": 0, "spend_usd": 0.0, "conversions": 0}

    for el in elements:
        pivot = el.get("pivotValues", [""])[0].split(":")[-1]
        imp   = el.get("impressions", 0)
        clks  = el.get("clicks", 0)
        spend = el.get("costInUsd", 0.0)
        conv  = el.get("conversions", 0)
        ctr   = f"{(clks / imp * 100):.2f}%" if imp else "0.00%"
        cpc   = f"${spend / clks:.2f}" if clks else "N/A"

        print(f"\nCampaign: {pivot}")
        print(f"  Impressions:  {imp:>10,}")
        print(f"  Clicks:       {clks:>10,}  (CTR: {ctr})")
        print(f"  Spend (USD):  ${spend:>9,.2f}  (CPC: {cpc})")
        print(f"  Conversions:  {conv:>10,}")

        totals["impressions"]  += imp
        totals["clicks"]       += clks
        totals["spend_usd"]    += spend
        totals["conversions"]  += conv

    if len(elements) > 1:
        overall_ctr = f"{(totals['clicks'] / totals['impressions'] * 100):.2f}%" if totals["impressions"] else "0.00%"
        print(f"\n{'=' * 40}")
        print(f"TOTALS")
        print(f"  Impressions:  {totals['impressions']:>10,}")
        print(f"  Clicks:       {totals['clicks']:>10,}  (CTR: {overall_ctr})")
        print(f"  Spend (USD):  ${totals['spend_usd']:>9,.2f}")
        print(f"  Conversions:  {totals['conversions']:>10,}")


# ── Organic page analytics ────────────────────────────────────────────────────

def page_analytics(org_id: str, days: int = 30):
    end   = datetime.utcnow()
    start = end - timedelta(days=days)

    params = {
        "q":                         "organizationalEntity",
        "organizationalEntity":      f"urn:li:organization:{org_id}",
        "timeIntervals.timeRange.start": int(start.timestamp() * 1000),
        "timeIntervals.timeRange.end":   int(end.timestamp() * 1000),
        "timeIntervals.timeGranularityType": "DAY",
    }

    data = _get(f"{BASE}/organizationalEntityPageStatistics", params=params)
    elements = data.get("elements", [])

    if not elements:
        print(f"No page analytics found for organization {org_id}.")
        print("Make sure r_organization_social scope is granted and you are a page admin.")
        return

    total_views    = 0
    total_uniq     = 0
    total_clicks   = 0
    total_follows  = 0

    for el in elements:
        views  = el.get("totalPageStatistics", {}).get("views", {}).get("allPageViews", {}).get("pageViews", 0)
        uniq   = el.get("totalPageStatistics", {}).get("views", {}).get("allPageViews", {}).get("uniquePageViews", 0)
        clicks = el.get("totalPageStatistics", {}).get("clicks", {}).get("mobileCustomButtonClickCounts", [{}])
        total_views   += views
        total_uniq    += uniq

    print(f"\nPage Analytics — Last {days} days (org: {org_id})")
    print("-" * 50)
    print(f"  Total page views:   {total_views:>8,}")
    print(f"  Unique page views:  {total_uniq:>8,}")


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="LinkedIn Analytics")
    parser.add_argument("--accounts",  action="store_true",  help="List all ad accounts")
    parser.add_argument("--account",   type=str,             help="Ad account ID")
    parser.add_argument("--campaign",  type=str,             help="Single campaign ID")
    parser.add_argument("--start",     type=str,             help="Start date YYYY-MM-DD")
    parser.add_argument("--end",       type=str,             help="End date YYYY-MM-DD")
    parser.add_argument("--page",      type=str,             help="Organization ID for organic page analytics")
    args = parser.parse_args()

    # Defaults: last 30 days
    end_default   = datetime.utcnow().strftime("%Y-%m-%d")
    start_default = (datetime.utcnow() - timedelta(days=30)).strftime("%Y-%m-%d")

    if args.accounts:
        list_ad_accounts()

    elif args.page:
        page_analytics(args.page)

    elif args.account:
        start = args.start or start_default
        end   = args.end   or end_default

        print(f"\nFetching campaigns for account {args.account}...")
        campaign_ids = list_campaigns(args.account)

        if campaign_ids:
            campaign_analytics(
                account_id=args.account,
                start=start,
                end=end,
                campaign_id=args.campaign,
            )

    else:
        parser.print_help()
        print("\nQuick start:")
        print("  1. Authenticate:  python scripts/linkedin_auth.py")
        print("  2. List accounts: python scripts/linkedin_analytics.py --accounts")
        print("  3. Get analytics: python scripts/linkedin_analytics.py --account <id>")
