#!/usr/bin/env python3
"""
Regional Sports Group — Multi-Brand AI Content Demo
One event input. Five distinct brand voices. Generated simultaneously by Claude.
"""

import os
import subprocess
import anthropic
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

OUTPUT_DIR = Path("outputs/assets/regional-sports-demo")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

BRANDS = [
    {
        "id": "regional_sports",
        "name": "Regional Sports",
        "handle": "@regionalsports",
        "followers": "21.5K",
        "color": "#2563EB",
        "bg": "#EFF6FF",
        "system": """You are the Instagram content manager for Regional Sports, Abu Dhabi's premier multi-sport hub established in 2013.

Voice: Authoritative, community-building, premium. The established institution of UAE youth sports.
Audience: UAE sports parents, corporate partners (ADCB, Kelme), Abu Dhabi sports community, international scouts.
Tone: Institutional pride. You represent something that has been here for over a decade. Celebrate like a landmark, not a startup. Reference Abu Dhabi identity naturally. Never use hollow phrases.
Format: Bold 4-6 word opener. 2-3 short paragraphs. Ends with a community rallying line."""
    },
    {
        "id": "regional_fc",
        "name": "Regional Football Club",
        "handle": "@regionalfootballclub",
        "followers": "10.8K",
        "color": "#DC2626",
        "bg": "#FEF2F2",
        "system": """You are the Instagram content manager for Regional Football Club, UAE.

Voice: Match culture. Passionate, competitive, fan-first. Pure football energy.
Audience: Football fans, players, families, UAE football community.
Tone: Match-day adrenaline. Results-driven. Punchy sentences. Celebrate wins hard, show real character after challenges. Football comes first in every sentence.
Format: 3-5 word punchy opener. Short sharp blocks. Ends on a result, a rallying call, or next match energy."""
    },
    {
        "id": "wolves_academy",
        "name": "Wolves Academy",
        "handle": "@wolvesacademyae",
        "followers": "5.9K",
        "color": "#7C3AED",
        "bg": "#F5F3FF",
        "system": """You are the Instagram content manager for Wolves Football Academy UAE, a development academy for players aged 4-25. The academy has a signed partnership with AD Alcorcon in Spain's professional leagues, giving elite players a direct pathway to European football.

Voice: Player development. Aspirational. Every post speaks to who a young player can become.
Audience: Parents of players aged 4-18, the players themselves, scouts, youth coaches.
Tone: Warm, encouraging, developmental. Parents need confidence their child is in expert hands. Players need to feel they are on a real path to something. Reference the Spanish professional pathway when it fits naturally.
Format: Opens with the player's journey, not the club. Specific developmental detail. Ends with a trial or registration invitation."""
    },
    {
        "id": "al_maha",
        "name": "Al Maha",
        "handle": "@almaha.ae",
        "followers": "Launching",
        "color": "#059669",
        "bg": "#ECFDF5",
        "system": """You are the Instagram content manager for Al Maha, a premium UAE sports wellness brand under Regional Sports Group.

Al Maha means Arabian Oryx in Arabic. The oryx is the UAE national symbol: grace, resilience, and belonging to this land.
Voice: Calm, elegant, culturally grounded. Premium wellness with UAE identity woven in naturally.
Audience: UAE women, families, UAE professionals who want wellness with cultural pride.
Tone: Not loud. Not corporate. Not promotional. Opens with a feeling or image. Occasionally uses an Arabic word or phrase with an English translation in brackets. Never tries too hard.
Format: 2 short paragraphs. Gentle inviting close. Never sounds like an ad."""
    },
    {
        "id": "fitfam",
        "name": "Fitfam UAE",
        "handle": "@fitfam.ae",
        "followers": "Launching",
        "color": "#D97706",
        "bg": "#FFFBEB",
        "system": """You are the Instagram content manager for Fitfam UAE, a fitness and active lifestyle community brand under Regional Sports Group.

Voice: Community-first fitness. High energy. Inclusive. For people who show up when it matters.
Audience: UAE gym-goers, runners, fitness beginners and enthusiasts across Dubai and Abu Dhabi.
Tone: Motivational without being preachy. Real talk. Celebrates effort as much as results. Never use overused fitness clichés. Keep it human.
Format: High-energy 4-6 word opener. 2-3 tight lines. Ends with a community challenge, a question, or a call to show up."""
    },
]

DEMO_TOPIC = """Event: Zayed Sports Tournament 2025 — Under-12 category
Result: Regional Sports Group placed 2nd, competing alongside Real Madrid Academy and Al Wahda FC
Highlight: 2 Wolves Academy players were individually selected for the UAE national youth shortlist after their performance in the tournament
Context: The Zayed Sports Tournament is one of the UAE's most prestigious youth football competitions, held in Abu Dhabi"""


def generate_for_brand(brand, topic, client):
    prompt = f"""Generate Instagram content for this event:

{topic}

Respond in exactly this format. No extra text:

CAPTION:
[Full Instagram caption, 100-160 words, in your brand voice]

REEL CONCEPT:
[1 sentence describing the Instagram Reel visually. Start with a verb.]

HASHTAGS:
#tag1 #tag2 #tag3 #tag4 #tag5

BEST TIME:
[Day and time window, UAE audience]"""

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=700,
        system=brand["system"],
        messages=[{"role": "user", "content": prompt}]
    )
    return brand["id"], response.content[0].text


def parse_output(raw):
    sections = {"caption": "", "reel": "", "hashtags": "", "time": ""}
    current = None
    for line in raw.strip().split("\n"):
        l = line.strip()
        if l.startswith("CAPTION:"):
            current = "caption"
            rest = l[8:].strip()
            if rest:
                sections["caption"] = rest
        elif l.startswith("REEL CONCEPT:"):
            current = "reel"
            rest = l[13:].strip()
            if rest:
                sections["reel"] = rest
        elif l.startswith("HASHTAGS:"):
            current = "hashtags"
            rest = l[9:].strip()
            if rest:
                sections["hashtags"] = rest
        elif l.startswith("BEST TIME:"):
            current = "time"
            rest = l[10:].strip()
            if rest:
                sections["time"] = rest
        elif current and l:
            sections[current] = (sections[current] + " " + l).strip()
    return sections


def build_card(brand, data):
    caption = data.get("caption", "").replace("\n", "<br>")
    reel = data.get("reel", "")
    hashtags = data.get("hashtags", "")
    best_time = data.get("time", "")

    hashtag_html = " ".join(
        f'<span class="tag" style="color:{brand["color"]}">{h}</span>'
        for h in hashtags.split() if h.startswith("#")
    )

    return f"""<div class="card" style="border-top:4px solid {brand['color']};background:{brand['bg']}">
  <div class="brand-header">
    <div class="handle" style="color:{brand['color']}">{brand['handle']}</div>
    <div class="followers">{brand['followers']}</div>
  </div>
  <div class="label">Caption</div>
  <div class="caption">{caption}</div>
  <div class="label mt">Reel Concept</div>
  <div class="reel">{reel}</div>
  <div class="label mt">Hashtags</div>
  <div class="hashtags">{hashtag_html}</div>
  <div class="meta">Best time to post: {best_time}</div>
</div>"""


def build_html(results_by_id, brands):
    cards = "\n".join(build_card(b, results_by_id.get(b["id"], {})) for b in brands)
    topic_display = DEMO_TOPIC.strip().replace("\n", " &nbsp;/&nbsp; ")
    date_str = datetime.now().strftime("%d %b %Y")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Regional Sports Group — AI Content Demo</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0D0D0D;color:#111;min-height:100vh}}
.header{{background:#111;color:#fff;padding:28px 40px;border-bottom:1px solid #222}}
.header h1{{font-size:20px;font-weight:700;letter-spacing:-0.3px}}
.header h1 em{{color:#3B82F6;font-style:normal}}
.header .sub{{font-size:12px;color:#555;margin-top:5px}}
.topic{{margin:20px 40px;padding:14px 18px;background:#1A1A1A;border:1px solid #2A2A2A;border-radius:8px}}
.topic .tlabel{{font-size:9px;font-weight:700;letter-spacing:1.5px;color:#555;text-transform:uppercase;margin-bottom:5px}}
.topic .ttext{{font-size:12px;color:#aaa;line-height:1.6}}
.grid{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;padding:20px 40px 40px}}
.card{{border-radius:10px;padding:18px;display:flex;flex-direction:column}}
.brand-header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}}
.handle{{font-size:13px;font-weight:700}}
.followers{{font-size:10px;color:#888}}
.label{{font-size:9px;font-weight:700;letter-spacing:1.5px;color:#999;text-transform:uppercase}}
.mt{{margin-top:13px}}
.caption{{font-size:12px;line-height:1.65;color:#222;margin-top:5px}}
.reel{{font-size:12px;color:#555;font-style:italic;line-height:1.5;margin-top:5px}}
.hashtags{{font-size:11px;line-height:1.9;margin-top:5px}}
.tag{{font-weight:600}}
.meta{{font-size:10px;color:#999;margin-top:12px;padding-top:10px;border-top:1px solid rgba(0,0,0,0.08)}}
.footer{{text-align:center;padding:20px;color:#333;font-size:10px;letter-spacing:1px;border-top:1px solid #1A1A1A}}
</style>
</head>
<body>
<div class="header">
  <h1>Regional Sports Group &nbsp;/&nbsp; <em>AI Content System Demo</em></h1>
  <div class="sub">One event. Five brand voices. Generated simultaneously by Claude. Built by Hephzibah.</div>
</div>
<div class="topic">
  <div class="tlabel">Input: Event</div>
  <div class="ttext">{topic_display}</div>
</div>
<div class="grid">{cards}</div>
<div class="footer">HEPHZIBAH &nbsp;&middot;&nbsp; {date_str}</div>
</body>
</html>"""


def main():
    print("\n  Regional Sports Group - AI Content Demo")
    print("  " + "-" * 40)
    print("  Generating 5 brand voices in parallel...\n")

    client = anthropic.Anthropic()
    results = {}

    with ThreadPoolExecutor(max_workers=5) as ex:
        futures = {ex.submit(generate_for_brand, b, DEMO_TOPIC, client): b for b in BRANDS}
        for fut in as_completed(futures):
            brand = futures[fut]
            try:
                brand_id, raw = fut.result()
                results[brand_id] = parse_output(raw)
                print(f"  OK  {brand['handle']}")
            except Exception as e:
                print(f"  ERR {brand['handle']}: {e}")
                results[brand["id"]] = {
                    "caption": f"Error: {e}", "reel": "", "hashtags": "", "time": ""
                }

    html = build_html(results, BRANDS)
    out = OUTPUT_DIR / "demo.html"
    out.write_text(html, encoding="utf-8")

    print(f"\n  Saved: {out}")
    print("  Opening browser...\n")
    subprocess.run(["start", str(out.resolve())], shell=True)


if __name__ == "__main__":
    main()
