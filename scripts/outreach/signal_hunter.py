#!/usr/bin/env python3
"""
Signal Hunter — Job-posting intent signals mapped to outreach angles.

When a company posts for "Social Media Manager" → solving content manually.
When a company posts for "Executive Assistant" → admin is drowning the founder.
These are the highest-intent prospects: they are ALREADY searching for a solution.

Sources (no API key needed by default):
  remoteok    RemoteOK.com free JSON API
  adzuna      Adzuna job API (free — set ADZUNA_APP_ID + ADZUNA_APP_KEY in config)

With keys set:
  Apollo.io   enrichment for decision-maker email + LinkedIn (set APOLLO_API_KEY)
  Apify       LinkedIn job scraper — 100x volume (set APIFY_API_KEY)

Usage:
  python scripts/signal_hunter.py --scan                        # all roles, 20 prospects
  python scripts/signal_hunter.py --role social-media --limit 15
  python scripts/signal_hunter.py --scan --auto                 # create nodes + queue outreach
  python scripts/signal_hunter.py --list-roles                  # show tracked signals
  python scripts/signal_hunter.py --dry-run --role content      # preview only
"""

import sys
import re
import json
import time
import argparse
import urllib.parse
import urllib.request
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
import config

ROOT          = config.ROOT
BRAIN         = config.BRAIN
PROSPECTS_DIR = BRAIN / "outreach" / "prospects"
AI_KEY        = getattr(config, "ANTHROPIC_API_KEY", "")
HUNTER_KEY    = getattr(config, "HUNTER_API_KEY", "")
APOLLO_KEY    = getattr(config, "APOLLO_API_KEY", "")
ADZUNA_ID     = getattr(config, "ADZUNA_APP_ID", "")
ADZUNA_KEY    = getattr(config, "ADZUNA_APP_KEY", "")
APIFY_KEY     = getattr(config, "APIFY_API_KEY", "")


# ─── Signal Map ───────────────────────────────────────────────────────────────
# Each entry maps a hiring role to: what pain it signals, how to pitch it.

SIGNALS = {
    "social-media": {
        "tags":        ["social-media", "social-media-manager", "social+media"],
        "pain":        "content_automation",
        "label":       "Hiring: Social Media Manager",
        "angle":       "solving content at scale by hiring a person instead of building a system",
        "tools":       "n8n + Claude API",
        "outcome":     "automated content pipeline across platforms. One person runs 10x the output.",
        "intel_niche": "agency",
        "salary_min":  45000,
    },
    "executive-assistant": {
        "tags":        ["executive-assistant", "executive+assistant", "ea"],
        "pain":        "admin_automation",
        "label":       "Hiring: Executive Assistant",
        "angle":       "founder buried in admin — EA is the manual answer to a systems problem",
        "tools":       "n8n + Gmail API + Google Calendar",
        "outcome":     "inbox management, scheduling, CRM follow-up — automated.",
        "intel_niche": "startup",
        "salary_min":  40000,
    },
    "operations": {
        "tags":        ["operations", "ops", "operations-manager"],
        "pain":        "ops_scaling",
        "label":       "Hiring: Operations Manager",
        "angle":       "scaling faster than manual processes can handle",
        "tools":       "n8n + Airtable + Slack",
        "outcome":     "operations automation: Slack alerts, tool syncs, reporting without meetings.",
        "intel_niche": "startup",
        "salary_min":  60000,
    },
    "content": {
        "tags":        ["content", "content-creator", "content-manager", "content-marketing"],
        "pain":        "content_pipeline",
        "label":       "Hiring: Content Manager",
        "angle":       "publishing and repurposing are fully manual — a person is the pipeline",
        "tools":       "n8n + Claude API",
        "outcome":     "automated content pipeline. Record once, publish everywhere. AI repurposing.",
        "intel_niche": "agency",
        "salary_min":  45000,
    },
    "customer-success": {
        "tags":        ["customer-success", "csm", "customer-success-manager"],
        "pain":        "crm_automation",
        "label":       "Hiring: Customer Success Manager",
        "angle":       "customer comms are manual — onboarding, retention, expansion all require humans",
        "tools":       "n8n + HubSpot + Slack",
        "outcome":     "automated CSM flows. Onboarding sequences, health alerts, renewal triggers.",
        "intel_niche": "saas",
        "salary_min":  55000,
    },
    "email-marketing": {
        "tags":        ["email-marketing", "lifecycle-marketing", "email+marketing"],
        "pain":        "email_automation",
        "label":       "Hiring: Email Marketing",
        "angle":       "sequences are basic and don't adapt to user behavior — revenue left on the table",
        "tools":       "n8n + Klaviyo",
        "outcome":     "behavioral email automation. Sequences that adapt. 2-3x email revenue.",
        "intel_niche": "ecommerce",
        "salary_min":  50000,
    },
    "data-analyst": {
        "tags":        ["data-analyst", "analytics", "data-analyst-remote"],
        "pain":        "reporting_automation",
        "label":       "Hiring: Data Analyst",
        "angle":       "someone's entire job is pulling and formatting reports — that's an automation problem",
        "tools":       "n8n + Google Sheets + Looker Studio",
        "outcome":     "automated reporting pipeline. Data pulled, formatted, delivered on schedule.",
        "intel_niche": "saas",
        "salary_min":  60000,
    },
    "video-editor": {
        "tags":        ["video-editor", "video-production", "video+editor"],
        "pain":        "video_automation",
        "label":       "Hiring: Video Editor",
        "angle":       "video pipeline is slow and manual — raw footage to published content takes too long",
        "tools":       "n8n + Claude API",
        "outcome":     "automated video pipeline. Captions, multi-format export, scheduled publishing.",
        "intel_niche": "agency",
        "salary_min":  45000,
    },
}


# ─── RemoteOK source ─────────────────────────────────────────────────────────

def fetch_remoteok(tag: str, limit: int = 20) -> list:
    """RemoteOK free JSON API. No key needed. US-remote companies."""
    url = f"https://remoteok.com/api?tag={urllib.parse.quote(tag)}&limit={limit + 5}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        # First element is legal notice, skip it
        jobs = [j for j in data if isinstance(j, dict) and j.get("company")]
        return jobs[:limit]
    except Exception as e:
        print(f"  [remoteok] Error for tag '{tag}': {e}", file=sys.stderr)
        return []


# ─── Adzuna source ────────────────────────────────────────────────────────────

def fetch_adzuna(role: str, limit: int = 10, country: str = "us") -> list:
    """Adzuna job API. Free tier. Requires ADZUNA_APP_ID + ADZUNA_APP_KEY in config."""
    if not ADZUNA_ID or not ADZUNA_KEY:
        return []
    url = (
        f"https://api.adzuna.com/v1/api/jobs/{country}/search/1"
        f"?app_id={ADZUNA_ID}&app_key={ADZUNA_KEY}"
        f"&results_per_page={limit}"
        f"&what={urllib.parse.quote(role)}"
        f"&max_days_old=7"
    )
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            data = json.loads(r.read())
        return data.get("results", [])
    except Exception as e:
        print(f"  [adzuna] Error: {e}", file=sys.stderr)
        return []


def _adzuna_to_standard(job: dict) -> dict:
    """Normalize Adzuna result to standard prospect dict."""
    company = job.get("company", {}).get("display_name", "")
    salary_min = job.get("salary_min", 0) or 0
    return {
        "company":       company,
        "role_posted":   job.get("title", ""),
        "location":      job.get("location", {}).get("display_name", "Remote"),
        "salary_min":    salary_min,
        "description":   job.get("description", "")[:300],
        "source_url":    job.get("redirect_url", ""),
        "source":        "adzuna",
    }


def _remoteok_to_standard(job: dict) -> dict:
    """Normalize RemoteOK result to standard prospect dict."""
    return {
        "company":       job.get("company", ""),
        "role_posted":   job.get("position", ""),
        "location":      "Remote",
        "salary_min":    job.get("salary_min", 0) or 0,
        "description":   re.sub(r'<[^>]+>', '', job.get("description", ""))[:300],
        "source_url":    job.get("url", ""),
        "logo":          job.get("company_logo", ""),
        "tags":          job.get("tags", []),
        "source":        "remoteok",
    }


# ─── Apify LinkedIn job scraper ──────────────────────────────────────────────

def fetch_apify_linkedin(keywords: list, limit: int = 20) -> list:
    """
    Apify LinkedIn Job Scraper actor.
    Finds US job posts on LinkedIn by keyword. Returns standard prospect dicts.
    Cost: pay-per-result (very cheap). Unlocks 100x more volume than RemoteOK.
    Actor: https://apify.com/curious_coder/linkedin-jobs-scraper
    """
    if not APIFY_KEY:
        return []

    keyword_str = " OR ".join(keywords[:3])
    payload = json.dumps({
        "searchUrls": [],
        "keywords": keyword_str,
        "location": "United States",
        "datePosted": "past-week",
        "limit": limit,
    }).encode("utf-8")

    actor_id = "curious_coder~linkedin-jobs-scraper"
    run_url = f"https://api.apify.com/v2/acts/{actor_id}/run-sync-get-dataset-items"
    try:
        req = urllib.request.Request(
            f"{run_url}?token={APIFY_KEY}&timeout=60&maxItems={limit}",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read())
        jobs = data if isinstance(data, list) else data.get("items", [])
        result = []
        for job in jobs:
            company = (job.get("company") or job.get("companyName") or "").strip()
            if not company:
                continue
            result.append({
                "company":     company,
                "role_posted": job.get("title") or job.get("jobTitle") or "",
                "location":    job.get("location") or "US",
                "salary_min":  0,
                "description": (job.get("description") or "")[:300],
                "source_url":  job.get("jobUrl") or job.get("url") or "",
                "source":      "apify-linkedin",
            })
        print(f"  [apify] {len(result)} LinkedIn jobs returned")
        return result
    except Exception as e:
        print(f"  [apify] Error: {e}", file=sys.stderr)
        return []


# ─── Apollo.io enrichment ─────────────────────────────────────────────────────

def apollo_enrich(domain: str) -> dict:
    """
    Apollo.io People Search API.
    Finds CEO/Founder email + LinkedIn for a given domain.
    Free tier: 50 credits/month.
    """
    if not APOLLO_KEY or not domain:
        return {}

    domain = re.sub(r'^https?://', '', domain).split('/')[0].strip()
    if not domain:
        return {}

    payload = json.dumps({
        "api_key":                    APOLLO_KEY,
        "q_organization_domains_list": [domain],
        "person_titles":              ["CEO", "Founder", "Co-Founder", "Owner",
                                       "Managing Director", "President", "Founder & CEO"],
        "page":                       1,
        "per_page":                   5,
    }).encode("utf-8")

    try:
        req = urllib.request.Request(
            "https://api.apollo.io/v1/people/search",
            data=payload,
            headers={
                "Content-Type":  "application/json",
                "Cache-Control": "no-cache",
                "x-api-key":     APOLLO_KEY,
            },
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
        people = data.get("people", [])
        if not people:
            return {}
        # Prefer someone with a real email
        for p in people:
            if p.get("email"):
                return {
                    "name":     f"{p.get('first_name','')} {p.get('last_name','')}".strip(),
                    "email":    p["email"],
                    "linkedin": p.get("linkedin_url", ""),
                    "title":    p.get("title", ""),
                }
        best = people[0]
        return {
            "name":     f"{best.get('first_name','')} {best.get('last_name','')}".strip(),
            "email":    best.get("email", ""),
            "linkedin": best.get("linkedin_url", ""),
            "title":    best.get("title", ""),
        }
    except Exception as e:
        print(f"  [apollo] Error: {e}", file=sys.stderr)
        return {}


# ─── Website email scraper ───────────────────────────────────────────────────

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}')
EMAIL_NOISE = {
    "sentry.io", "example.com", "wixpress.com", "googleapis.com",
    "w3.org", "schema.org", "yourcompany.com", "domain.com",
}

def scrape_website_email(url: str) -> str:
    """
    Scrape a company website for any real contact email.
    Tries /contact and /about pages too.
    Free — no API key. Fastest email path for small companies.
    """
    if not url:
        return ""
    base = url.rstrip("/")
    for page in [base, base + "/contact", base + "/contact-us", base + "/about"]:
        try:
            req = urllib.request.Request(page, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                html = r.read().decode("utf-8", errors="ignore")
            for email in EMAIL_RE.findall(html):
                dom = email.split("@")[1].lower()
                if dom in EMAIL_NOISE:
                    continue
                if any(x in email.lower() for x in
                       ("noreply", "no-reply", "privacy", "legal", "@g.", "sentry", "test@", "example")):
                    continue
                if email.lower().endswith((".png", ".jpg", ".gif", ".svg")):
                    continue
                return email.lower()
        except Exception:
            pass
    return ""


# ─── Website + email finding ─────────────────────────────────────────────────

def find_company_website(company: str, description: str = "") -> str:
    """Find company website using DuckDuckGo instant-answer + domain guessing."""
    query = f"{company} company official website"
    url   = (f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}"
             f"&format=json&no_redirect=1&no_html=1&skip_disambig=1")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())
        abstract_url = data.get("AbstractURL", "")
        if abstract_url and not any(s in abstract_url for s in
                                    ("linkedin", "twitter", "facebook", "wikipedia",
                                     "glassdoor", "indeed", "remoteok", "adzuna")):
            return abstract_url.split("?")[0].rstrip("/")
        official = data.get("OfficialWebsite", "")
        if official:
            return official.rstrip("/")
    except Exception:
        pass

    # Domain guessing
    slug = re.sub(r'[^a-zA-Z0-9]', '', company).lower()
    if len(slug) < 3:
        return ""
    for candidate in [f"https://{slug}.com", f"https://{slug}.io", f"https://{slug}.co"]:
        try:
            req = urllib.request.Request(candidate, method="HEAD",
                                          headers={"User-Agent": "Mozilla/5.0"})
            resp = urllib.request.urlopen(req, timeout=3)
            if resp.status < 400:
                return candidate.rstrip("/")
        except Exception:
            pass
    return ""


def find_email_hunter(domain: str) -> dict:
    """Hunter.io domain search fallback."""
    if not HUNTER_KEY or not domain:
        return {}
    domain = re.sub(r'^https?://', '', domain).split('/')[0]
    url = (f"https://api.hunter.io/v2/domain-search"
           f"?domain={urllib.parse.quote(domain)}&limit=5&api_key={HUNTER_KEY}")
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            data = json.loads(r.read())
        emails = data.get("data", {}).get("emails", [])
        if not emails:
            return {}
        decision_roles = {"ceo", "founder", "co-founder", "owner", "president", "coo", "head", "director"}
        best = None
        for e in emails:
            role = (e.get("position") or "").lower()
            conf = e.get("confidence") or 0
            if any(r in role for r in decision_roles) and conf >= 50:
                if not best or conf > best.get("confidence", 0):
                    best = {"email": e.get("value",""), "name": f"{e.get('first_name','')} {e.get('last_name','')}".strip(), "confidence": conf}
        if not best and emails:
            e = max(emails, key=lambda x: x.get("confidence", 0))
            best = {"email": e.get("value",""), "name": f"{e.get('first_name','')} {e.get('last_name','')}".strip(), "confidence": e.get("confidence", 0)}
        return best or {}
    except Exception:
        return {}


# ─── Email generation ─────────────────────────────────────────────────────────

def generate_email(company: str, role: str, signal: dict,
                   contact_name: str, intel_hook: str = "") -> tuple[str, str]:
    """
    Generate cold email + subject line for a job-signal prospect.
    Returns (subject, body).
    Uses Claude Haiku if API key set, otherwise uses template.
    """
    pain   = signal["pain"]
    angle  = signal["angle"]
    tools  = signal["tools"]
    outcome = signal["outcome"]
    salary = signal.get("salary_min", 50000) or 50000
    annual = f"${salary // 1000}k/year" if salary >= 1000 else "$50k/year"

    greeting = f"Hey {contact_name}," if contact_name else "Hey,"

    if intel_hook:
        subject = f"{company}: {role.replace('-', ' ')} automation"
        body = (
            f"{greeting}\n\n"
            f"{intel_hook}\n\n"
            f"I build {outcome.split('.')[0].lower()} for companies in your position — "
            f"using {tools}. Usually a 2-3 week build, costs less than 3 months of that hire's salary.\n\n"
            f"Worth 15 minutes?\n\nEmmanuel"
        )
        return subject, body

    if AI_KEY:
        prompt = f"""You write cold outreach emails for Emmanuel Adekoya, an automation engineer.

Company: {company}
Role they just posted: {role}
Pain signal: {angle}
Emmanuel's pitch: {outcome} Built with {tools}.
Salary the hire would cost: {annual}/year
Contact name: {contact_name or "unknown (use 'Hey,')"}

Write a cold email. Rules:
- Under 80 words (body only, not subject)
- Open with the job posting as the proof they have a pain — not "I" not "Hi I noticed"
- Name one specific thing the automation would do (not general "automation")
- Give a rough cost comparison vs the hire salary (automation costs less than 3 months of that salary)
- End with binary CTA: "Worth 15 minutes?" or "Worth a quick call?"
- Sign: Emmanuel
- No em dashes. No "streamline". No "leverage". No "passionate about".

Also write a 4-6 word subject line. Signal-specific, not generic.

Output:
SUBJECT: [subject]
BODY:
[body]"""

        try:
            payload = json.dumps({
                "model": "claude-haiku-4-5-20251001",
                "max_tokens": 300,
                "messages": [{"role": "user", "content": prompt}],
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=payload,
                headers={"x-api-key": AI_KEY, "anthropic-version": "2023-06-01",
                         "content-type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                text = json.loads(r.read())["content"][0]["text"].strip()
            subject_m = re.search(r'SUBJECT:\s*(.+)', text)
            body_m    = re.search(r'BODY:\s*\n([\s\S]+)', text)
            if subject_m and body_m:
                return subject_m.group(1).strip(), body_m.group(1).strip()
        except Exception as e:
            print(f"  [claude] Error: {e}", file=sys.stderr)

    # Template fallback
    subject = f"Saw {company}'s {role.replace('-', ' ')} posting"
    body = (
        f"{greeting}\n\n"
        f"Saw {company} is hiring a {role.replace('-', ' ')}. "
        f"That role usually costs {annual}. "
        f"The system that handles 80% of what they'd do costs 3 months of that salary to build.\n\n"
        f"I build {outcome.split('.')[0].lower()} — {tools}. "
        f"Usually 2-3 weeks.\n\n"
        f"Worth 15 minutes?\n\nEmmanuel"
    )
    return subject, body


# ─── Prospect node creation ───────────────────────────────────────────────────

def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().strip())[:40].strip("-")


def create_node(company: str, role: str, signal: dict, email: str,
                contact_name: str, website: str, subject: str, body: str,
                source: str, source_url: str, intel_hook: str = "") -> Path:
    PROSPECTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = _slugify(f"{company}-{signal['pain']}")
    path = PROSPECTS_DIR / f"{slug}.md"
    if path.exists():
        for i in range(2, 20):
            p = PROSPECTS_DIR / f"{slug}-{i}.md"
            if not p.exists():
                path = p
                break

    content = f"""---
name: {contact_name or company}
company: {company}
role: Founder / Owner
email: {email}
website: {website}
instagram:
linkedin:
status: prospect
outreach_sent_on:
referred_by: cold
platform: cold
signal: {signal['pain']}
signal_label: {signal['label']}
sensitivity: private
---

## Context

{company} posted a job for {role.replace('-', ' ')}. Signal: {signal['angle']}.

Pain: {signal['pain']}
Source: {source} | {source_url}
Website: {website}

## Outreach Angle

{signal['angle'].capitalize()}. Emmanuel builds {signal['outcome'].lower()}
Tools: {signal['tools']}.

{('## Competitive Intelligence\\n\\n' + intel_hook) if intel_hook else ''}

## Outreach Draft

Subject: {subject}

{body}

## Conversation Log

{datetime.now().strftime("%Y-%m-%d")} — Prospect created via signal_hunter ({signal['label']}).
"""
    path.write_text(content, encoding="utf-8")
    return path


# ─── Main scan pipeline ───────────────────────────────────────────────────────

def scan_role(role_key: str, limit: int = 10,
              auto: bool = False, dry_run: bool = False) -> list:
    """Scan one role signal. Returns list of prospect dicts created."""

    signal = SIGNALS.get(role_key)
    if not signal:
        print(f"[signal_hunter] Unknown role: {role_key}")
        return []

    print(f"\n[signal_hunter] Role: {signal['label']} | Limit: {limit}")

    # Collect raw jobs from all available sources
    # RemoteOK: fetch extra to account for non-US filtering
    raw_jobs = []
    for tag in signal["tags"]:
        jobs = fetch_remoteok(tag, limit=limit * 3)
        raw_jobs.extend(jobs)
        time.sleep(0.5)

    # Always run Adzuna (US-specific) regardless of RemoteOK count
    if ADZUNA_ID and ADZUNA_KEY:
        adzuna_jobs = fetch_adzuna(role_key.replace("-", " "), limit=limit - len(raw_jobs))
        raw_jobs.extend([_adzuna_to_standard(j) for j in adzuna_jobs])

    if APIFY_KEY:
        apify_jobs = fetch_apify_linkedin(signal["tags"], limit=limit - len(raw_jobs))
        raw_jobs.extend(apify_jobs)

    # Normalize + deduplicate by company name
    seen_companies = set()
    prospects = []
    for job in raw_jobs:
        if isinstance(job, dict) and not job.get("company"):
            continue
        if isinstance(job, dict) and "position" in job:
            job = _remoteok_to_standard(job)
        company = (job.get("company") or "").strip()
        if not company or company.lower() in seen_companies:
            continue
        # Skip mega-companies (they have dedicated ops teams)
        if any(corp in company.lower() for corp in
               ("google", "amazon", "microsoft", "apple", "meta", "netflix",
                "uber", "airbnb", "spotify", "shopify", "stripe", "salesforce",
                "capgemini", "accenture", "cognizant", "infosys", "wipro", "tcs",
                "deloitte", "kpmg", "pwc", "ernst")):
            continue
        # US-only rule: skip jobs with non-US location signals
        loc = (job.get("location") or "").lower()
        if loc and not any(s in loc for s in
                           ("remote", "united states", "usa", "us", "new york", "california",
                            "texas", "florida", "illinois", "georgia", "washington")):
            if any(s in loc for s in
                   ("india", "uk", "canada", "australia", "europe", "singapore",
                    "philippines", "nigeria", "kenya", "south africa", "uae")):
                continue
            continue
        seen_companies.add(company.lower())
        prospects.append({**job, "company": company})

    prospects = prospects[:limit]
    print(f"[signal_hunter] {len(prospects)} companies found. Enriching...")

    created = []

    for i, job in enumerate(prospects, 1):
        company  = job["company"]
        role_str = job.get("role_posted", role_key)
        print(f"  [{i}/{len(prospects)}] {company}")

        # Find website
        website = find_company_website(company, job.get("description", ""))
        print(f"     Website: {website or 'not found'}")

        # Enrich: scrape website first (free), then Apollo, then Hunter
        email        = ""
        contact_name = ""

        if website:
            scraped = scrape_website_email(website)
            if scraped:
                email = scraped
                print(f"     Email (scraped): {email}")

        if not email and APOLLO_KEY and website:
            domain = re.sub(r'^https?://', '', website).split('/')[0]
            apollo = apollo_enrich(domain)
            if apollo:
                email        = apollo.get("email", "")
                contact_name = apollo.get("name", "")
                if email:
                    print(f"     Apollo: {email} ({apollo.get('title', '')})")

        if not email and HUNTER_KEY and website:
            domain = re.sub(r'^https?://', '', website).split('/')[0]
            hunter = find_email_hunter(domain)
            if hunter:
                email        = hunter.get("email", "")
                contact_name = hunter.get("name", "")
                if email:
                    print(f"     Hunter: {email}")

        if not email:
            print(f"     No email found — skipping")
            continue

        # Load competitive intel hook for this niche
        from scripts.competitive_intel import get_hook
        intel_niche = signal.get("intel_niche", "agency")
        intel_hook  = get_hook(intel_niche, company)

        # Generate email
        subject, body = generate_email(company, role_key, signal,
                                        contact_name, intel_hook)

        if dry_run:
            print(f"     [DRY RUN] Subject: {subject}")
            print(f"     Body: {body[:100]}...")
            created.append(company)
            continue

        # Create prospect node
        node = create_node(
            company=company, role=role_key, signal=signal,
            email=email, contact_name=contact_name, website=website,
            subject=subject, body=body,
            source=job.get("source", "remoteok"),
            source_url=job.get("source_url", ""),
            intel_hook=intel_hook,
        )
        print(f"     Node: {node.name}")
        created.append(company)

        # Auto-queue
        if auto:
            try:
                import scripts.outreach as out
                text         = node.read_text(encoding="utf-8")
                meta         = out._parse_frontmatter(text)
                prospect_obj = {
                    "path": str(node), "slug": node.stem, "meta": meta,
                    "context": out._read_section(text, "Context"),
                    "notes":   out._read_section(text, "Outreach Draft"),
                }
                out.auto_send(prospect_obj, dry_run=False)
            except Exception as e:
                print(f"     [auto-send] Error: {e}", file=sys.stderr)

        time.sleep(0.3)

    return created


def scan_all(limit_per_role: int = 5, auto: bool = False, dry_run: bool = False) -> None:
    """Scan all signal roles. Default: 5 prospects per role = up to 40 total."""
    total = []
    for role_key in SIGNALS:
        created = scan_role(role_key, limit=limit_per_role, auto=auto, dry_run=dry_run)
        total.extend(created)
        time.sleep(1)

    print(f"\n[signal_hunter] Total: {len(total)} prospects created across {len(SIGNALS)} signals")

    try:
        from scripts.notify import send as tg_send
        tg_send(
            f"Signal Hunter complete.\n"
            f"{len(total)} prospects created across {len(SIGNALS)} roles.\n"
            f"{'Auto-queued for outreach.' if auto else 'Run outreach.py --all to send.'}"
        )
    except Exception:
        pass


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Upwork OS — Signal Hunter")
    parser.add_argument("--scan",       action="store_true", help="Scan all signal roles")
    parser.add_argument("--role",       default="",          help=f"Single role to scan: {', '.join(SIGNALS)}")
    parser.add_argument("--limit",      type=int, default=10, help="Prospects per role (default: 10)")
    parser.add_argument("--auto",       action="store_true", help="Auto-send emails immediately")
    parser.add_argument("--dry-run",    action="store_true", help="Preview only — nothing sent or saved")
    parser.add_argument("--list-roles", action="store_true", help="Show all tracked signals and exit")
    args = parser.parse_args()

    if args.list_roles:
        print("\nTracked hiring signals:\n")
        for key, sig in SIGNALS.items():
            print(f"  --role {key:<22} {sig['label']}")
            print(f"           Pain: {sig['pain']} | Niche: {sig['intel_niche']}")
        print()
        return

    if args.scan:
        scan_all(limit_per_role=args.limit, auto=args.auto, dry_run=args.dry_run)
    elif args.role:
        if args.role not in SIGNALS:
            print(f"Unknown role: {args.role}. Use --list-roles to see options.")
            sys.exit(1)
        scan_role(args.role, limit=args.limit, auto=args.auto, dry_run=args.dry_run)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
