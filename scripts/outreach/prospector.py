#!/usr/bin/env python3
"""
Upwork OS — Multi-Source Prospector (Playwright)

Sources:
  --source maps   Google Maps local businesses (quick wins, email extraction)
  --source dr     DesignRush agency directory (verified US agencies, high-budget)
  --source yc     Y Combinator company directory (funded US startups) [disabled]
  --source ph     ProductHunt recent launches (signal: just launched, no ops systems yet)
  --source tc     TechCrunch funding news (signal: just raised, scaling pain coming)

Signal-based outreach: each source carries a trigger event that drives the email angle.
Hunter.io integration (set HUNTER_API_KEY in config) upgrades email finding to
decision-maker level (CEO/founder/COO) instead of generic contact page scraping.

No API keys needed for scraping. Hunter.io key is optional but improves email quality.

Usage:
    python scripts/prospector.py --source dr --category social-media --limit 15 --auto
    python scripts/prospector.py --source dr --category email --limit 15 --pages 3 --auto
    python scripts/prospector.py --source ph --limit 10 --dry-run
    python scripts/prospector.py --source tc --limit 10 --auto
    python scripts/prospector.py --source maps --query "video production agency Chicago" --limit 10 --auto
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


# ─── Shared Playwright helpers ────────────────────────────────────────────────

def _new_browser(pw, headless: bool = True):
    return pw.chromium.launch(
        headless=headless,
        args=["--no-sandbox", "--disable-dev-shm-usage",
              "--disable-blink-features=AutomationControlled"],
    )

def _new_context(browser):
    return browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        viewport={"width": 1280, "height": 900},
        locale="en-US",
    )

def _dismiss_overlays(page) -> None:
    for selector in [
        'button[aria-label*="Accept all"]',
        'button[aria-label*="Accept"]',
        'button[jsname="b3VHJd"]',
        'form[action*="consent"] button',
        'button:has-text("Accept")',
        'button:has-text("I agree")',
        '[id*="cookie"] button',
    ]:
        try:
            if page.locator(selector).count() > 0:
                page.locator(selector).first.click(timeout=2000)
                page.wait_for_timeout(600)
                break
        except Exception:
            pass

def _extract_text(page, selectors: list) -> str:
    for sel in selectors:
        try:
            el = page.locator(sel).first
            if el.count() > 0:
                text = el.text_content(timeout=2000)
                if text and text.strip():
                    return text.strip()
        except Exception:
            pass
    return ""

def _extract_attr(page, selectors: list, attr: str) -> str:
    for sel in selectors:
        try:
            el = page.locator(sel).first
            if el.count() > 0:
                val = el.get_attribute(attr, timeout=2000)
                if val and val.strip():
                    return val.strip()
        except Exception:
            pass
    return ""


# ─── Source 1: Google Maps ────────────────────────────────────────────────────

def _scrape_maps_detail(page, url: str) -> dict | None:
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        page.wait_for_timeout(2000)
        _dismiss_overlays(page)
    except Exception as e:
        print(f"     [maps] Load error: {e}", file=sys.stderr)
        return None

    name = _extract_text(page, ["h1.DUwDvf", "h1[class*='fontDisplayLarge']", "h1"])
    if not name:
        return None

    website = _extract_attr(page, [
        'a[data-item-id="authority"]',
        'a[aria-label*="website" i]',
    ], "href")

    phone = _extract_text(page, [
        'button[data-item-id*="phone"] div.rogA2c',
        '[data-tooltip="Copy phone number"]',
    ])
    phone = re.sub(r"[^\d\s\-\+\(\)]", "", phone).strip()

    address = _extract_text(page, [
        'button[data-item-id="address"] div.rogA2c',
        '[data-tooltip="Copy address"]',
    ])

    category = _extract_text(page, ['button[jsaction*="category"]', 'span.DkEaL'])
    rating   = _extract_text(page, ['div.F7nice span[aria-hidden="true"]'])

    return {
        "name": name,
        "website": website,
        "formatted_phone_number": phone,
        "formatted_address": address,
        "category": category,
        "rating": rating,
        "source": "maps",
    }


def scrape_google_maps(query: str, limit: int = 10) -> list:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[prospector] Playwright not installed. Run: pip install playwright && playwright install chromium")
        sys.exit(1)

    results    = []
    place_urls = []
    search_url = "https://www.google.com/maps/search/" + urllib.parse.quote_plus(query)

    with sync_playwright() as pw:
        browser = _new_browser(pw)
        page    = _new_context(browser).new_page()
        page.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})

        print(f"[maps] {search_url}")
        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            _dismiss_overlays(page)
        except Exception as e:
            print(f"[maps] Load error: {e}", file=sys.stderr)
            browser.close()
            return []

        try:
            page.wait_for_selector('[role="feed"]', timeout=15000)
        except Exception:
            print("[maps] Results feed not found", file=sys.stderr)
            browser.close()
            return []

        seen = set()
        for _ in range(20):
            for link in page.locator('a[href*="/maps/place/"]').all():
                try:
                    href = link.get_attribute("href")
                    if href and "/maps/place/" in href:
                        clean = re.split(r'\?', href)[0]
                        if clean not in seen:
                            seen.add(clean)
                            place_urls.append(clean)
                except Exception:
                    pass
            if len(place_urls) >= limit:
                break
            try:
                page.locator('[role="feed"]').first.evaluate("el => el.scrollBy(0, 600)")
            except Exception:
                page.evaluate("window.scrollBy(0, 600)")
            page.wait_for_timeout(1500)

        place_urls = place_urls[:limit]
        print(f"[maps] {len(place_urls)} places collected. Fetching details...")

        for i, url in enumerate(place_urls, 1):
            label = url.split('/place/')[-1][:35]
            print(f"  [{i}/{len(place_urls)}] {label}...")
            detail = _scrape_maps_detail(page, url)
            if detail:
                results.append(detail)
            time.sleep(0.8)

        browser.close()

    return results


# ─── Source 2: DesignRush agency directory ────────────────────────────────────
# Replaces Clutch.co (blocked by Cloudflare). DesignRush listing pages include
# external agency website links directly — no profile page visits needed.

DESIGNRUSH_CATEGORIES = {
    "social-media":   "social-media-marketing",
    "content":        "content-marketing",
    "video":          "video-production",
    "digital":        "digital-marketing",
    "email":          "email-marketing",
    "ecommerce":      "ecommerce-development",
    "seo":            "search-engine-optimization",
    "branding":       "branding-agencies",
    "automation":     "it-services",          # closest to automation/ops on DesignRush
    "app-dev":        "mobile-app-development",
    "web-dev":        "web-development",
    "pr":             "public-relations-firms",
    "ppc":            "ppc-advertising",
    "saas":           "saas-companies",
}


def scrape_designrush(category: str, limit: int = 10, page: int = 1) -> list:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[prospector] Playwright not installed.")
        sys.exit(1)

    cat_slug = DESIGNRUSH_CATEGORIES.get(category, category)
    url      = f"https://www.designrush.com/agency/{cat_slug}"
    if page > 1:
        url += f"?page={page}"
    print(f"[dr] {url}")

    results = []

    with sync_playwright() as pw:
        browser = _new_browser(pw)
        context = _new_context(browser)
        page    = context.new_page()

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)
            _dismiss_overlays(page)
        except Exception as e:
            print(f"[dr] Load error: {e}", file=sys.stderr)
            browser.close()
            return []

        # Scroll to load more agency cards
        for _ in range(4):
            page.evaluate("window.scrollBy(0, 2000)")
            page.wait_for_timeout(900)

        # Extract slug → website pairs directly from the listing page.
        # DesignRush cards include both the profile link (/agency/profile/slug)
        # and the agency's external website link — no profile visit needed.
        agencies = page.evaluate("""() => {
            const result = [];
            const seenSlugs = new Set();
            const profileLinks = Array.from(
                document.querySelectorAll('a[href*="/agency/profile/"]')
            );

            for (const profileLink of profileLinks) {
                const href = profileLink.href;
                const slug = href
                    .split('/agency/profile/')[1]
                    ?.split('#')[0]
                    ?.split('?')[0];
                if (!slug || seenSlugs.has(slug)) continue;
                seenSlugs.add(slug);

                // Walk up DOM to find the card that contains external links
                let card = profileLink.parentElement;
                let extUrl = '';
                for (let i = 0; i < 10; i++) {
                    if (!card) break;
                    const extLinks = Array.from(card.querySelectorAll('a[href^="http"]'))
                        .map(a => a.href)
                        .filter(h =>
                            !h.includes('designrush.com') &&
                            !h.includes('news.designrush')
                        );
                    if (extLinks.length > 0) {
                        extUrl = extLinks[0];
                        break;
                    }
                    card = card.parentElement;
                }
                result.push({slug, website: extUrl});
            }
            return result;
        }""")

        browser.close()

    # Remove sponsored-slot leaks: a URL shared by 2+ different agencies = injected ad link
    from collections import Counter
    _url_counts = Counter(ag["website"] for ag in agencies if ag.get("website"))
    agencies = [ag for ag in agencies if _url_counts.get(ag.get("website", ""), 0) < 2]

    # Build result list — strip UTM params from website URLs
    for ag in agencies[:limit]:
        slug    = ag["slug"]
        website = ag["website"]
        if not website:
            continue
        # Strip UTM params / referral junk
        website = website.split("?")[0].rstrip("/")
        name    = " ".join(w.capitalize() for w in slug.replace("-", " ").split())
        print(f"  {name} -> {website}")
        results.append({
            "name":                   name,
            "website":                website,
            "formatted_phone_number": "",
            "formatted_address":      "United States",
            "category":               category,
            "source":                 "dr",
        })

    print(f"[dr] {len(results)} agencies found")
    return results


# ─── Source 3a: Reddit pain-signal prospecting ───────────────────────────────
# Signal: someone publicly posted about a manual ops problem on Reddit.
# Lead quality is higher than demographic scraping — they self-identified their pain.

REDDIT_PAIN_QUERIES = [
    "manually sending reports to clients",
    "spend hours on client reports",
    "our reporting is still manual",
    "we do this all manually",
    "anyone automate their agency",
    "still using spreadsheets for clients",
    "agency reporting takes forever",
    "how do you handle client reporting",
    "no crm just email threads",
    "manually posting to every platform",
    "content scheduling nightmare",
    "lead follow up all manual",
    "ops is a mess",
]

REDDIT_SUBREDDITS = [
    "entrepreneur", "smallbusiness", "agencies",
    "digital_marketing", "marketing", "startups",
    "socialmedia", "Emailmarketing",
]

REDDIT_HEADERS = {
    "User-Agent": "UpworkOS/1.0 (research bot; contact: adekoyaemmanuel15@gmail.com)",
    "Accept": "application/json",
}


def _google_search_pain(page, site_query: str, limit: int = 20) -> list:
    """
    Use Google search to find pain-signal posts on Reddit/HN/IndieHackers.
    Returns list of {title, url, source_site, snippet} dicts.
    Google works reliably in Playwright and sidesteps platform bot-detection.
    """
    encoded = urllib.parse.quote(site_query)
    search_url = f"https://www.google.com/search?q={encoded}&num=20&hl=en&tbs=qdr:y"
    results = []
    try:
        page.goto(search_url, wait_until="domcontentloaded", timeout=20000)
        _dismiss_overlays(page)
        page.wait_for_timeout(1500)

        items = page.evaluate("""() => {
            const hits = [];
            // Google search result containers — .g is the standard selector
            const cards = document.querySelectorAll('div.g, div[data-sokoban-container]');
            for (const card of Array.from(cards).slice(0, 25)) {
                const a = card.querySelector('a[href^="http"]');
                if (!a) continue;
                const href = a.href || '';
                const titleEl = card.querySelector('h3');
                const title = titleEl ? titleEl.textContent.trim() : '';
                const snippetEl = card.querySelector('[data-sncf], .VwiC3b, .yXK7lf, span:not(h3)');
                const snippet = snippetEl ? snippetEl.textContent.trim().slice(0, 200) : '';
                if (href && title) {
                    hits.push({ href, title, snippet });
                }
            }
            return hits;
        }""")

        for item in items:
            if len(results) >= limit:
                break
            href    = item.get("href", "")
            title   = item.get("title", "")
            snippet = item.get("snippet", "")
            if not href or not title:
                continue
            results.append({"title": title, "url": href, "snippet": snippet})

    except Exception as e:
        print(f"  [google] search error: {e}")

    return results


REDDIT_SUBREDDITS = [
    "agency",
    "smallbusiness",
    "digital_marketing",
    "marketing",
    "socialmedia",
    "Emailmarketing",
    "entrepreneur",
    "startups",
]

REDDIT_PAIN_KW = (
    "clients", "agency", "business", "team", "employees",
    "customers", "revenue", "monthly", "manually", "hours",
    "automate", "spreadsheet", "crm", "reporting", "workflow",
    "ops", "process", "follow up", "followup", "lead",
)


def _reddit_rss(subreddit: str = "", search_query: str = "", limit: int = 25) -> str:
    """Fetch a Reddit RSS feed. Returns raw XML string."""
    if search_query:
        q = urllib.parse.quote(search_query)
        url = f"https://www.reddit.com/search.rss?q={q}&sort=new&t=year&limit={limit}"
    else:
        url = f"https://www.reddit.com/r/{subreddit}/new/.rss?limit={limit}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (RSS Reader; educational)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception as e:
        if "429" in str(e):
            print(f"  [reddit] rate-limited — waiting 10s...")
            time.sleep(10)
        else:
            print(f"  [reddit] RSS error: {e}")
        return ""


def _parse_reddit_rss(xml: str) -> list:
    """Parse Reddit Atom RSS feed — returns list of {title, author, url, subreddit}."""
    entries = re.findall(r'<entry>(.*?)</entry>', xml, re.DOTALL)
    posts   = []
    for entry in entries:
        title_m  = re.search(r'<title[^>]*>(.*?)</title>', entry, re.DOTALL)
        author_m = re.search(r'<name>(.*?)</name>', entry)
        link_m   = re.search(r'<link[^>]+href="([^"]+)"', entry)
        sub_m    = re.search(r'<category[^>]+label="([^"]+)"', entry)

        title    = (title_m.group(1).strip() if title_m else "").strip()
        author   = (author_m.group(1).strip() if author_m else "").strip()
        url      = (link_m.group(1).strip() if link_m else "")
        subreddit = (sub_m.group(1).strip() if sub_m else "")

        # Unescape HTML entities
        for old, new in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&#39;", "'"), ("&quot;", '"')]:
            title  = title.replace(old, new)
            author = author.replace(old, new)

        # Author format in RSS is often "/u/username"
        author = author.lstrip("/u").lstrip("/").strip()

        if title and author:
            posts.append({"title": title, "author": author, "url": url, "subreddit": subreddit})
    return posts


def scrape_reddit_pain(query: str = "", limit: int = 15) -> list:
    """
    Find Reddit posts describing manual ops pain via subreddit RSS feeds.
    RSS feeds use plain HTTP — no JavaScript, no bot detection.
    Returns prospect-shaped dicts with signal='pain_expressed'.
    """
    results      = []
    seen_authors = set()
    date_str     = datetime.now().strftime("%Y-%m-%d")

    # If a specific query was given, use Reddit's search RSS
    if query:
        xml   = _reddit_rss(search_query=query, limit=25)
        posts = _parse_reddit_rss(xml)
        time.sleep(3.0)
        sources = [posts]
    else:
        # Browse curated subreddits — use pain-query RSS for focus
        sources = []
        for q in REDDIT_PAIN_QUERIES[:6]:   # top 6 queries, spread across subreddits
            xml = _reddit_rss(search_query=q, limit=25)
            if xml:
                sources.append(_parse_reddit_rss(xml))
            time.sleep(4.0)   # Be polite — Reddit rate limits at 1 req/sec, but be safe

    for posts in sources:
        for p in posts:
            if len(results) >= limit:
                break

            title     = p.get("title", "").strip()
            author    = p.get("author", "").strip()
            url       = p.get("url", "")
            subreddit = p.get("subreddit", "")

            if not title or not author or author in seen_authors:
                continue
            if author.lower() in ("[deleted]", "automoderator"):
                continue

            combined = title.lower()
            if not any(kw in combined for kw in REDDIT_PAIN_KW):
                continue

            seen_authors.add(author)
            quote = title[:120]

            results.append({
                "name":                   author,
                "website":                "",
                "_reddit_username":        author,
                "_reddit_quote":           quote,
                "_reddit_post_url":        url,
                "_reddit_subreddit":       subreddit,
                "formatted_phone_number":  "",
                "formatted_address":       "United States",
                "category":               "reddit",
                "source":                 "reddit",
                "signal":                 "pain_expressed",
                "signal_detail":          f'Reddit r/{subreddit or "search"}: "{quote}" ({date_str})',
            })

    # Phase 2: fetch post body via Reddit JSON API — business owners often link their
    # site or mention their company in the post text itself (profile pages almost never have websites).
    SKIP_HOSTS = (
        "reddit.com", "redd.it", "i.redd.it", "imgur.com",
        "redditstatic.com", "preview.redd.it", "www.w3.org",
        "schema.org", "ogp.me", "ns.adobe.com", "purl.org",
        "googleapis.com", "gstatic.com", "cloudfront.net",
        "amazonaws.com", "cdn.", "static.", "fonts.",
        "apple.com", "microsoft.com", "twitter.com/intent",
        "youtube.com", "instagram.com", "facebook.com",
        "linkedin.com", "tiktok.com",
    )

    def _extract_website(text: str) -> str:
        """Pull the first plausible business website from a block of text."""
        urls = re.findall(r'https?://[^\s\'"<>&){}\[\]]{10,}', text)
        for candidate in urls:
            candidate = candidate.rstrip(".,;)\\'\"")
            m = re.match(r'https?://([^/]+)', candidate)
            if not m:
                continue
            host = m.group(1).lower()
            if any(s in host for s in SKIP_HOSTS):
                continue
            if not re.search(r'\.[a-z]{2,6}$', host):
                continue
            clean = candidate.split("?")[0].rstrip("/")
            if len(clean) > 10:
                return clean
        return ""

    for biz in results:
        post_url = biz.get("_reddit_post_url", "")
        if not post_url:
            continue
        try:
            # Reddit serves post JSON at the post URL + ".json"
            json_url = post_url.rstrip("/") + ".json"
            req = urllib.request.Request(
                json_url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; RSS Reader)"}
            )
            with urllib.request.urlopen(req, timeout=12) as r:
                data = json.loads(r.read())
            # data[0].data.children[0].data.selftext — the post body
            selftext = ""
            try:
                selftext = data[0]["data"]["children"][0]["data"].get("selftext", "")
            except (KeyError, IndexError, TypeError):
                pass
            if selftext:
                site = _extract_website(selftext)
                if site:
                    biz["website"] = site
                    username = biz.get("_reddit_username", "?")
                    print(f"  [reddit] {username} → {site} (from post body)")
        except Exception:
            pass
        time.sleep(2.5)

    print(f"[reddit] {len(results)} pain-signal posts found")
    return results


# ─── Source 3b: Hacker News Ask HN / comments ────────────────────────────────
# Signal: technical founder describes an ops problem publicly in Ask HN or a comment.
# Best targets: SaaS founders, tech-enabled agencies, dev shops.

HN_PAIN_QUERIES = [
    "automate reporting",
    "manual ops problem",
    "we still do manually",
    "spreadsheet hell",
    "anyone automate their workflow",
    "how do you handle reporting",
    "n8n automation",
    "make.com workflow",
    "zapier alternative",
]


def _hn_algolia_fetch(query: str, limit: int = 20) -> list:
    """
    Fetch from HN Algolia API by resolving the hostname via Google's DNS (8.8.8.8).
    The default system DNS fails for hn.algolia.com; Google DNS resolves it.
    """
    import socket
    # Resolve the real IP of hn.algolia.com via Google's public DNS
    try:
        import struct
        def _resolve_via_google_dns(hostname: str) -> str:
            """Minimal DNS-over-UDP query to 8.8.8.8 to resolve a hostname."""
            # Build a simple DNS query packet
            tx_id   = b'\xab\xcd'
            flags   = b'\x01\x00'   # standard query, recursion desired
            counts  = b'\x00\x01\x00\x00\x00\x00\x00\x00'
            # Encode hostname as DNS labels
            labels  = b''
            for part in hostname.split('.'):
                enc = part.encode()
                labels += bytes([len(enc)]) + enc
            labels += b'\x00'
            qtype   = b'\x00\x01'   # A record
            qclass  = b'\x00\x01'   # IN
            packet  = tx_id + flags + counts + labels + qtype + qclass

            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(5)
            sock.sendto(packet, ("8.8.8.8", 53))
            resp, _  = sock.recvfrom(512)
            sock.close()

            # Parse the response — skip header (12 bytes) + question section, find answer IPs
            offset = 12
            # Skip question: hop over labels
            while resp[offset] != 0:
                if resp[offset] & 0xc0 == 0xc0:   # pointer
                    offset += 2; break
                offset += resp[offset] + 1
            else:
                offset += 1
            offset += 4   # skip qtype + qclass
            # Parse first answer record
            if resp[offset] & 0xc0 == 0xc0:
                offset += 2   # compressed label pointer
            # rtype(2) + rclass(2) + ttl(4) + rdlen(2) = 10; now at start of rdata
            rtype  = (resp[offset] << 8) | resp[offset + 1]
            rdlen  = (resp[offset + 8] << 8) | resp[offset + 9]
            offset += 10
            if rtype == 1 and rdlen == 4:
                ip = ".".join(str(b) for b in resp[offset:offset + 4])
                return ip
            return ""
        ip = _resolve_via_google_dns("hn.algolia.com")
    except Exception:
        ip = ""

    if not ip:
        return []

    # Now fetch from the API using the resolved IP directly, with Host header
    url = (
        f"https://{ip}/api/v1/search"
        f"?query={urllib.parse.quote(query)}&tags=ask_hn&hitsPerPage={limit}"
    )
    try:
        import ssl
        # Need to bypass cert verification since we're using raw IP not hostname
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode    = ssl.CERT_NONE
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0", "Host": "hn.algolia.com"}
        )
        with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
            return json.loads(r.read()).get("hits", [])
    except Exception:
        return []


def scrape_hn_pain(query: str = "", limit: int = 15) -> list:
    """
    Find Hacker News Ask HN posts describing ops/automation pain.
    Uses Algolia API via Google DNS (8.8.8.8) to bypass local DNS failure for hn.algolia.com.
    Falls back to empty results if DNS trick fails (network-level block).
    """
    queries     = [query] if query else HN_PAIN_QUERIES
    results     = []
    seen_titles = set()
    date_str    = datetime.now().strftime("%Y-%m-%d")

    pain_keywords = (
        "automate", "automation", "manual", "spreadsheet",
        "crm", "reporting", "workflow", "n8n", "zapier",
        "agency", "clients", "hours", "ops", "pipeline",
    )

    for q in queries:
        if len(results) >= limit:
            break

        hits = _hn_algolia_fetch(q, limit=15)
        if not hits:
            # DNS trick failed — skip remaining queries (no point trying)
            break

        for hit in hits:
            if len(results) >= limit:
                break

            author  = hit.get("author", "").strip()
            title   = hit.get("title") or hit.get("comment_text", "")
            title   = re.sub(r'<[^>]+>', ' ', title or "").strip()[:200]

            if not author or not title or title in seen_titles:
                continue

            combined = title.lower()
            if not any(kw in combined for kw in pain_keywords):
                continue
            if len(title) < 20:
                continue

            seen_titles.add(title)
            quote = title[:120]

            results.append({
                "name":                   author,
                "website":                "",
                "_hn_username":            author,
                "_hn_quote":               quote,
                "formatted_phone_number":  "",
                "formatted_address":       "United States",
                "category":               "hn",
                "source":                 "hn",
                "signal":                 "pain_expressed",
                "signal_detail":          f'HN Ask: "{quote}" ({date_str})',
            })

        time.sleep(0.5)

    print(f"[hn] {len(results)} pain-signal posts found")
    return results


# ─── Source 3: Y Combinator directory ────────────────────────────────────────

YC_INDUSTRIES = {
    "media":       "Media+%26+Entertainment",
    "saas":        "B2B+Software+%26+Services",
    "ecommerce":   "Consumer",
    "ai":          "Artificial+Intelligence",
    "marketing":   "Marketing",
    "video":       "Video",
    "content":     "Content+Creation",
}

# Recent active batches
YC_BATCHES = "batch=W25&batch=S25&batch=W24&batch=S24"


def scrape_yc(industry: str = "", limit: int = 10) -> list:
    """YC company directory — currently unavailable (Algolia API is IP-restricted).
    Use --source dr for agency prospects or --source maps for local businesses."""
    print("[yc] YC directory is unavailable — their Algolia API is IP-restricted to browser sessions.")
    print("[yc] Use --source dr for US agency prospects instead.")
    return []


# ─── Source 4: ProductHunt recent launches ────────────────────────────────────
# Signal: company just launched a product = no ops systems built yet, founder overwhelmed.
# Best targets: SaaS, AI tools, productivity apps. Skip: games, hardware, consumer.

PH_SKIP_TAGS = {"game", "gaming", "hardware", "crypto", "blockchain", "nft", "podcast",
                "book", "newsletter", "browser extension", "chrome extension", "font"}

PH_TARGET_TAGS = {"saas", "ai", "productivity", "developer tools", "no-code", "automation",
                  "marketing", "analytics", "crm", "b2b", "api", "workflow"}


def scrape_producthunt(limit: int = 10) -> list:
    """
    Uses ProductHunt RSS feed to get recent launches, then visits each product's
    website directly. No PH session needed, no bot detection.
    """
    import xml.etree.ElementTree as ET

    feed_url = "https://www.producthunt.com/feed"
    print(f"[ph] RSS: {feed_url}")

    NS_ATOM = "http://www.w3.org/2005/Atom"

    articles = []
    try:
        req = urllib.request.Request(feed_url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept":     "application/atom+xml, application/xml, */*",
        })
        with urllib.request.urlopen(req, timeout=15) as r:
            xml_bytes = r.read()
        root = ET.fromstring(xml_bytes)

        for entry in root.findall(f"{{{NS_ATOM}}}entry"):
            title_el = entry.find(f"{{{NS_ATOM}}}title")
            title    = (title_el.text or "").strip() if title_el is not None else ""

            # Atom link is an element with href attribute
            link_el  = entry.find(f"{{{NS_ATOM}}}link[@rel='alternate']")
            if link_el is None:
                link_el = entry.find(f"{{{NS_ATOM}}}link")
            link = (link_el.get("href") or "").strip() if link_el is not None else ""

            summary_el = entry.find(f"{{{NS_ATOM}}}summary")
            desc       = (summary_el.text or "").strip() if summary_el is not None else ""

            published_el = entry.find(f"{{{NS_ATOM}}}published")
            date         = (published_el.text or "")[:10] if published_el is not None else ""

            # PH Atom feed doesn't expose the product's external website directly.
            # We resolve it using DuckDuckGo instant answers on the product name.
            website = ""

            if title and link:
                articles.append({"name": title, "link": link, "website": website,
                                  "desc": re.sub(r'<[^>]+>', '', desc)[:200], "date": date})
    except Exception as e:
        print(f"[ph] Feed error: {e}", file=sys.stderr)
        return []

    if not articles:
        print("[ph] No articles from RSS feed.")
        return []

    print(f"[ph] {len(articles)} launches from RSS. Building prospect list...")

    today   = datetime.now().strftime("%Y-%m-%d")
    results = []
    count   = 0

    for p in articles:
        if count >= limit:
            break
        name    = p["name"].strip()
        website = p["website"].strip()
        tagline = p["desc"][:80]
        date    = p["date"][:10] or today

        if not name or len(name) < 3:
            continue

        # Skip bot/extension/crypto noise via name heuristics
        name_lower = name.lower()
        if any(skip in name_lower for skip in ("chrome extension", "browser extension",
               "nft", "token", "blockchain", "podcast", "newsletter issue")):
            continue

        # Website: use DuckDuckGo instant-answer to find the product's real website
        if not website:
            website = find_website_by_name(name, tagline)

        results.append({
            "name":    name,
            "website": website,
            "tagline": tagline,
            "votes":   0,
            "source":  "ph",
            "signal":  "product_launch",
            "signal_detail": f"Launched on ProductHunt, {date}",
            "formatted_phone_number": "",
            "formatted_address":      "United States",
            "category": "saas",
        })
        count += 1
        print(f"  {name} | {website or 'no website'}")

    print(f"[ph] {len(results)} qualifying launches")
    return results


# ─── Source 5: TechCrunch funding news ───────────────────────────────────────
# Signal: company just raised Series A/B = has money, operational scaling pain imminent.
# Best targets: SaaS, AI, media/content companies that raised $2M-$50M.

def scrape_techcrunch_funding(limit: int = 10) -> list:
    """
    Uses TechCrunch RSS feed + DuckDuckGo instant-answer to find company websites.
    No Playwright needed, no paywall issues.
    """
    import xml.etree.ElementTree as ET

    results      = []
    feed_urls    = [
        "https://techcrunch.com/tag/funding/feed/",
        "https://techcrunch.com/category/venture/feed/",
    ]

    articles = []
    for feed_url in feed_urls:
        print(f"[tc] RSS: {feed_url}")
        try:
            req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                xml_bytes = r.read()
            root = ET.fromstring(xml_bytes)
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link  = (item.findtext("link") or "").strip()
                date  = (item.findtext("pubDate") or "")[:16]
                desc  = (item.findtext("description") or "").strip()
                if title and link:
                    articles.append({"title": title, "link": link, "date": date, "desc": desc})
        except Exception as e:
            print(f"[tc] RSS error: {e}", file=sys.stderr)

    if not articles:
        print("[tc] No articles from RSS. TechCrunch may have changed their feed URL.")
        return []

    print(f"[tc] {len(articles)} articles from RSS. Filtering for funding rounds...")

    # Filter and parse funding articles
    funding_articles = []
    seen_companies   = set()

    for art in articles:
        title       = art["title"]
        title_lower = title.lower()

        funding_keywords = ("raises", "raised", "funding", "series a", "series b",
                            "seed round", "million", "investment", "secures", "closes")
        if not any(k in title_lower for k in funding_keywords):
            continue

        # Amount extraction
        amount_m = 0
        amount_match = re.search(r'\$(\d+(?:\.\d+)?)\s*(m|million|b|billion)', title_lower)
        if amount_match:
            amount_m = float(amount_match.group(1))
            if amount_match.group(2) in ("b", "billion"):
                amount_m *= 1000
        if amount_m > 80:  # Skip mega-rounds
            continue

        # Company name extraction — strip "X-backed", "Former [X]", "How [N]" prefixes
        company = ""
        clean_title = re.sub(
            r'^(?:[A-Za-z\s]+-backed\s+|Former\s+[A-Za-z]+\s+|How\s+\d+\s+)',
            '', title
        ).strip()

        for pattern in [
            r'^([A-Z][A-Za-z0-9\s\.\-]{2,30}?)\s+(?:raises|raised|secures|closes|lands|gets)\b',
            r'^([A-Z][A-Za-z0-9\s\.\-]{2,30}?),\s+(?:a|an|the|which|that)\s+',
        ]:
            m = re.match(pattern, clean_title)
            if m:
                company = m.group(1).strip().rstrip(",")
                # Remove trailing corporate suffixes
                company = re.sub(r'\s+(?:Inc\.?|LLC|Ltd\.?|Corp\.?|Co\.?)$', '', company).strip()
                break

        if not company or len(company) < 3:
            continue
        # Skip titles that read as a sentence rather than a company name
        if any(w in company.lower() for w in (" the ", " a ", " an ", " to ", " and ")):
            continue
        if company in seen_companies:
            continue

        # Stage
        stage = "Venture"
        for s in ("Series B", "Series A", "Pre-Seed", "Seed", "Series C"):
            if s.lower() in title_lower:
                stage = s
                break
        if stage == "Series C":
            continue

        seen_companies.add(company)
        amount_str = f"${int(amount_m)}M" if amount_m else "undisclosed"
        funding_articles.append({**art, "company": company, "stage": stage,
                                  "amount_m": amount_m, "amount_str": amount_str})

    print(f"[tc] {len(funding_articles)} qualifying rounds. Opening articles for website links...")

    if not funding_articles:
        return []

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[prospector] Playwright not installed.")
        sys.exit(1)

    # TechCrunch articles are behind a paywall — use DuckDuckGo to find each company's website
    for art in funding_articles[:limit]:
        company    = art["company"]
        stage      = art["stage"]
        amount_str = art["amount_str"]
        date       = art["date"][:10]
        tagline    = art["title"][:100]

        # DDG lookup for the company's website
        website = find_website_by_name(company, f"startup {stage}")
        print(f"  {company} | {stage} {amount_str} | {website or 'no website'}")

        results.append({
            "name":    company,
            "website": website,
            "tagline": tagline,
            "source":  "tc",
            "signal":  "funding_raised",
            "signal_detail": f"Raised {amount_str} ({stage}), {date}",
            "stage":   stage,
            "amount":  amount_str,
            "formatted_phone_number": "",
            "formatted_address":      "United States",
            "category": "startup",
        })
        time.sleep(0.3)

    print(f"[tc] {len(results)} funded companies")
    return results


# ─── Website analysis ─────────────────────────────────────────────────────────

def _classify_site(html_lower: str, source: str, name: str) -> str:
    """Classify: agency | startup | ecommerce | energy | local"""
    if source in ("clutch", "dr"):
        return "agency"
    if source in ("yc", "ph", "tc", "ih"):
        return "startup"
    # Energy / oil & gas — name-first detection, then HTML signals
    # "energy" alone is too broad (Synergy Labs, Energy Solutions). Use specific oil/gas terms only.
    name_lower = name.lower()
    energy_name_match = (
        any(x in name_lower for x in (
            "petroleum", "oilfield", "drilling", "upstream", "midstream", "downstream",
            "oilwell", "wellhead", "fractur", " lng", " lpg", "refiner",
            "natural gas", "oil & gas", "oil and gas",
        )) or
        # "oil" / "gas" only if they appear as standalone words (not synergy, gasket, etc.)
        bool(re.search(r'\boil\b', name_lower)) or
        bool(re.search(r'\b(gas|gases)\b', name_lower) and any(
            x in name_lower for x in ("oil", "petroleum", "energy", "field", "well", "producer")))
    )
    energy_html_signals = (
        ("oil" in html_lower or "petroleum" in html_lower or "natural gas" in html_lower) +
        ("drilling" in html_lower or "reservoir" in html_lower) +
        ("upstream" in html_lower or "downstream" in html_lower or "midstream" in html_lower) +
        ("oilfield" in html_lower or "exploration" in html_lower or "refinery" in html_lower) +
        ("barrel" in html_lower or "bbl" in html_lower or "mmbtu" in html_lower)
    )
    if energy_name_match or energy_html_signals >= 2:
        return "energy"
    agency_signals = (
        ("clients" in html_lower) +
        ("case study" in html_lower or "case studies" in html_lower) +
        ("agency" in name.lower() or "studio" in name.lower() or "agency" in html_lower) +
        ("portfolio" in html_lower and ("branding" in html_lower or "campaign" in html_lower)) +
        ("our team" in html_lower and "designers" in html_lower)
    )
    if "shopify" in html_lower or "woocommerce" in html_lower:
        return "ecommerce"
    if agency_signals >= 2:
        return "agency"
    return "local"


def _agency_observations(html_lower: str) -> list:
    obs = []
    has_portal   = any(x in html_lower for x in ("client login", "client portal", "client area", "dashboard", "login"))
    has_reports  = any(x in html_lower for x in (
        "databox", "looker", "tableau", "google data studio", "report builder",
        "hubspot", "salesforce",  # both have built-in reporting — don't pitch reporting gap to these users
    ))
    has_schedule = any(x in html_lower for x in ("buffer", "hootsuite", "sprout social", "later.com", "publer", "metricool", "loomly"))
    has_crm      = any(x in html_lower for x in ("hubspot", "salesforce", "pipedrive", "zoho", "monday.com", "asana"))

    if not has_portal:
        obs.append("No client portal. Clients are getting updates over email, which doesn't scale past 5 clients")
    if not has_reports:
        obs.append("No automated reporting visible. Monthly reports probably eat 1-2 days of someone's time")
    if not has_schedule:
        obs.append("No content scheduling tool detected. Posting manually or paying per platform is expensive at scale")
    if not has_crm:
        obs.append("No CRM visible. Leads and client comms probably tracked in spreadsheets or email threads")

    service_count = sum(1 for s in ("seo", "social media", "video", "email marketing", "ppc", "content", "influencer", "branding") if s in html_lower)
    if service_count >= 4:
        obs.append(f"Offering {service_count}+ services. Delivering all of these manually for multiple clients is a capacity trap")

    return obs


def _startup_observations(html_lower: str) -> list:
    obs = []
    has_automation = any(x in html_lower for x in ("zapier", "make.com", "n8n", "airtable", "notion automations", "retool"))
    has_onboarding = any(x in html_lower for x in ("onboarding", "get started", "setup wizard", "quick start"))
    has_analytics  = any(x in html_lower for x in ("amplitude", "mixpanel", "segment", "posthog", "hotjar"))

    if not has_automation:
        obs.append("No automation layer visible. Ops are probably manual, which breaks when volume picks up")
    if not has_onboarding:
        obs.append("No visible onboarding flow. New users probably need hand-holding which doesn't scale")
    if not has_analytics:
        obs.append("No product analytics visible. Hard to know where users drop off without instrumentation")
    if any(x in html_lower for x in ("waitlist", "beta", "early access", "launching soon")):
        obs.append("Still in early access. The automation foundation is cheapest to build now, before scale locks you in")

    return obs


def _local_observations(html_lower: str) -> list:
    obs = []
    has_chat   = any(x in html_lower for x in ("tawk.to", "intercom", "livechat", "freshchat", "crisp", "zendesk"))
    has_book   = any(x in html_lower for x in ("calendly", "acuity", "booksy", "cal.com", "bookingpress", "timely"))
    has_email  = any(x in html_lower for x in ("mailchimp", "klaviyo", "omnisend", "convertkit", "activecampaign"))
    has_review = any(x in html_lower for x in ("trustpilot", "yotpo", "judge.me", "stamped", "okendo", "loox"))

    if not has_chat:
        obs.append("No live chat. Questions go unanswered outside business hours")
    if not has_book and any(w in html_lower for w in ("service", "appointment", "consult", "book", "schedule")):
        obs.append("No online booking. Customers still have to call or email to book")
    if not has_email:
        obs.append("No email marketing visible. No automated follow-up after a visitor leaves")
    if not has_review and "shopify" in html_lower:
        obs.append("No review system. Missing social proof that closes undecided buyers")

    return obs


def _energy_observations(html_lower: str) -> list:
    obs = []
    has_reporting  = any(x in html_lower for x in ("drillinginfo", "spotfire", "tableau", "power bi", "enverus", "wellview"))
    has_compliance = any(x in html_lower for x in ("compliance", "regulatory", "epa", "osha", "incident reporting"))
    has_scada      = any(x in html_lower for x in ("scada", "dcs", "historian", "opc", "pi system"))
    has_crm        = any(x in html_lower for x in ("salesforce", "hubspot", "pipedrive", "crm"))
    has_afe        = any(x in html_lower for x in ("afe", "authorization for expenditure", "cost tracking"))

    if not has_reporting:
        obs.append("No production reporting tool visible. Field data probably moving from paper or Excel into reports manually")
    if not has_compliance:
        obs.append("No compliance tracking visible. Regulatory filings and incident logs probably handled manually")
    if not has_afe:
        obs.append("No AFE or cost-tracking integration visible. Project cost data probably reconciled manually each period")
    if not has_crm:
        obs.append("No CRM visible. Vendor and partner relationships tracked in email or spreadsheets")
    if not has_scada and any(x in html_lower for x in ("well", "field", "pipeline", "facilities")):
        obs.append("No SCADA or data historian integration visible. Real-time field data probably not flowing into reports")

    return obs


def analyze_website_playwright(page, website: str, business_name: str,
                                source: str = "maps") -> dict:
    if not website:
        return {"tech_stack": [], "observations": [], "angle": "", "email": "",
                "biz_type": "local", "page_text": "", "founder_name": ""}

    if not website.startswith("http"):
        website = "https://" + website

    try:
        page.goto(website, wait_until="domcontentloaded", timeout=15000)
        page.wait_for_timeout(1500)
    except Exception:
        return {"tech_stack": [], "observations": [], "angle": "", "email": "",
                "biz_type": "local", "page_text": "", "founder_name": ""}

    html_text  = page.content()
    html_lower = html_text.lower()

    # Extract visible text for Claude analysis (strips HTML tags)
    visible_text = re.sub(r'<[^>]+>', ' ', html_text)
    visible_text = re.sub(r'\s+', ' ', visible_text).strip()[:4000]

    tech_stack = []
    if "shopify" in html_lower or "cdn.shopify" in html_lower:
        tech_stack.append("Shopify")
    if "wordpress" in html_lower or "wp-content" in html_lower:
        tech_stack.append("WordPress")
    if "webflow" in html_lower:
        tech_stack.append("Webflow")
    if "wix.com" in html_lower or "wixsite" in html_lower:
        tech_stack.append("Wix")
    if "squarespace" in html_lower:
        tech_stack.append("Squarespace")
    if "react" in html_lower or "next.js" in html_lower or "_next" in html_lower:
        tech_stack.append("React/Next.js")
    if "hubspot" in html_lower:
        tech_stack.append("HubSpot")

    biz_type     = _classify_site(html_lower, source, business_name)
    observations = {
        "agency":    lambda: _agency_observations(html_lower),
        "startup":   lambda: _startup_observations(html_lower),
        "ecommerce": lambda: _local_observations(html_lower),
        "energy":    lambda: _energy_observations(html_lower),
        "local":     lambda: _local_observations(html_lower),
    }.get(biz_type, lambda: _local_observations(html_lower))()

    emails = _extract_emails_from_content(html_text)

    # Also try contact/about/team pages for email AND founder name
    founder_name = ""
    extra_pages  = ["/contact", "/contact-us", "/about", "/team", "/about-us"]
    base         = website.rstrip("/")
    for path in extra_pages:
        if emails and founder_name:
            break
        try:
            page.goto(base + path, wait_until="domcontentloaded", timeout=10000)
            page.wait_for_timeout(800)
            page_content = page.content()
            if not emails:
                emails = _extract_emails_from_content(page_content)
            # Try to extract founder/CEO name from team/about pages
            if not founder_name and path in ("/about", "/team", "/about-us"):
                text = re.sub(r'<[^>]+>', ' ', page_content)
                visible_text += " " + text[:1500]  # append to context for Claude
                # Heuristic: look for "CEO", "Founder", "Co-Founder" near a name
                founder_m = re.search(
                    r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s*[,\n|]?\s*(?:CEO|Founder|Co-Founder|Managing Director|President)',
                    page_content
                )
                _job_title_words = {
                    "executive","vice","president","senior","director","associate",
                    "marketing","digital","content","creative","account","growth",
                    "managing","chief","principal","lead","head","officer",
                }
                if founder_m:
                    candidate = founder_m.group(1).strip()
                    # Reject if any word is a common job title word (not a real name)
                    if not any(w.lower() in _job_title_words for w in candidate.split()):
                        founder_name = candidate
        except Exception:
            pass

    angle = observations[0] if observations else f"noticed something on {business_name}"

    return {
        "tech_stack":    tech_stack,
        "observations":  observations,
        "angle":         angle,
        "email":         emails[0] if emails else "",
        "biz_type":      biz_type,
        "page_text":     visible_text,
        "founder_name":  founder_name,
    }


def _extract_emails_from_content(html_text: str) -> list:
    skip_domains = {
        "example.com","sentry.io","wixpress.com","shopify.com","w3.org",
        "schema.org","googleapis.com","gstatic.com","facebook.com","twitter.com",
        "instagram.com","linkedin.com","apple.com","google.com","amazon.com",
        "microsoft.com","cloudflare.com","jquery.com","unpkg.com","github.com",
        "youtube.com","tiktok.com","pinterest.com","yelp.com","tripadvisor.com",
        "squarespace.com","webflow.io","template.index","myshopify.com",
        "clutch.co","ycombinator.com","typeform.com","mailchimp.com",
        # Template/placeholder emails — never real contacts
        "brand.com","company.com","yourdomain.com","youremail.com","yourname.com",
        "domain.com","email.com","test.com","placeholder.com","acme.com",
    }
    skip_prefixes = ("noreply","no-reply","donotreply","mailer-daemon","postmaster",
                     "abuse","spam","webmaster","info@wp","privacy@","press@",
                     "legal@","dmca@","support@sentry","careers@","jobs@")

    real_tlds = {
        "com","net","org","io","co","us","uk","ca","au","de","fr","nl","se","no",
        "shop","store","online","app","email","biz","info","pro","design","studio",
        "agency","media","digital","brand","style","fashion","nyc","la","miami","ai",
        "vc","tech","solutions","group","systems","services","consulting","marketing",
    }

    raw  = re.findall(r'mailto:([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})', html_text)
    raw += re.findall(r'\b([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})\b', html_text)

    seen, clean = set(), []
    for email in raw:
        email  = email.lower().strip(".")
        local, _, domain = email.partition("@")
        if "." not in domain:
            continue
        tld = domain.rsplit(".", 1)[-1]
        if tld in ("jpg","jpeg","png","gif","webp","svg","2x","ico","pdf","mp4","mov","zip","js","css","html","xml"):
            continue
        if tld not in real_tlds:
            continue
        if re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-', local):
            continue
        if "/" in local or "\\" in local:
            continue
        if re.search(r'\.(jpg|png|gif|webp|svg|ico)$', local):
            continue
        if domain in skip_domains:
            continue
        if any(email.startswith(p) for p in skip_prefixes):
            continue
        if email not in seen:
            seen.add(email)
            clean.append(email)
    return clean[:3]


# ─── Decision-maker email finder (Hunter.io) ─────────────────────────────────

_DECISION_ROLES = {"ceo", "founder", "co-founder", "owner", "president",
                   "coo", "cto", "head", "director", "vp", "managing"}

def find_website_by_name(name: str, tagline: str = "") -> str:
    """
    Try DuckDuckGo instant-answer first, then domain guessing with HTTP probing.
    Works for well-known entities (DDG) and startups with predictable domains (guessing).
    """
    # 1. DuckDuckGo instant-answer (good for established companies)
    query = f"{name} company startup"
    url   = (f"https://api.duckduckgo.com/?q={urllib.parse.quote(query)}"
             f"&format=json&no_redirect=1&no_html=1&skip_disambig=1")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())

        abstract_url = data.get("AbstractURL", "")
        if abstract_url and not any(s in abstract_url for s in
                                    ("producthunt.com", "twitter.com", "wikipedia",
                                     "facebook.com", "linkedin.com")):
            return abstract_url.split("?")[0].rstrip("/")

        official = data.get("OfficialWebsite", "")
        if official:
            return official.rstrip("/")
    except Exception:
        pass

    # 2. Domain guessing: common startup TLD patterns
    name_slug = re.sub(r'[^a-zA-Z0-9]', '', name).lower()
    if len(name_slug) < 3:
        return ""

    candidates = [
        f"https://{name_slug}.com",
        f"https://{name_slug}.ai",
        f"https://{name_slug}.io",
        f"https://get{name_slug}.com",
        f"https://try{name_slug}.com",
        f"https://{name_slug}.co",
        f"https://{name_slug}.app",
    ]
    for candidate in candidates:
        try:
            req = urllib.request.Request(
                candidate, method="HEAD",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            resp = urllib.request.urlopen(req, timeout=3)
            if resp.status < 400:
                return candidate.rstrip("/")
        except Exception:
            pass

    return ""


def find_decision_maker_email(domain: str) -> dict:
    """
    Try Hunter.io domain search first (if HUNTER_API_KEY set).
    Returns: {"email": str, "name": str, "role": str, "confidence": int}
    Falls back to empty dict (caller falls back to website scraping).
    """
    if not HUNTER_KEY or not domain:
        return {}

    domain = re.sub(r'^https?://', '', domain).split('/')[0].strip()
    if not domain:
        return {}

    url = (f"https://api.hunter.io/v2/domain-search"
           f"?domain={urllib.parse.quote(domain)}"
           f"&limit=10&api_key={HUNTER_KEY}")
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            data = json.loads(r.read())
    except Exception as e:
        print(f"  [hunter] Error: {e}", file=sys.stderr)
        return {}

    emails = data.get("data", {}).get("emails", [])
    if not emails:
        return {}

    # Prefer decision-maker roles with high confidence
    best = None
    for e in emails:
        role        = (e.get("position") or "").lower()
        confidence  = e.get("confidence") or 0
        is_decision = any(r in role for r in _DECISION_ROLES)
        if is_decision and confidence >= 50:
            if best is None or confidence > best.get("confidence", 0):
                best = {
                    "email":      e.get("value", ""),
                    "name":       f"{e.get('first_name','')} {e.get('last_name','')}".strip(),
                    "role":       e.get("position", ""),
                    "confidence": confidence,
                }

    # If no decision-maker found, take highest-confidence email
    if not best and emails:
        e    = max(emails, key=lambda x: x.get("confidence", 0))
        best = {
            "email":      e.get("value", ""),
            "name":       f"{e.get('first_name','')} {e.get('last_name','')}".strip(),
            "role":       e.get("position", ""),
            "confidence": e.get("confidence", 0),
        }

    return best or {}


# ─── Email personalization ────────────────────────────────────────────────────

def _claude_analyze_and_write(
    business_name: str,
    website: str,
    page_text: str,
    signal: str,
    signal_detail: str,
    biz_type: str,
    tech_stack: list,
    founder_name: str = "",
) -> dict:
    """
    Claude reads the actual website content + the trigger signal and produces:
      - founder_name (if found on site)
      - specific_pain (one concrete observation from the site)
      - email_body (under 90 words, signed Emmanuel)
      - subject_line (3-5 words, signal-specific)
    Returns a dict with those keys. Falls back to empty if no AI key.
    """
    if not AI_KEY.startswith("sk-ant-"):
        return {}

    signal_context = {
        "product_launch": (
            f"TRIGGER: {business_name} just launched on ProductHunt ({signal_detail}). "
            f"They probably have no ops automation yet. The earlier you build it the cheaper."
        ),
        "funding_raised": (
            f"TRIGGER: {business_name} just raised money ({signal_detail}). "
            f"They have capital and are now under pressure to scale. "
            f"Manual ops become the first bottleneck at this stage."
        ),
        "website_gap": (
            f"TRIGGER: Website analysis revealed operational gaps. "
            f"Use the most specific one from the website content below."
        ),
    }.get(signal, "Use the most specific operational gap visible from the website.")

    tech_text    = ", ".join(tech_stack) if tech_stack else "unclear"
    founder_hint = f"Known founder/CEO name: {founder_name}." if founder_name else ""

    prompt = f"""You are analyzing the website of {business_name} to write a cold outreach email on behalf of Emmanuel, an AI automation builder.

Website: {website}
Tech stack detected: {tech_text}
{founder_hint}

WEBSITE CONTENT (first 4000 chars of visible text):
---
{page_text[:4000]}
---

{signal_context}

ABOUT EMMANUEL:
He builds AI automation systems: n8n workflows, Make scenarios, Claude API integrations.
Specific work he has done: automated reporting pipeline (pulls GA4, Meta, ad platforms, formats per client, emails itself weekly), CRM lead automation (contact enters, categorized, Slack alert, follow-up queued), multi-platform social publishing (copy approved once, posted everywhere on schedule), AI agent for customer support routing, n8n content pipeline that reached 1.3M views.
He works with agencies, e-commerce brands, SaaS startups, and professional services.
Typical timeline: 1-3 weeks per project.

YOUR TASK — produce four labeled outputs:

1. FOUNDER_NAME: First name of the founder or CEO if visible on the site. If not found, output blank.

2. SPECIFIC_PAIN: The single most concrete, specific operational problem this company has, visible from their website or the trigger. NOT "they need automation." SPECIFIC: "they're posting to 5 platforms manually with no scheduler" or "raised $8M but onboarding is a static PDF" or "running dental marketing for 40 practices with no automated reporting." Under 20 words. If you cannot identify something genuinely specific to THIS company (not generic to any agency), output: SKIP

3. SUBJECT: A 4-6 word subject line. Specific to their situation.
   GOOD examples: "Dental reporting ops — automatable?" / "Post-funding onboarding gap" / "Manual posting across 6 platforms?"
   BAD examples: "Partnership opportunity" / "Quick question" / "Automation for your business" / "Client reporting at [name]"
   The subject should make the recipient think "how did they know that?"

4. EMAIL: Cold outreach email. REPLY method structure:
   - R (Research): Open with ONE specific thing you saw on their site. Not "I noticed" — just state it as a fact. Make them go "how do they know that?"
   - E (Empathy): One sentence naming the cost or friction of that specific situation.
   - R (Result): One specific thing Emmanuel built that is directly relevant — proper noun + specific outcome. Not "I build automation" — name the EXACT thing and the result it produced.
   - CTA: One binary yes/no question. Answerable in 5 seconds.
   - Sign off: Emmanuel

   Hard rules for the email:
   - Under 90 words total including sign-off
   - First word cannot be "I" or "Hi" or "Hey I"
   - No em dashes
   - No: "passionate about" / "leverage" / "streamline" / "seamless" / "robust" / "cutting-edge" / "hope to hear" / "I would be delighted"
   - No corporate-speak ("facilitate", "synergy", "value-add", "utilize")
   - Must feel like a human typed this after actually reading their site
   - If SPECIFIC_PAIN is SKIP, output EMAIL: SKIP

Output format — use these exact labels:
FOUNDER_NAME: [name or blank]
SPECIFIC_PAIN: [one sentence or SKIP]
SUBJECT: [4-6 words]
EMAIL:
[the full email body, or SKIP]"""

    try:
        payload = json.dumps({
            "model":      "claude-sonnet-4-6",
            "max_tokens": 600,
            "messages":   [{"role": "user", "content": prompt}],
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "x-api-key":         AI_KEY,
                "anthropic-version": "2023-06-01",
                "content-type":      "application/json",
            }
        )
        with urllib.request.urlopen(req, timeout=25) as r:
            text = json.loads(r.read())["content"][0]["text"].strip()

        # Parse structured output
        result         = {}
        fn_m           = re.search(r'FOUNDER_NAME:\s*(.+)', text)
        pain_m         = re.search(r'SPECIFIC_PAIN:\s*(.+)', text)
        subject_m      = re.search(r'SUBJECT:\s*(.+)', text)
        email_m        = re.search(r'EMAIL:\s*\n([\s\S]+)', text)

        result["founder_name"]  = fn_m.group(1).strip() if fn_m else ""
        result["specific_pain"] = pain_m.group(1).strip() if pain_m else ""
        result["subject"]       = subject_m.group(1).strip() if subject_m else ""
        raw_email               = email_m.group(1).strip() if email_m else ""

        # If Claude found nothing specific enough, return empty so fallback runs
        if raw_email.upper().startswith("SKIP") or result["specific_pain"].upper() == "SKIP":
            return {}

        result["email_body"] = raw_email

        # Clean blank founder name
        if result["founder_name"].lower() in ("blank", "none", "unknown", "n/a", ""):
            result["founder_name"] = ""

        return result

    except Exception as e:
        print(f"[prospector] Claude analysis error: {e}", file=sys.stderr)
        return {}


_claude_cache: dict = {}  # cache per website to avoid double calls in same run

# Template saturation guard: max times the same email variant fires in one prospector run
MAX_PER_VARIANT: int = 2
_session_variant_counts: dict = {}


def _reset_variant_counts() -> None:
    global _session_variant_counts
    _session_variant_counts = {}


def _get_claude_analysis(business_name: str, website: str, page_text: str,
                         signal: str, signal_detail: str, biz_type: str,
                         tech_stack: list, founder_name: str) -> dict:
    """Run Claude analysis once per prospect, cache the result."""
    key = website or business_name
    if key not in _claude_cache:
        _claude_cache[key] = _claude_analyze_and_write(
            business_name=business_name, website=website, page_text=page_text,
            signal=signal, signal_detail=signal_detail, biz_type=biz_type,
            tech_stack=tech_stack, founder_name=founder_name,
        )
    return _claude_cache[key]


def build_email_body(business_name: str, website: str, biz_type: str,
                     tech_stack: list, observations: list,
                     signal: str = "website_gap",
                     signal_detail: str = "",
                     contact_name: str = "",
                     page_text: str = "",
                     founder_name: str = "") -> str:

    # Claude is the brain — it reads the website and writes the email
    analysis = _get_claude_analysis(
        business_name, website, page_text, signal, signal_detail,
        biz_type, tech_stack, founder_name or contact_name,
    )
    if analysis.get("email_body"):
        return analysis["email_body"]

    # Fallback (no API key or Claude error) — signal-aware static templates
    greeting = f"Hey {contact_name or founder_name}," if (contact_name or founder_name) else "Hey,"
    angle    = observations[0] if observations else "noticed something on your site"

    if signal == "funding_raised" and signal_detail:
        amount_m = re.search(r'\$[\d\.]+[MB]', signal_detail)
        amount   = amount_m.group(0) if amount_m else "recent round"
        return (
            f"{greeting}\n\nSaw {business_name} raised {amount}. "
            f"At that growth rate, manual ops become the first bottleneck. "
            f"I build automation systems for post-funding teams: onboarding flows, "
            f"reporting pipelines, CRM syncs. n8n or Make, 2-3 week build.\n\n"
            f"Worth a quick call?\n\nEmmanuel"
        ).strip()

    if signal == "product_launch":
        return (
            f"{greeting}\n\nSaw {business_name} launched recently. "
            f"The ops automation layer is cheapest to build now, before scale locks you in. "
            f"User onboarding sequences, Slack alerts, tool syncs. n8n, 2-3 weeks.\n\n"
            f"Worth a quick call?\n\nEmmanuel"
        ).strip()

    if signal == "pain_expressed" and signal_detail:
        # They publicly described their pain — reference it directly
        # signal_detail contains their exact quote
        quote_match = re.search(r'"([^"]{15,100})"', signal_detail)
        quote       = quote_match.group(1).rstrip(".,;") if quote_match else ""
        source_name = "Reddit" if "r/" in signal_detail else "Hacker News"
        if quote:
            return (
                f"{greeting}\n\n"
                f"Saw your {source_name} post — \"{quote}\".\n\n"
                f"Is that still the situation?\n\nEmmanuel"
            ).strip()
        return (
            f"{greeting}\n\n"
            f"Saw your post about the ops issue on {source_name}. "
            f"Is that still how things are running?\n\nEmmanuel"
        ).strip()

    if biz_type == "agency":
        return _personalized_agency_email(
            contact_name or founder_name, observations, tech_stack, business_name,
            page_text=page_text,
        )

    if biz_type == "energy":
        return _energy_email(contact_name or founder_name, observations, business_name)

    if biz_type == "startup":
        short_obs = observations[0].lower().rstrip(".") if observations else ""
        if short_obs:
            return (
                f"{greeting}\n\n"
                f"{business_name} {short_obs}.\n\n"
                f"At early stage that's the piece that breaks loudest when you try to scale. "
                f"I build the automation layer so it doesn't: onboarding sequences, Slack alerts, "
                f"tool syncs. Usually 2 weeks in n8n.\n\n"
                f"Is that still manual on your end?\n\nEmmanuel"
            ).strip()
        return (
            f"{greeting}\n\n"
            f"Had a look at {business_name}. Ops automation layer looks like it's still being "
            f"built manually. That's the piece that breaks at scale before anything else does.\n\n"
            f"I build it: onboarding flows, Slack alerts, tool syncs. 2 weeks in n8n.\n\n"
            f"Worth a quick call?\n\nEmmanuel"
        ).strip()

    if biz_type == "ecommerce":
        return _ecommerce_email(contact_name or founder_name, observations, business_name)

    # Generic fallback — specific observation + consequence + proof + binary close
    if observations:
        short = observations[0].rstrip(".")
        consequence = {
            "live chat": "every after-hours question goes cold",
            "review": "browsers with no reviews leave without buying",
            "booking": "potential clients hit a dead end and find someone else",
            "form": "leads land but nothing happens until someone checks email",
            "email": "follow-up depends on whoever remembered to send it",
            "crm": "lead tracking lives in someone's inbox",
            "report": "reporting eats 2-3 days a month someone could use for client work",
            "automat": "the manual work just stacks as volume grows",
            "schedul": "every post gets manually copied across platforms",
        }
        tail = next(
            (v for k, v in consequence.items() if k in short.lower()),
            "that's the part that usually breaks loudest at scale"
        )
        return (
            f"{greeting}\n\n"
            f"{business_name}: {short.lower()}.\n\n"
            f"At any real volume, {tail}.\n\n"
            f"Done this exact fix for similar businesses. Usually 1-2 weeks, "
            f"and the teams I've worked with typically get 10-15 hours a week back once it's running.\n\n"
            f"Is it still manual on your end?\n\nEmmanuel"
        ).strip()

    return (
        f"{greeting}\n\n"
        f"Looked at {business_name}'s site. Ops stack looks mostly manual still.\n\n"
        f"I build the automation layer for businesses like yours. Agencies and operators I've "
        f"worked with are saving 15-20 hours a week once things are running. Usually 1-2 weeks in n8n.\n\n"
        f"Which part is the biggest bottleneck right now?\n\nEmmanuel"
    ).strip()


def _ecommerce_email(contact_name: str, observations: list, business_name: str) -> str:
    """
    OS-voice email for ecommerce businesses. Short, specific to observed gap, binary close.
    No em dashes. No service lists.
    """
    greeting = f"Hey {contact_name}," if contact_name else "Hey,"

    chat_obs     = [o for o in observations if any(x in o.lower() for x in ("chat", "support", "hours"))]
    review_obs   = [o for o in observations if any(x in o.lower() for x in ("review", "social proof", "testimonial"))]
    email_obs    = [o for o in observations if any(x in o.lower() for x in ("email", "klaviyo", "abandon", "flow", "sequence"))]
    booking_obs  = [o for o in observations if any(x in o.lower() for x in ("booking", "calendar", "appointment"))]
    crm_obs      = [o for o in observations if any(x in o.lower() for x in ("crm", "lead", "follow", "track"))]

    if chat_obs:
        return (
            f"{greeting}\n\n"
            f"{business_name} has no live chat. After-hours questions go cold.\n\n"
            f"Did this for a Shopify brand last quarter. Set up AI chat that handles queries "
            f"24/7 and pushes hesitant buyers to checkout. They went from losing after-hours "
            f"leads to 30+ extra conversations a month.\n\n"
            f"Is customer response still manual after hours?\n\nEmmanuel"
        ).strip()

    if review_obs:
        return (
            f"{greeting}\n\n"
            f"{business_name} has no visible review system. Buyers without social proof leave.\n\n"
            f"Automated this for an e-commerce store. Post-purchase sequence collects reviews "
            f"and publishes them automatically. They hit 40 reviews in 6 weeks. Conversion rate "
            f"went up 12%.\n\n"
            f"Is review collection still manual?\n\nEmmanuel"
        ).strip()

    if email_obs:
        return (
            f"{greeting}\n\n"
            f"{business_name}: no automated email flows visible.\n\n"
            f"Abandoned carts, post-purchase sequences, winback campaigns are sitting idle. "
            f"Set this up for a consumer brand earlier this year. First 30 days: $4k recovered "
            f"from abandoned carts alone.\n\n"
            f"Is email still manual on your end?\n\nEmmanuel"
        ).strip()

    if booking_obs:
        return (
            f"{greeting}\n\n"
            f"No booking system at {business_name}. Scheduling probably runs through email "
            f"or DMs.\n\n"
            f"Automated intake to confirmation for a service business. Form, calendar sync, "
            f"reminder email. They cut 5 hours a week from scheduling admin. 1-week build.\n\n"
            f"Is booking still manual?\n\nEmmanuel"
        ).strip()

    if crm_obs:
        return (
            f"{greeting}\n\n"
            f"{business_name} doesn't seem to have a CRM wired up. Customer history and "
            f"follow-up probably living in someone's inbox.\n\n"
            f"Built this for an e-commerce brand: new customer auto-tagged, LTV tracked, "
            f"re-engage sequence fires at day 30. They stopped losing repeat buyers entirely.\n\n"
            f"Is tracking still manual?\n\nEmmanuel"
        ).strip()

    gap_line = observations[0] if observations else ""
    if gap_line:
        short = gap_line.lower().rstrip(".")
        return (
            f"{greeting}\n\n"
            f"{business_name}: {short}.\n\n"
            f"For an e-commerce store that's usually the first thing that breaks when orders pick up.\n\n"
            f"Is that still the case?\n\nEmmanuel"
        ).strip()

    return (
        f"{greeting}\n\n"
        f"Looked at {business_name}'s site. Ops layer looks mostly manual.\n\n"
        f"I automate the parts that eat the most time: post-purchase flows, review collection, "
        f"customer follow-up. Usually 1-2 weeks.\n\n"
        f"Is any of that automated on your end?\n\nEmmanuel"
    ).strip()


def _energy_email(contact_name: str, observations: list, business_name: str) -> str:
    """
    Oil & gas companies. Not a pitch. Open a conversation about their ops pain.
    Short. Diagnostic. No service description. No 'I build X'.
    """
    report_obs     = [o for o in observations if any(x in o.lower() for x in ("reporting", "field data", "excel", "paper"))]
    compliance_obs = [o for o in observations if "compliance" in o.lower() or "regulatory" in o.lower()]
    afe_obs        = [o for o in observations if "afe" in o.lower() or "cost" in o.lower()]
    crm_obs        = [o for o in observations if "crm" in o.lower() or "vendor" in o.lower()]

    greeting = f"Hey {contact_name}," if contact_name else "Hey,"

    if report_obs:
        return (
            f"{greeting}\n\n"
            f"{business_name}'s field reporting looks like it's still going through Excel or email. "
            f"That's a lot of manual data movement between the field and whoever's building the monthly numbers.\n\n"
            f"Is field reporting still a manual process on your end?\n\nEmmanuel"
        ).strip()

    if compliance_obs:
        return (
            f"{greeting}\n\n"
            f"Regulatory filings and incident tracking look manual from the outside at {business_name}. "
            f"At any real volume that's a compliance risk sitting in someone's inbox.\n\n"
            f"Is compliance reporting still handled manually?\n\nEmmanuel"
        ).strip()

    if afe_obs:
        return (
            f"{greeting}\n\n"
            f"No AFE or cost-tracking integration visible on {business_name}'s site. "
            f"Project cost reconciliation probably happening manually each period?\n\n"
            f"Is that still the case?\n\nEmmanuel"
        ).strip()

    if crm_obs:
        return (
            f"{greeting}\n\n"
            f"No vendor or partner tracking system visible at {business_name}. "
            f"Relationship management probably running through email threads or spreadsheets right now?\n\n"
            f"Curious if that's accurate.\n\nEmmanuel"
        ).strip()

    gap_line = observations[0] if observations else ""
    if gap_line:
        return (
            f"{greeting}\n\n"
            f"Noticed something looking at {business_name}: {gap_line.lower().rstrip('.')}.\n\n"
            f"Is that still the case?\n\nEmmanuel"
        ).strip()

    return (
        f"{greeting}\n\n"
        f"Had a look at {business_name}. Ops reporting looks like it might still be fairly manual.\n\n"
        f"Is that accurate?\n\nEmmanuel"
    ).strip()


def _detect_agency_niche(business_name: str, page_text: str) -> str:
    """
    Extract the agency's client niche from their page text.
    Returns a short descriptor used to make email openers specific (e.g. "dental practices",
    "e-commerce brands", "SaaS companies"). Falls back to empty string if unclear.
    """
    text = (page_text + " " + business_name).lower()
    # Ordered — most specific first
    pairs = [
        (["dental", "orthodontic", "dentist"],          "dental practices"),
        (["medical", "healthcare", "hipaa", "clinic", "patient"], "healthcare practices"),
        (["law firm", "legal", "attorney", "lawyer"],   "law firms"),
        (["real estate", "realtor", "property"],        "real estate agents"),
        (["restaurant", "food", "hospitality", "hotel"], "restaurants"),
        (["ecommerce", "e-commerce", "shopify", "woocommerce", "dma", "retail online"], "e-commerce brands"),
        (["saas", "software", "startup", "b2b tech"],  "SaaS companies"),
        (["contractor", "construction", "plumbing", "hvac", "roofing"], "home service contractors"),
        (["fitness", "gym", "wellness", "yoga", "personal trainer"], "fitness businesses"),
        (["mortgage", "insurance", "financial advisor", "wealth"], "financial services firms"),
        (["non-profit", "nonprofit", "charity", "ngo"], "nonprofits"),
    ]
    for keywords, label in pairs:
        if any(kw in text for kw in keywords):
            return label
    return ""


def _personalized_agency_email(contact_name: str, observations: list,
                                tech_stack: list, business_name: str,
                                page_text: str = "") -> str:
    """
    REPLY method: Research signal + Empathy + relevant Result + Low-friction CTA.
    Under 80 words. Opens with a specific observation. Ends with a binary yes/no question.
    Variant cap prevents the same template going to too many agencies per run.
    """
    global _session_variant_counts

    niche = _detect_agency_niche(business_name, page_text)
    # Strip plural nouns so "SaaS companies" → "SaaS", "real estate agents" → "real estate"
    _trailing = r'\s+(companies|brands|agents|businesses|firms|practices|contractors)\s*$'
    niche_adj = re.sub(_trailing, '', niche, flags=re.I).strip() if niche else ""
    niche_phrase = f"your {niche_adj} clients" if niche_adj else "your clients"

    report_obs   = [o for o in observations if any(x in o.lower() for x in ("report", "databox", "looker", "data studio"))]
    crm_obs      = [o for o in observations if any(x in o.lower() for x in ("crm", "spreadsheet", "pipedrive", "hubspot", "track"))]
    portal_obs   = [o for o in observations if "portal" in o.lower()]
    content_obs  = [o for o in observations if any(x in o.lower() for x in ("scheduling", "content", "posting", "platform"))]
    service_obs  = [o for o in observations if any(x in o.lower() for x in ("service", "offering", "5+", "6+", "multiple"))]

    greeting = f"Hey {contact_name}," if contact_name else "Hey,"

    def _under_cap(key: str) -> bool:
        return _session_variant_counts.get(key, 0) < MAX_PER_VARIANT

    def _use(key: str) -> None:
        _session_variant_counts[key] = _session_variant_counts.get(key, 0) + 1

    candidates = []
    if report_obs:   candidates.append("report")
    if crm_obs:      candidates.append("crm")
    if portal_obs:   candidates.append("portal")
    if content_obs:  candidates.append("content")
    if service_obs:  candidates.append("service")

    chosen = next((v for v in candidates if _under_cap(v)), None)

    if chosen == "report":
        _use("report")
        niche_ctx = f"for {niche_adj} clients" if niche_adj else "per client"
        return (
            f"{greeting}\n\n"
            f"{business_name} looks like it's still compiling client reports manually. "
            f"At any real volume that's 2-3 days a month that could run automatically.\n\n"
            f"Did this for a content agency earlier this year. Pulls from GA, Meta, and ad platforms, "
            f"formats per client, sends itself. They got 18 hours a month back and haven't touched "
            f"a report since.\n\n"
            f"Is reporting still manual on your end?\n\nEmmanuel"
        ).strip()

    if chosen == "crm":
        _use("crm")
        return (
            f"{greeting}\n\n"
            f"No CRM visible at {business_name}. Leads for {niche_phrase} are probably "
            f"tracked in email threads or a spreadsheet.\n\n"
            f"Built the same thing for a marketing agency: new contact auto-tagged, follow-up "
            f"queued in Slack, nothing falls through. They stopped losing leads to inbox chaos. "
            f"About 2 weeks in n8n.\n\n"
            f"Is lead tracking still manual?\n\nEmmanuel"
        ).strip()

    if chosen == "portal":
        _use("portal")
        return (
            f"{greeting}\n\n"
            f"{business_name} doesn't seem to have a client portal. "
            f"If {niche_phrase} are getting updates over email, that's 30+ minutes a day on "
            f"status messages alone.\n\n"
            f"Set this up for a 12-client agency: clients log in, see project status, get "
            f"auto-notified. They cut 2 hours a day from client comms and none of it runs manually.\n\n"
            f"Still sending updates by hand?\n\nEmmanuel"
        ).strip()

    if chosen == "content":
        _use("content")
        niche_ctx = f"for {niche_adj} clients" if niche_adj else "for multiple clients"
        return (
            f"{greeting}\n\n"
            f"No content scheduler visible at {business_name}. Running social {niche_ctx} "
            f"manually probably eats 8-10 hours a week that could run on its own.\n\n"
            f"Built a multi-platform publisher for a digital agency. Copy approved in one place, "
            f"posted everywhere on schedule. Team got 40 hours a month back. Nothing posted manually now.\n\n"
            f"Is posting still handled by someone on the team?\n\nEmmanuel"
        ).strip()

    if chosen == "service":
        _use("service")
        return (
            f"{greeting}\n\n"
            f"{business_name} is running multiple service lines. "
            f"Delivering all of those for {niche_phrase} manually means ops overhead that "
            f"grows with every new client.\n\n"
            f"I build the backend automation layer for agencies: reporting, onboarding, client comms. "
            f"Agencies I've done this for typically reclaim 15-20 hours a week within the first month.\n\n"
            f"Which part is eating the most time right now?\n\nEmmanuel"
        ).strip()

    # All variants at cap
    if candidates:
        return ""

    # No matching observations — generic but still REPLY-structured
    gap_line = observations[0] if observations else ""
    if gap_line:
        short = gap_line.lower().rstrip(".").split(".")[0]
        return (
            f"{greeting}\n\n"
            f"Noticed something on {business_name}'s site: {short}. "
            f"For an agency working with {niche_phrase} that's usually the piece that "
            f"eats the most ops time.\n\n"
            f"Is that still the case?\n\nEmmanuel"
        ).strip()

    return (
        f"{greeting}\n\n"
        f"{business_name} looks like it's running a fairly manual ops stack. "
        f"At your client volume that's probably showing up in reporting, onboarding, "
        f"or follow-up somewhere.\n\n"
        f"Is that accurate?\n\nEmmanuel"
    ).strip()


def build_subject(business_name: str, observations: list, biz_type: str,
                  signal: str = "website_gap", signal_detail: str = "",
                  page_text: str = "", tech_stack: list = None,
                  founder_name: str = "") -> str:
    # Claude writes the subject line too
    analysis = _get_claude_analysis(
        business_name, "", page_text, signal, signal_detail,
        biz_type, tech_stack or [], founder_name,
    )
    if analysis.get("subject"):
        return analysis["subject"]

    # Fallback subject lines
    if signal == "funding_raised":
        amount_m = re.search(r'\$[\d\.]+[MB]', signal_detail)
        amount   = amount_m.group(0) if amount_m else "raise"
        return f"Post-{amount} ops automation"

    if signal == "product_launch":
        return "Automation layer post-launch"

    if signal == "pain_expressed":
        # Subject references their own words — most specific possible
        source_name = "Reddit" if "r/" in signal_detail else "HN"
        quote_m = re.search(r'"([^"]{10,50})"', signal_detail)
        if quote_m:
            short = quote_m.group(1)[:40].rstrip(" .,")
            return f"Re: {short}"
        return f"Your {source_name} post"

    if biz_type == "agency":
        niche = _detect_agency_niche(business_name, page_text)
        all_obs = " ".join(observations).lower()
        # Strip trailing nouns: "SaaS companies" → "SaaS", "real estate agents" → "real estate"
        _t = r'\s+(companies|brands|agents|businesses|firms|practices|contractors)\s*$'
        niche_lbl = re.sub(_t, '', niche, flags=re.I).strip() if niche else ""
        if "report" in all_obs:
            prefix = f"{niche_lbl} reporting gap" if niche_lbl else "Client reporting gap"
            return f"{prefix}: {business_name}"
        if "crm" in all_obs or "spreadsheet" in all_obs:
            return f"Lead tracking at {business_name}"
        if "portal" in all_obs:
            return f"Client delivery: {business_name}"
        if "scheduling" in all_obs or "posting" in all_obs:
            prefix = f"{niche_lbl} posting ops" if niche_lbl else "Content posting ops"
            return f"{prefix}: {business_name}"
        if "service" in all_obs and len(observations) > 2:
            return f"Agency ops at {business_name}"
        return f"Quick thing: {business_name}"

    if biz_type == "energy":
        all_obs = " ".join(observations).lower()
        if "field data" in all_obs or "reporting" in all_obs or "excel" in all_obs:
            return f"Field reporting at {business_name}"
        if "compliance" in all_obs or "regulatory" in all_obs:
            return f"Compliance ops at {business_name}"
        if "afe" in all_obs or "cost" in all_obs:
            return f"Cost tracking at {business_name}"
        return f"Quick thing: {business_name}"

    return f"Quick thing: {business_name}"


# ─── Prospect node creation ───────────────────────────────────────────────────

def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().strip())[:40].strip("-")


def create_prospect_node(business: dict, email: str,
                         body: str, analysis: dict, niche: str = "",
                         subject: str = "") -> Path:
    PROSPECTS_DIR.mkdir(parents=True, exist_ok=True)

    name          = business.get("name", "")
    website       = business.get("website", "")
    phone         = business.get("formatted_phone_number", "")
    address       = business.get("formatted_address", "")
    source        = business.get("source", "maps")
    biz_type      = analysis.get("biz_type", "local")
    category      = business.get("category", niche)
    min_proj      = business.get("min_project", "")
    tagline       = business.get("tagline", "")
    batch         = business.get("batch", "")
    contact_name  = business.get("_contact_name", "")
    contact_role  = business.get("_contact_role", "")
    signal        = business.get("signal", "website_gap")
    signal_detail = business.get("signal_detail", "")

    slug = _slugify(name)
    path = PROSPECTS_DIR / f"{slug}.md"
    if path.exists():
        i = 2
        while path.exists():
            path = PROSPECTS_DIR / f"{slug}-{i}.md"
            i += 1

    obs_text  = "\n".join(f"- {o}" for o in analysis.get("observations", []))
    tech_text = ", ".join(analysis.get("tech_stack", [])) or "unknown"

    source_note = {
        "dr":  f"Found on DesignRush ({category} agencies).",
        "yc":  f"YC company ({batch}). Tagline: {tagline}",
        "maps": f"Found via Google Maps search.",
        "ph":  f"ProductHunt launch. {signal_detail}",
        "tc":  f"TechCrunch funding news. {signal_detail}",
    }.get(source, "Found via prospector.")

    contact_line = f"\nContact: {contact_name} ({contact_role})" if contact_name else ""

    content = f"""---
name: {contact_name or name}
company: {name}
role: {contact_role or ("Founder" if biz_type == "startup" else "Owner")}
email: {email}
phone: {phone}
website: {website}
address: {address}
category: {category}
biz_type: {biz_type}
niche: {niche}
source: {source}
signal: {signal}
subject: {subject}
status: prospect
outreach_sent_on:
platform: cold
sensitivity: private
---

## Context
{source_note}{contact_line}
Website: {website}
Tech stack: {tech_text}
Type: {biz_type}
Trigger: {signal_detail}

## Outreach Notes
{body}

## Site Observations
{obs_text if obs_text else "- No specific issues detected"}

## Conversation Log
{datetime.now().strftime("%Y-%m-%d")} — Prospect created via {source} prospector.
"""
    path.write_text(content, encoding="utf-8")
    return path


# ─── Main pipeline ────────────────────────────────────────────────────────────

_GENERIC_PREFIXES = ("info@", "hello@", "hi@", "contact@", "office@", "mail@", "admin@", "support@", "team@")

def run_prospector(source: str = "maps", query: str = "", category: str = "",
                   industry: str = "", limit: int = 10, niche: str = "",
                   auto: bool = False, dry_run: bool = False,
                   page: int = 1, pages: int = 1) -> None:
    from scripts.ops.notify import send as tg_send

    _reset_variant_counts()  # fresh variant cap for every run

    hunter_active = bool(HUNTER_KEY)
    print(f"\n[prospector] Source: {source} | Limit: {limit} | Auto: {auto} | Dry: {dry_run}")
    if hunter_active:
        print(f"[prospector] Hunter.io: enabled (decision-maker email finding active)")
    else:
        print(f"[prospector] Hunter.io: disabled (set HUNTER_API_KEY in config for better emails)")
    if not AI_KEY.startswith("sk-ant-"):
        print("[prospector] Claude analysis: disabled (ANTHROPIC_API_KEY is missing or is not an Anthropic key). Using template emails.")

    # Phase 1: Fetch businesses from the right source
    if source == "maps":
        if not query:
            print("[prospector] --query required for --source maps")
            return
        businesses = scrape_google_maps(query, limit=limit)
    elif source == "dr":
        if not category:
            print(f"[prospector] --category required. Options: {', '.join(DESIGNRUSH_CATEGORIES)}")
            return
        if pages > 1:
            businesses = []
            seen_websites = set()
            for pg in range(page, page + pages):
                print(f"[dr] Scraping page {pg}...")
                pg_biz = scrape_designrush(category, limit=limit, page=pg)
                # Detect when DesignRush repeats page 1 results for non-existent pages
                pg_websites = {b.get("website", "") for b in pg_biz if b.get("website")}
                if pg > page and pg_websites and pg_websites.issubset(seen_websites):
                    print(f"[dr] Page {pg} returned same results as previous page — no more pages")
                    break
                seen_websites.update(pg_websites)
                businesses.extend(pg_biz)
                if len(pg_biz) < limit:
                    print(f"[dr] Page {pg} returned {len(pg_biz)} (< {limit}) — no more pages")
                    break
                time.sleep(3)
        else:
            businesses = scrape_designrush(category, limit=limit, page=page)
    elif source == "reddit":
        businesses = scrape_reddit_pain(query=query, limit=limit)
    elif source == "hn":
        businesses = scrape_hn_pain(query=query, limit=limit)
    elif source == "yc":
        businesses = scrape_yc(industry=industry, limit=limit)
    elif source == "ph":
        businesses = scrape_producthunt(limit=limit)
    elif source == "tc":
        businesses = scrape_techcrunch_funding(limit=limit)
    elif source == "lj":
        # LinkedIn-style job signal hunting via RemoteOK + Adzuna
        from scripts.signal_hunter import scan_all, scan_role
        role = query or ""
        if role:
            scan_role(role, limit=limit, auto=auto, dry_run=dry_run)
        else:
            scan_all(limit_per_role=max(2, limit // 8), auto=auto, dry_run=dry_run)
        return  # signal_hunter handles its own node creation + notify
    else:
        print(f"[prospector] Unknown source: {source}. Use maps | dr | yc | ph | tc | lj")
        return

    if not businesses:
        print("[prospector] No businesses found.")
        return

    print(f"\n[prospector] Analyzing {len(businesses)} prospects...")

    created, no_email, skipped = [], [], []

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[prospector] Playwright not installed.", file=sys.stderr)
        sys.exit(1)

    with sync_playwright() as pw:
        browser = _new_browser(pw)
        page    = _new_context(browser).new_page()

        for i, biz in enumerate(businesses, 1):
            name          = biz.get("name", "?")
            website       = biz.get("website", "")
            src           = biz.get("source", source)
            signal        = biz.get("signal", "website_gap")
            signal_detail = biz.get("signal_detail", "")
            print(f"  [{i}/{len(businesses)}] {name}")

            # Reddit/HN leads: website resolved earlier inside the scraper (no-op here)

            if not website:
                print(f"     No website — skipping")
                skipped.append(name)
                continue

            # Phase 2: Analyze website + extract email
            analysis = analyze_website_playwright(page, website, name, source=src)
            biz_type = analysis.get("biz_type", "local")

            # Phase 2b: Try Hunter.io for decision-maker email
            contact_name = ""
            contact_role = ""
            email        = ""

            if hunter_active:
                domain = re.sub(r'^https?://', '', website).split('/')[0]
                hunter = find_decision_maker_email(domain)
                if hunter:
                    email        = hunter.get("email", "")
                    contact_name = hunter.get("name", "")
                    contact_role = hunter.get("role", "")
                    conf         = hunter.get("confidence", 0)
                    print(f"     Hunter: {email} ({contact_role}, {conf}% confidence)")

            # Fall back to website-scraped email
            if not email:
                email = analysis.get("email", "")

            if not email:
                print(f"     No email ({biz_type}) — skipping")
                no_email.append(name)
                continue

            # Cross-run dedup: skip if this email was already contacted
            already_sent = False
            for existing in PROSPECTS_DIR.glob("*.md"):
                try:
                    txt = existing.read_text(encoding="utf-8", errors="ignore")
                    if f"email: {email}" in txt and "outreach_sent" in txt:
                        print(f"     Already messaged ({email}) — skipping duplicate")
                        already_sent = True
                        break
                except Exception:
                    pass
            if already_sent:
                skipped.append(name)
                continue

            obs_count    = len(analysis["observations"])
            page_text    = analysis.get("page_text", "")
            founder_name = analysis.get("founder_name", "") or contact_name

            # Warn when targeting a generic inbox (no named decision-maker)
            is_generic_inbox = any(email.startswith(p) for p in _GENERIC_PREFIXES)
            if is_generic_inbox and not founder_name:
                print(f"     [WARN] Generic inbox, no named contact — lower reply probability")

            print(f"     Email: {email} | Type: {biz_type} | Issues: {obs_count} | Signal: {signal}")
            if founder_name:
                print(f"     Founder: {founder_name}")

            # Phase 3: Build subject first (needed before node creation), then body
            subject = build_subject(
                name, analysis["observations"], biz_type,
                signal=signal, signal_detail=signal_detail,
                page_text=page_text,
                tech_stack=analysis["tech_stack"],
                founder_name=founder_name,
            )
            body    = build_email_body(
                name, website, biz_type,
                analysis["tech_stack"], analysis["observations"],
                signal=signal, signal_detail=signal_detail,
                contact_name=founder_name,
                page_text=page_text,
                founder_name=founder_name,
            )

            # Variant cap: body is empty when all matching variants are saturated
            if not body:
                print(f"     [SKIP] All matching email variants already used {MAX_PER_VARIANT}x this run — skipping to avoid batch duplication")
                skipped.append(name)
                continue

            # Enrich the biz dict with contact info for the prospect node
            biz["_contact_name"] = founder_name
            biz["_contact_role"] = contact_role

            if dry_run:
                inbox_flag = " [GENERIC INBOX]" if is_generic_inbox and not founder_name else ""
                print(f"\n     [DRY RUN] Subject: {subject}{inbox_flag}")
                print(f"     Body preview: {body[:120]}...")
                created.append(name)
                continue

            # Phase 4: Create prospect node (subject stored in frontmatter)
            node_path = create_prospect_node(biz, email, body, analysis,
                                             niche or category or industry,
                                             subject=subject)
            print(f"     Node: {node_path.name}")
            created.append(name)

            # Phase 5: Auto-send
            if auto:
                import scripts.outreach as out
                text         = node_path.read_text(encoding="utf-8", errors="ignore")
                meta         = out._parse_frontmatter(text)
                prospect_obj = {
                    "path":    str(node_path),
                    "slug":    node_path.stem,
                    "meta":    meta,
                    "context": out._read_section(text, "Context"),
                    "notes":   out._read_section(text, "Outreach Notes"),
                }
                out.auto_send(prospect_obj, dry_run=False)

            time.sleep(0.5)

        browser.close()

    sent_count = len(created) if auto else 0
    print(f"\n[prospector] Done.")
    print(f"  Sent:     {sent_count}")
    print(f"  Created:  {len(created)} nodes")
    print(f"  No email: {len(no_email)}")
    print(f"  Skipped:  {len(skipped)} (already contacted or no website)")

    if not dry_run:
        source_label = {
            "maps":   "Maps",
            "dr":     f"DesignRush/{category}",
            "reddit": f"Reddit/pain",
            "hn":     "HackerNews/pain",
            "yc":     f"YC/{industry}",
            "ph":     "ProductHunt",
            "tc":     "TechCrunch Funding",
        }.get(source, source)
        tg_send(
            f"🎯 <b>Prospector [{source_label}]</b>\n\n"
            f"✅ {len(created)} {'sent' if auto else 'nodes created'}\n"
            f"❌ {len(no_email)} no email found\n"
            f"⏭ {len(skipped)} no website"
        )


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Upwork OS — Multi-Source Prospector")
    parser.add_argument("--source",   default="maps",
                        choices=["maps","dr","reddit","hn","yc","ph","tc","lj"],
                        help="Prospecting source: maps | dr | reddit | hn | yc | ph | tc | lj")
    parser.add_argument("--query",    default="", help="[maps] Search query")
    parser.add_argument("--category", default="", help=f"[dr] Category: {', '.join(DESIGNRUSH_CATEGORIES)}")
    parser.add_argument("--industry", default="", help=f"[yc] Industry: {', '.join(YC_INDUSTRIES)}")
    parser.add_argument("--limit",    type=int, default=10, help="Max prospects (default: 10)")
    parser.add_argument("--page",     type=int, default=1, help="[dr] DesignRush start page (default: 1)")
    parser.add_argument("--pages",    type=int, default=1, help="[dr] Number of pages to sweep (default: 1)")
    parser.add_argument("--niche",    default="", help="Niche tag for prospect node")
    parser.add_argument("--auto",     action="store_true", help="Auto-send emails immediately")
    parser.add_argument("--dry-run",  action="store_true", help="Preview only — nothing sent or saved")
    args = parser.parse_args()

    run_prospector(
        source   = args.source,
        query    = args.query,
        category = args.category,
        industry = args.industry,
        limit    = args.limit,
        niche    = args.niche,
        auto     = args.auto,
        dry_run  = args.dry_run,
        page     = args.page,
        pages    = args.pages,
    )


if __name__ == "__main__":
    main()
