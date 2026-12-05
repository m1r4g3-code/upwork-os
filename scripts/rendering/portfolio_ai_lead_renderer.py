"""
portfolio_ai_lead_renderer.py — AI Lead Qualification Pipeline Portfolio Piece

3 slides at 1280x720px (2x device scale = 2560x1440).

Slide 1 — Hero:       Stats left + dashboard & workflow screenshots right
Slide 2 — Pipeline:   Phase breakdown left + leads UI right
Slide 3 — Dashboard:  Full dashboard showcase with stats overlay

Usage:
  python scripts/portfolio_ai_lead_renderer.py
  python scripts/portfolio_ai_lead_renderer.py --slide 1
  python scripts/portfolio_ai_lead_renderer.py --out outputs/portfolio
"""

import argparse
import asyncio
import base64
import os
import sys
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("ERROR: playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)

ROOT       = Path(__file__).resolve().parents[2]
SHOTS      = Path("C:/Users/HomePC/Pictures/Screenshots")
DASHBOARD  = SHOTS / "Screenshot 2026-08-28 181433.png"
WORKFLOW   = SHOTS / "Screenshot 2026-08-28 181416.png"
LEADS      = SHOTS / "Screenshot 2026-08-28 181449.png"
LOGIN      = SHOTS / "Screenshot 2026-08-28 181513.png"

FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Poppins:wght@300;400;700;800;900&"
    "family=Inter:wght@300;400;500&"
    "family=JetBrains+Mono:wght@400;500;600&"
    "display=swap"
)

W, H = 1280, 720

BG          = "#080808"
LEMON       = "#E8FF3A"
WHITE       = "#F0F0F0"
DIM         = "#808080"
DIMMER      = "#1E1E1E"
BLUE        = "#3B9EFF"

CARD_SHADOW = "0 32px 80px rgba(0,0,0,0.75), 0 8px 24px rgba(0,0,0,0.45)"
CARD_BORDER = "rgba(255,255,255,0.10)"
CARD_RADIUS = "16px"


def b64(path) -> str:
    p = Path(path)
    ext = p.suffix.lower().lstrip(".")
    mime = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}.get(ext, "image/png")
    with open(p, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"


def base_style() -> str:
    return f"""
@import url('{FONTS_URL}');
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
    width: {W}px; height: {H}px;
    background: {BG};
    overflow: hidden;
    font-family: 'Inter', sans-serif;
    position: relative;
}}
.card {{
    position: absolute;
    border-radius: {CARD_RADIUS};
    border: 1px solid {CARD_BORDER};
    box-shadow: {CARD_SHADOW};
    overflow: hidden;
    transform-origin: center center;
}}
.card img {{
    width: 100%; height: 100%;
    object-fit: cover;
    display: block;
}}
.card-dark {{
    position: absolute;
    border-radius: {CARD_RADIUS};
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: {CARD_SHADOW};
    background: #111111;
    transform-origin: center center;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: {LEMON};
}}
.watermark {{
    position: absolute;
    bottom: 28px;
    right: 36px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: rgba(255,255,255,0.18);
}}
.pill {{
    display: inline-flex;
    align-items: center;
    padding: 5px 14px;
    border-radius: 100px;
    border: 1px solid rgba(255,255,255,0.14);
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: {DIM};
}}
"""


# ── Slide 1: Hero ─────────────────────────────────────────────────────────────

def slide1_html(dash_b64: str, wf_b64: str) -> str:
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
{base_style()}
.stat-block {{ display: flex; flex-direction: column; gap: 0; }}
.stat-num {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900;
    font-size: 88px;
    line-height: 0.9;
    color: {WHITE};
    letter-spacing: -0.04em;
}}
.stat-num.accent {{ color: {LEMON}; }}
.stat-label {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 10px;
    font-weight: 500;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: {DIM};
    margin-top: 6px;
    margin-bottom: 32px;
}}
.divider {{
    width: 220px;
    height: 1px;
    background: rgba(255,255,255,0.08);
    margin-bottom: 32px;
}}
.status-chip {{
    position: absolute;
    bottom: 140px;
    right: 64px;
    background: rgba(10,10,10,0.92);
    border: 1px solid rgba(232,255,58,0.25);
    border-radius: 14px;
    padding: 16px 22px;
    box-shadow: {CARD_SHADOW};
    z-index: 10;
}}
</style>
</head><body>

<!-- Left: stats -->
<div style="position:absolute; left:64px; top:60px;">
    <div class="eyebrow" style="margin-bottom:32px;">AI LEAD QUALIFICATION PIPELINE</div>

    <div class="stat-block">
        <div class="divider"></div>

        <div class="stat-num">15</div>
        <div class="stat-label">seconds, form to CRM</div>

        <div class="divider"></div>

        <div class="stat-num">20</div>
        <div class="stat-label">node n8n pipeline</div>

        <div class="divider"></div>

        <div class="stat-num accent">0</div>
        <div class="stat-label">manual steps</div>
    </div>
</div>

<!-- Bottom left text -->
<div style="position:absolute; bottom:36px; left:64px;">
    <div style="font-family:'Inter',sans-serif; font-size:13px; color:{WHITE}; font-weight:500; margin-bottom:4px;">Typeform intake. Claude AI qualification. HubSpot sync. Personalized email.</div>
    <div style="font-family:'Inter',sans-serif; font-size:12px; color:{DIM};">Live system with full audit trail in Supabase.</div>
</div>

<!-- Right: dashboard card (back) -->
<div class="card" style="width:640px; height:380px; right:-30px; top:40px; transform: rotate(2.5deg);">
    <img src="{dash_b64}">
</div>

<!-- Right: workflow card (front) -->
<div class="card" style="width:560px; height:320px; right:80px; top:280px; transform: rotate(-1.8deg); z-index:5;">
    <img src="{wf_b64}">
</div>

<!-- Status chip -->
<div class="status-chip">
    <div style="font-family:'JetBrains Mono',monospace; font-size:9px; letter-spacing:0.18em; color:{LEMON}; text-transform:uppercase; margin-bottom:6px;">STATUS</div>
    <div style="font-family:'Poppins',sans-serif; font-weight:700; font-size:16px; color:{WHITE}; margin-bottom:4px;">Live &amp; processing</div>
    <div style="font-family:'Inter',sans-serif; font-size:11px; color:{DIM};">Avg 14.9s · AI fallback 20% · Supabase audit log</div>
</div>

<div class="watermark">HEPHZIBAH &nbsp; 2026</div>
</body></html>"""


# ── Slide 2: Pipeline Architecture ────────────────────────────────────────────

def slide2_html(leads_b64: str) -> str:
    phases = [
        ("01", "Lead Intake", "Typeform webhook. HMAC signature verified. Payload normalized."),
        ("02", "AI Qualification", "Claude tool_use returns structured JSON: score, tier, reasoning, urgency."),
        ("03", "Composite Score", "AI score 60% + email domain 15% + budget signal 15% + timing 10%."),
        ("04", "CRM Sync", "HubSpot contact upserted. Hot leads Slack-alerted immediately."),
        ("05", "Email + Audit", "Tier-based routing. Claude-written reply via Resend. Full log to Supabase."),
    ]
    phase_rows = ""
    for num, title, desc in phases:
        phase_rows += f"""
        <div style="display:flex; align-items:flex-start; gap:14px; padding:10px 0; border-bottom:1px solid rgba(255,255,255,0.05);">
            <div style="min-width:28px; height:28px; border-radius:6px; background:{LEMON}; display:flex; align-items:center; justify-content:center;">
                <span style="font-family:'JetBrains Mono',monospace; font-size:9px; font-weight:700; color:#000; letter-spacing:0.05em;">{num}</span>
            </div>
            <div>
                <div style="font-family:'Poppins',sans-serif; font-weight:700; font-size:13px; color:{WHITE}; margin-bottom:2px;">{title}</div>
                <div style="font-family:'Inter',sans-serif; font-size:10px; color:{DIM}; line-height:1.5;">{desc}</div>
            </div>
        </div>"""

    pills = ["N8N", "CLAUDE AI", "HUBSPOT", "SUPABASE", "NEXT.JS", "RESEND"]
    pill_html = " ".join(f'<div class="pill">{p}</div>' for p in pills)

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
{base_style()}
</style>
</head><body>

<!-- Left: headline -->
<div style="position:absolute; left:64px; top:64px; width:420px;">
    <div class="eyebrow" style="margin-bottom:24px;">PIPELINE ARCHITECTURE</div>
    <div style="font-family:'Poppins',sans-serif; font-weight:900; font-size:62px; color:{WHITE}; line-height:0.95; letter-spacing:-0.04em; margin-bottom:20px;">Five<br>systems.<br>One flow.</div>
    <div style="font-family:'Inter',sans-serif; font-size:12px; color:{DIM}; line-height:1.7; margin-bottom:28px;">Built and tested. Form submission through<br>HubSpot sync, email delivery, and audit log.<br>Zero manual steps in the critical path.</div>
    <div style="display:flex; flex-wrap:wrap; gap:8px;">{pill_html}</div>
</div>

<!-- Right: phase card (back - leads screenshot) -->
<div class="card" style="width:560px; height:360px; right:-20px; top:30px; transform: rotate(2deg);">
    <img src="{leads_b64}">
</div>

<!-- Right: phase breakdown card (front) -->
<div class="card-dark" style="width:500px; right:40px; top:160px; padding:20px 24px; z-index:5;">
    <div style="font-family:'JetBrains Mono',monospace; font-size:9px; letter-spacing:0.2em; color:{LEMON}; text-transform:uppercase; margin-bottom:8px;">PIPELINE PHASES</div>
    {phase_rows}
</div>

<div class="watermark">HEPHZIBAH &nbsp; 2026</div>
</body></html>"""


# ── Slide 3: Dashboard ────────────────────────────────────────────────────────

def slide3_html(dash_b64: str, leads_b64: str) -> str:
    tiers = [
        (LEMON, "Hot", "Instant Slack alert + personalized Claude email"),
        ("#3B9EFF", "Warm", "Personalized follow-up sequence"),
        ("#A78BFA", "Nurture", "Generic email + CRM tag for drip"),
        (DIM, "Disqualified", "Polite Claude-written decline"),
    ]
    tier_rows = ""
    for color, label, desc in tiers:
        tier_rows += f"""
        <div style="display:flex; align-items:center; gap:12px; padding:9px 0; border-bottom:1px solid rgba(255,255,255,0.04);">
            <div style="width:8px; height:8px; border-radius:50%; background:{color}; flex-shrink:0;"></div>
            <div style="font-family:'Poppins',sans-serif; font-weight:600; font-size:12px; color:{WHITE}; min-width:90px;">{label}</div>
            <div style="font-family:'Inter',sans-serif; font-size:10px; color:{DIM}; line-height:1.4;">{desc}</div>
        </div>"""

    stats = [
        ("5", "Total Leads"),
        ("14.9s", "Avg Processing"),
        ("20%", "AI Fallback Rate"),
    ]
    stat_cols = ""
    for val, label in stats:
        stat_cols += f"""
        <div style="text-align:center; padding:0 18px; border-right:1px solid rgba(255,255,255,0.07);">
            <div style="font-family:'Poppins',sans-serif; font-weight:800; font-size:22px; color:{LEMON}; letter-spacing:-0.02em;">{val}</div>
            <div style="font-family:'JetBrains Mono',monospace; font-size:9px; letter-spacing:0.14em; color:{DIM}; text-transform:uppercase; margin-top:3px;">{label}</div>
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
{base_style()}
</style>
</head><body>

<!-- Left panel -->
<div style="position:absolute; left:64px; top:64px; width:400px;">
    <div class="eyebrow" style="margin-bottom:20px;">CLIENT DASHBOARD</div>
    <div style="font-family:'Poppins',sans-serif; font-weight:900; font-size:50px; color:{WHITE}; line-height:1; letter-spacing:-0.04em; margin-bottom:16px;">Live view.<br>Every lead,<br>every decision.</div>
    <div style="font-family:'Inter',sans-serif; font-size:12px; color:{DIM}; line-height:1.7; margin-bottom:28px;">Next.js dashboard. Magic link auth via Supabase.<br>Each tenant sees only their own leads,<br>filterable by tier in real time.</div>

    <!-- Tier breakdown -->
    <div class="card-dark" style="position:relative; width:380px; padding:16px 20px;">
        <div style="font-family:'JetBrains Mono',monospace; font-size:9px; letter-spacing:0.18em; color:{LEMON}; text-transform:uppercase; margin-bottom:8px;">ROUTING TIERS</div>
        {tier_rows}
    </div>
</div>

<!-- Stats bar -->
<div style="position:absolute; bottom:36px; left:64px; display:flex; align-items:center; background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.07); border-radius:12px; overflow:hidden;">
    {stat_cols}
    <div style="padding:0 18px;">
        <div style="font-family:'Poppins',sans-serif; font-weight:800; font-size:22px; color:{WHITE}; letter-spacing:-0.02em;">✓</div>
        <div style="font-family:'JetBrains Mono',monospace; font-size:9px; letter-spacing:0.14em; color:{DIM}; text-transform:uppercase; margin-top:3px;">Tested Live</div>
    </div>
</div>

<!-- Right: dashboard screenshot (back) -->
<div class="card" style="width:640px; height:400px; right:-30px; top:20px; transform: rotate(1.5deg);">
    <img src="{dash_b64}">
</div>

<!-- Right: leads screenshot (front, lower) -->
<div class="card" style="width:520px; height:300px; right:60px; top:350px; transform: rotate(-2deg); z-index:5;">
    <img src="{leads_b64}">
</div>

<div class="watermark">HEPHZIBAH &nbsp; 2026</div>
</body></html>"""


# ── Render ─────────────────────────────────────────────────────────────────────

async def render_slide(html: str, slide_num: int, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / f"_tmp_ai_lead_{slide_num}.html"
    out = out_dir / f"ai-lead-slide-{slide_num}.png"

    tmp.write_text(html, encoding="utf-8")
    uri = f"file:///{tmp.resolve().as_posix()}"

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(
            viewport={"width": W, "height": H},
            device_scale_factor=2,
        )
        await page.goto(uri, wait_until="networkidle", timeout=20000)
        await page.screenshot(path=str(out), full_page=False)
        await browser.close()

    tmp.unlink(missing_ok=True)
    print(f"  slide {slide_num} -> {out}")
    return out


async def main(slides_to_render: list[int], out_dir: Path):
    print("Loading images...")
    dash_b64 = b64(DASHBOARD)
    wf_b64   = b64(WORKFLOW)
    leads_b64 = b64(LEADS)

    slide_fns = {
        1: lambda: slide1_html(dash_b64, wf_b64),
        2: lambda: slide2_html(leads_b64),
        3: lambda: slide3_html(dash_b64, leads_b64),
    }

    print(f"Rendering {len(slides_to_render)} slide(s) -> {out_dir}")
    for n in slides_to_render:
        html = slide_fns[n]()
        await render_slide(html, n, out_dir)

    print("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Lead Qualification Pipeline portfolio renderer")
    parser.add_argument("--slide", type=int, choices=[1, 2, 3], help="Render single slide only")
    parser.add_argument("--out", type=str, default="outputs/portfolio", help="Output directory")
    args = parser.parse_args()

    slides = [args.slide] if args.slide else [1, 2, 3]
    out_dir = ROOT / args.out

    asyncio.run(main(slides, out_dir))
