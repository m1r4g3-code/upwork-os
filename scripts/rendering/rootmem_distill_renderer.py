#!/usr/bin/env python3
"""
rootmem_distill_renderer.py -- Portfolio slides for rootmem and Distill
Generates outputs/portfolio/rootmem-slide-{1,2,3}.png and distill-slide-{1,2,3}.png
Uses the Terminal Precision design system (same as portfolio_batch_renderer.py).
"""

import asyncio
import sys
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("ERROR: playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)

ROOT = Path(__file__).parent.parent.parent
OUT  = ROOT / "outputs" / "portfolio"

W, H = 1280, 720

BG    = "#080808"
LEMON = "#E8FF3A"
WHITE = "#F0F0F0"
DIM   = "#808080"
GREEN = "#4ADE80"
TERRA = "#C1714C"
BLUE  = "#60A5FA"

FONTS_URL = (
    "https://fonts.googleapis.com/css2?"
    "family=Poppins:wght@300;400;700;800;900&"
    "family=Inter:wght@300;400;500&"
    "family=JetBrains+Mono:wght@400;500;600&"
    "display=swap"
)

CARD_SHADOW = "0 32px 80px rgba(0,0,0,0.75), 0 8px 24px rgba(0,0,0,0.45)"


def base_style():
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
.brand {{
    position: absolute; bottom: 28px; right: 36px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7px; letter-spacing: 0.32em; text-transform: uppercase;
    color: rgba(255,255,255,0.10); z-index: 10;
}}
"""


async def render_slide(html: str, project: str, slide_num: int) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / f"_tmp_{project}_s{slide_num}.html"
    out = OUT / f"{project}-slide-{slide_num}.png"

    tmp.write_text(html, encoding="utf-8")
    uri = f"file:///{tmp.resolve().as_posix()}"

    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
        await page.goto(uri)
        await page.wait_for_load_state("networkidle")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(out), full_page=False)
        await browser.close()

    tmp.unlink(missing_ok=True)
    kb = out.stat().st_size // 1024
    print(f"  [{project} slide {slide_num}] -> {out.name}  ({kb} KB)")
    return out


# ── ROOTMEM SLIDES ─────────────────────────────────────────────────────────────

def rootmem_slide1():
    """Hero: big stats + semantic graph node diagram (CSS-only)."""
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}

/* Left panel */
.left {{
    position: absolute; top: 0; left: 0;
    width: 460px; height: 720px;
    padding: 52px 24px 52px 60px;
    display: flex; flex-direction: column; justify-content: space-between;
    z-index: 10;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {LEMON};
}}
.title {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 68px;
    line-height: 0.92; letter-spacing: -0.04em;
    color: {WHITE}; margin-top: 10px;
}}
.title span {{ color: {LEMON}; }}
.tagline {{
    font-family: 'Inter', sans-serif;
    font-weight: 300; font-size: 12.5px;
    color: {DIM}; line-height: 1.7; margin-top: 6px;
}}
.tagline b {{ color: {WHITE}; font-weight: 400; }}
.stats {{ display: flex; flex-direction: column; gap: 0; }}
.stat-row {{
    padding: 12px 0;
    border-top: 1px solid rgba(255,255,255,0.07);
    display: flex; align-items: baseline; gap: 12px;
}}
.stat-row:last-child {{ border-bottom: 1px solid rgba(255,255,255,0.07); }}
.num {{
    font-family: 'Poppins', sans-serif;
    font-weight: 800; font-size: 42px;
    line-height: 1; letter-spacing: -0.03em;
    color: {WHITE};
}}
.num.accent {{ color: {LEMON}; }}
.lbl {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px; font-weight: 500;
    letter-spacing: 0.20em; text-transform: uppercase;
    color: {DIM};
}}

/* Right: semantic graph (CSS-only) */
.graph-area {{
    position: absolute; left: 440px; top: 0;
    width: 840px; height: 720px;
    z-index: 1;
    overflow: hidden;
}}
.node {{
    position: absolute;
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 600;
    letter-spacing: 0.12em; text-transform: uppercase;
    text-align: center; line-height: 1.3;
}}
.node-core {{
    width: 110px; height: 110px;
    background: rgba(232,255,58,0.08);
    border: 1.5px solid rgba(232,255,58,0.35);
    box-shadow: 0 0 48px rgba(232,255,58,0.12), 0 0 120px rgba(232,255,58,0.05);
    color: {LEMON};
    left: 320px; top: 280px;
}}
.node-sm {{
    width: 76px; height: 76px;
    background: #111;
    border: 1px solid rgba(255,255,255,0.12);
    color: {DIM};
    box-shadow: 0 8px 32px rgba(0,0,0,0.6);
    font-size: 7px;
}}
.node-sm.active {{
    border-color: rgba(232,255,58,0.22);
    color: {WHITE};
    background: #141414;
}}
.edge {{
    position: absolute;
    background: rgba(255,255,255,0.07);
    transform-origin: 0 50%;
    height: 1px;
    z-index: 0;
}}
.edge.hot {{
    background: rgba(232,255,58,0.18);
}}

/* Dark gradient overlay from left */
.fade {{
    position: absolute; top: 0; left: 0;
    width: 520px; height: 100%;
    background: linear-gradient(to right, {BG} 50%, rgba(8,8,8,0) 100%);
    z-index: 5;
}}

/* Label tags on nodes */
.nodelabel {{
    position: absolute;
    font-family: 'JetBrains Mono', monospace;
    font-size: 7px; font-weight: 500;
    letter-spacing: 0.18em; text-transform: uppercase;
    color: rgba(255,255,255,0.40);
    white-space: nowrap;
}}
</style>
</head>
<body>

<!-- semantic graph nodes -->
<div class="graph-area">
    <!-- edges first -->
    <div class="edge hot" style="left:430px; top:335px; width:220px; transform:rotate(-28deg);"></div>
    <div class="edge hot" style="left:490px; top:335px; width:190px; transform:rotate(38deg);"></div>
    <div class="edge" style="left:380px; top:335px; width:180px; transform:rotate(-155deg);"></div>
    <div class="edge" style="left:430px; top:335px; width:200px; transform:rotate(120deg);"></div>
    <div class="edge" style="left:430px; top:335px; width:240px; transform:rotate(165deg);"></div>
    <div class="edge" style="left:540px; top:335px; width:160px; transform:rotate(70deg);"></div>
    <div class="edge" style="left:250px; top:180px; width:120px; transform:rotate(42deg);"></div>
    <div class="edge" style="left:610px; top:180px; width:100px; transform:rotate(100deg);"></div>

    <!-- core node -->
    <div class="node node-core">MEMORY<br>GRAPH</div>

    <!-- surrounding nodes -->
    <div class="node node-sm active" style="left:210px; top:130px;">MCP<br>TOOLS</div>
    <div class="node node-sm active" style="left:530px; top:90px;">SEMANTIC<br>GRAPH</div>
    <div class="node node-sm" style="left:610px; top:340px;">TRUST<br>SCORE</div>
    <div class="node node-sm active" style="left:530px; top:500px;">DECAY<br>ENGINE</div>
    <div class="node node-sm" style="left:200px; top:460px;">AUDIT<br>LOG</div>
    <div class="node node-sm" style="left:90px; top:300px;">POSTGRES<br>STORE</div>
    <div class="node node-sm" style="left:680px; top:200px;">HTTP<br>TRANSPORT</div>
    <div class="node node-sm" style="left:680px; top:460px;">FAKE<br>BACKEND</div>

    <span class="nodelabel" style="left:234px; top:215px;">Confidence</span>
    <span class="nodelabel" style="left:560px; top:175px;">Recency</span>
    <span class="nodelabel" style="left:620px; top:300px;">Importance</span>
</div>

<div class="fade"></div>

<div class="left">
    <div>
        <div class="eyebrow">AI Infrastructure &middot; MCP-Native &middot; Python + Postgres</div>
        <div class="title">ROOT<span>MEM</span></div>
        <div class="tagline">Persistent memory for AI coding agents.<br>
        <b>Semantic graph. Confidence decay. Tamper-evident audit.</b><br>
        Claude Code with memory. Actually permanent.</div>
    </div>
    <div class="stats">
        <div class="stat-row">
            <div class="num accent">13</div>
            <div class="lbl">MCP tools — live over the protocol</div>
        </div>
        <div class="stat-row">
            <div class="num">6</div>
            <div class="lbl">Phase 6 — hardening + packaging</div>
        </div>
        <div class="stat-row">
            <div class="num accent">0</div>
            <div class="lbl">mypy --strict suppressions</div>
        </div>
    </div>
</div>

<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


def rootmem_slide2():
    """Architecture: 5-layer stack + contract testing callout."""
    layers = [
        (LEMON,  "MCP Transport",      "13 tools. Authenticated HTTP. Per-agent identities, scopes, rate limits."),
        (WHITE,  "Semantic Graph",      "Typed nodes + relationship edges. Not keyword search — contextual recall."),
        (GREEN,  "Ranking Engine",      "Multi-factor score: recency × importance × trust × decay. Surfaces what is relevant."),
        (DIM,    "Storage Protocol",    "Typed interface — Postgres in prod, in-memory fake in tests. Same behavioural contract."),
        (TERRA,  "Audit Layer",         "Every read + write logged. Tamper-evident. Two storage-layer bugs caught pre-ship."),
    ]
    layer_html = ""
    for i, (color, title, desc) in enumerate(layers):
        layer_html += f"""
        <div style="
            display: flex; align-items: flex-start; gap: 16px;
            padding: 12px 0;
            border-top: 1px solid rgba(255,255,255,{0.04 + i*0.01});
        ">
            <div style="
                min-width: 10px; height: 10px; border-radius: 50%;
                background: {color}; margin-top: 4px; flex-shrink: 0;
                box-shadow: 0 0 10px {color}55;
            "></div>
            <div>
                <div style="font-family:'Poppins',sans-serif; font-weight:700; font-size:13px;
                    color:{WHITE}; letter-spacing:-0.01em;">{title}</div>
                <div style="font-family:'Inter',sans-serif; font-weight:300; font-size:11px;
                    color:{DIM}; margin-top:3px; line-height:1.55;">{desc}</div>
            </div>
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}
.left {{
    position: absolute; top: 0; left: 0;
    width: 560px; height: 720px;
    padding: 52px 32px 52px 60px;
    display: flex; flex-direction: column; justify-content: space-between;
    z-index: 5;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {LEMON};
}}
.title {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 40px;
    line-height: 1; letter-spacing: -0.03em;
    color: {WHITE}; margin-top: 8px;
}}

/* Right: proof callout cards */
.right {{
    position: absolute; left: 600px; top: 0;
    width: 680px; height: 720px;
    padding: 52px 40px 52px 24px;
    display: flex; flex-direction: column; gap: 16px;
    z-index: 2;
}}
.proof-card {{
    background: #111111;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 16px;
    padding: 24px 28px;
    box-shadow: 0 20px 56px rgba(0,0,0,0.65);
    flex: 1;
    display: flex; flex-direction: column; justify-content: center;
}}
.proof-card.accent {{
    border-color: rgba(232,255,58,0.15);
    background: rgba(232,255,58,0.03);
}}
.proof-label {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px; letter-spacing: 0.22em; text-transform: uppercase;
    color: {DIM}; margin-bottom: 8px;
}}
.proof-val {{
    font-family: 'Poppins', sans-serif;
    font-size: 20px; font-weight: 800;
    color: {WHITE}; letter-spacing: -0.02em; line-height: 1.15;
}}
.proof-val.lemon {{ color: {LEMON}; }}
.proof-sub {{
    font-family: 'Inter', sans-serif;
    font-size: 10.5px; font-weight: 300;
    color: {DIM}; margin-top: 8px; line-height: 1.55;
}}
.sep {{
    position: absolute; left: 580px; top: 0;
    width: 1px; height: 100%;
    background: rgba(255,255,255,0.05);
    z-index: 3;
}}
</style>
</head>
<body>

<div class="left">
    <div>
        <div class="eyebrow">System Architecture &middot; ROOTMEM</div>
        <div class="title">5-Layer<br>Memory Stack</div>
    </div>
    <div style="flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 8px 0;">
        {layer_html}
    </div>
    <div style="font-family:'JetBrains Mono',monospace; font-size:9px;
        letter-spacing:0.14em; text-transform:uppercase; color:rgba(255,255,255,0.20);">
        github.com/m1r4g3-code/rootmem
    </div>
</div>

<div class="sep"></div>

<div class="right">
    <div class="proof-card accent">
        <div class="proof-label">Contract Test Suite</div>
        <div class="proof-val lemon">2 bugs caught<br>before ship</div>
        <div class="proof-sub">REAL column silently corrupting floats. Malformed UUID crashing instead of returning not-found. Both pinned permanently by the contract suite.</div>
    </div>
    <div class="proof-card">
        <div class="proof-label">Type Safety</div>
        <div class="proof-val">mypy --strict<br>zero suppressions</div>
        <div class="proof-sub">Full src/ and tests/ tree. No type: ignore comments. No cast workarounds.</div>
    </div>
    <div class="proof-card">
        <div class="proof-label">Test Architecture</div>
        <div class="proof-val">In-memory fake +<br>real Postgres</div>
        <div class="proof-sub">Same behavioural guarantees. Unit tests run fast against the fake. Integration tests hit real Postgres. Both pass the same contract.</div>
    </div>
</div>

<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


def rootmem_slide3():
    """Proof grid: 4 cards with hard claims."""
    proofs = [
        (LEMON,  "13 MCP Tools",         "Live. Tested over the actual protocol, not mocked. Every tool has integration coverage.",         False),
        (WHITE,  "Phase 6",              "Hardening. Adapters. Evaluation. Packaging. Runs in production on this machine.",                  False),
        (GREEN,  "Semantic Graph",       "Typed nodes + edges. Recall understands relationships — not just keywords.",                      False),
        (TERRA,  "Confidence Decay",     "Memory scores drift over time. Reinforced memories recover. Modelled on how human recall works.",  True),
    ]
    positions = [
        ("430px", "60px",  "380px", "260px", "-2deg"),
        ("830px", "60px",  "380px", "260px",  "2deg"),
        ("430px", "370px", "380px", "260px",  "1.5deg"),
        ("830px", "370px", "380px", "260px", "-1.5deg"),
    ]
    cards_html = ""
    for i, (color, title, desc, is_alt) in enumerate(proofs):
        left, top, w, h, rot = positions[i]
        bg = "#0D0D0D" if is_alt else "#111111"
        border = f"rgba(193,113,76,0.22)" if is_alt else "rgba(255,255,255,0.09)"
        cards_html += f"""
        <div style="position:absolute; left:{left}; top:{top}; width:{w}; height:{h};
            background:{bg}; border:1px solid {border}; border-radius:18px;
            padding:28px; transform:rotate({rot});
            box-shadow:0 20px 56px rgba(0,0,0,0.65); z-index:2;
            display:flex; flex-direction:column; justify-content:center;">
            <div style="font-family:'JetBrains Mono',monospace; font-size:7.5px;
                letter-spacing:0.22em; text-transform:uppercase; color:{DIM}; margin-bottom:12px;">Proof</div>
            <div style="font-family:'Poppins',sans-serif; font-size:22px; font-weight:800;
                color:{color}; letter-spacing:-0.02em; line-height:1.1;">{title}</div>
            <div style="font-family:'Inter',sans-serif; font-size:10.5px; font-weight:300;
                color:{DIM}; margin-top:12px; line-height:1.6;">{desc}</div>
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}
.left {{
    position: absolute; top: 0; left: 0;
    width: 420px; height: 720px;
    padding: 52px 24px 52px 60px;
    display: flex; flex-direction: column; justify-content: center;
    z-index: 10;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {LEMON};
}}
.hero-num {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 100px;
    line-height: 0.9; letter-spacing: -0.05em;
    color: {LEMON};
}}
.hero-lbl {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; font-weight: 500;
    letter-spacing: 0.26em; text-transform: uppercase;
    color: {DIM}; margin-top: 8px;
}}
.tagline {{
    font-family: 'Inter', sans-serif;
    font-weight: 300; font-size: 12px;
    color: {DIM}; line-height: 1.75; margin-top: 16px;
}}
.tagline b {{ color: {WHITE}; font-weight: 400; }}
.sep {{
    position: absolute; left: 415px; top: 0;
    width: 1px; height: 100%;
    background: linear-gradient(to bottom, rgba(255,255,255,0) 0%, rgba(255,255,255,0.07) 30%,
        rgba(255,255,255,0.07) 70%, rgba(255,255,255,0) 100%);
    z-index: 3;
}}
</style>
</head>
<body>
<div class="left">
    <div class="eyebrow">Production Evidence &middot; ROOTMEM</div>
    <div class="hero-num">13</div>
    <div class="hero-lbl">MCP Tools &mdash; live + tested</div>
    <div class="tagline">
        <b>mypy --strict.</b> Zero suppressions.<br>
        <b>Contract suite.</b> Two bugs caught before ship.<br>
        <b>Phase 6.</b> Running in production.
    </div>
</div>
<div class="sep"></div>
{cards_html}
<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


# ── DISTILL SLIDES ─────────────────────────────────────────────────────────────

def distill_slide1():
    """Hero: pipeline flow diagram + stats."""
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}
.left {{
    position: absolute; top: 0; left: 0;
    width: 460px; height: 720px;
    padding: 52px 24px 52px 60px;
    display: flex; flex-direction: column; justify-content: space-between;
    z-index: 10;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {BLUE};
}}
.title {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 72px;
    line-height: 0.90; letter-spacing: -0.04em;
    color: {WHITE}; margin-top: 10px;
}}
.title span {{ color: {BLUE}; }}
.tagline {{
    font-family: 'Inter', sans-serif;
    font-weight: 300; font-size: 12.5px;
    color: {DIM}; line-height: 1.7; margin-top: 6px;
}}
.tagline b {{ color: {WHITE}; font-weight: 400; }}
.stats {{ display: flex; flex-direction: column; gap: 0; }}
.stat-row {{
    padding: 12px 0;
    border-top: 1px solid rgba(255,255,255,0.07);
    display: flex; align-items: baseline; gap: 12px;
}}
.stat-row:last-child {{ border-bottom: 1px solid rgba(255,255,255,0.07); }}
.num {{
    font-family: 'Poppins', sans-serif;
    font-weight: 800; font-size: 36px;
    line-height: 1; letter-spacing: -0.03em;
    color: {WHITE};
}}
.num.accent {{ color: {BLUE}; }}
.lbl {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8.5px; font-weight: 500;
    letter-spacing: 0.20em; text-transform: uppercase;
    color: {DIM};
}}

/* Right: pipeline flow */
.pipe-area {{
    position: absolute; left: 460px; top: 0;
    width: 820px; height: 720px;
    z-index: 2;
    display: flex; align-items: center; justify-content: center;
}}
.pipe-step {{
    display: flex; flex-direction: column; align-items: center; gap: 0;
}}
.pipe-box {{
    width: 130px; padding: 18px 16px;
    background: #111;
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: 14px;
    box-shadow: 0 16px 48px rgba(0,0,0,0.65);
    text-align: center;
}}
.pipe-box.accent {{
    border-color: rgba(96,165,250,0.28);
    background: rgba(96,165,250,0.04);
    box-shadow: 0 16px 48px rgba(0,0,0,0.65), 0 0 40px rgba(96,165,250,0.07);
}}
.pipe-icon {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 20px; font-weight: 600;
    color: {BLUE};
}}
.pipe-name {{
    font-family: 'Poppins', sans-serif;
    font-weight: 700; font-size: 11px;
    color: {WHITE}; margin-top: 8px; letter-spacing: -0.01em;
}}
.pipe-tool {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 7.5px; font-weight: 500;
    letter-spacing: 0.14em; text-transform: uppercase;
    color: {DIM}; margin-top: 4px;
}}
.arrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px; color: rgba(255,255,255,0.15);
    padding: 0 6px; line-height: 1;
    flex-shrink: 0; align-self: center;
    margin-bottom: 24px;
}}
.pipe-flow {{
    display: flex; align-items: center; gap: 0;
    flex-wrap: nowrap;
}}
.fade-l {{
    position: absolute; top: 0; left: 440px;
    width: 160px; height: 100%;
    background: linear-gradient(to right, {BG} 0%, rgba(8,8,8,0) 100%);
    z-index: 5;
}}
</style>
</head>
<body>

<div class="pipe-area">
    <div style="display:flex; flex-direction:column; gap:28px; align-items:center;">
        <!-- top row -->
        <div class="pipe-flow">
            <div class="pipe-step">
                <div class="pipe-box">
                    <div class="pipe-icon">URL</div>
                    <div class="pipe-name">Any URL</div>
                    <div class="pipe-tool">Input</div>
                </div>
            </div>
            <div class="arrow">&#8594;</div>
            <div class="pipe-step">
                <div class="pipe-box">
                    <div class="pipe-icon">&#9729;</div>
                    <div class="pipe-name">Playwright</div>
                    <div class="pipe-tool">Full Browser</div>
                </div>
            </div>
            <div class="arrow">&#8594;</div>
            <div class="pipe-step">
                <div class="pipe-box">
                    <div class="pipe-icon">&#9889;</div>
                    <div class="pipe-name">Redis Cache</div>
                    <div class="pipe-tool">Same URL = Free</div>
                </div>
            </div>
        </div>
        <!-- bottom row -->
        <div class="pipe-flow">
            <div class="pipe-step">
                <div class="pipe-box accent">
                    <div class="pipe-icon" style="color:{BLUE};">&#123; &#125;</div>
                    <div class="pipe-name">Schema</div>
                    <div class="pipe-tool">You define it</div>
                </div>
            </div>
            <div class="arrow">&#8594;</div>
            <div class="pipe-step">
                <div class="pipe-box accent">
                    <div class="pipe-icon" style="color:{BLUE};">&#9733;</div>
                    <div class="pipe-name">Gemini</div>
                    <div class="pipe-tool">AI Extract</div>
                </div>
            </div>
            <div class="arrow">&#8594;</div>
            <div class="pipe-step">
                <div class="pipe-box accent">
                    <div class="pipe-icon" style="color:{BLUE};">JSON</div>
                    <div class="pipe-name">Structured</div>
                    <div class="pipe-tool">Clean output</div>
                </div>
            </div>
        </div>
        <div style="font-family:'Inter',sans-serif; font-size:10px; font-weight:300;
            color:rgba(255,255,255,0.20); letter-spacing:0.04em;">
            TypeScript client &middot; FastAPI service &middot; PostgreSQL audit &middot; Docker deploy
        </div>
    </div>
</div>

<div class="fade-l"></div>

<div class="left">
    <div>
        <div class="eyebrow">AI Infrastructure &middot; REST API &middot; Full-Stack</div>
        <div class="title">DIS<span>TILL</span></div>
        <div class="tagline">URL in. Structured JSON out.<br>
        <b>Any URL. Any schema. JS-rendered pages.</b><br>
        Built because the 4th client project needed the same scraper.</div>
    </div>
    <div class="stats">
        <div class="stat-row">
            <div class="num accent">1</div>
            <div class="lbl">API call replaces every bespoke scraper</div>
        </div>
        <div class="stat-row">
            <div class="num">JS</div>
            <div class="lbl">Playwright — full browser, not raw HTTP</div>
        </div>
        <div class="stat-row">
            <div class="num accent">4</div>
            <div class="lbl">Projects it replaced before it was built</div>
        </div>
    </div>
</div>

<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


def distill_slide2():
    """Architecture: service layers + stack breakdown."""
    layers = [
        (BLUE,   "Request Layer",        "FastAPI service. TypeScript client for n8n nodes and Node.js pipelines. Same API, two SDKs."),
        (WHITE,  "Browser Fetch",        "Playwright — full Chromium execution. JavaScript, cookies, dynamic loading, pagination all handled."),
        (GREEN,  "Cache Layer",          "Redis. Same URL fetched within the TTL window costs nothing. Audit still logged on cache hits."),
        (LEMON,  "AI Extraction",        "Gemini API. You define the schema. Gemini extracts exactly that structure — no text dump parsing."),
        (DIM,    "Audit Store",          "PostgreSQL. Every extraction logged: URL, schema used, output, timestamp. Full history queryable."),
    ]
    layer_html = ""
    for i, (color, title, desc) in enumerate(layers):
        layer_html += f"""
        <div style="
            display: flex; align-items: flex-start; gap: 16px;
            padding: 12px 0;
            border-top: 1px solid rgba(255,255,255,{0.04 + i*0.01});
        ">
            <div style="
                min-width: 10px; height: 10px; border-radius: 50%;
                background: {color}; margin-top: 4px; flex-shrink: 0;
                box-shadow: 0 0 10px {color}55;
            "></div>
            <div>
                <div style="font-family:'Poppins',sans-serif; font-weight:700; font-size:13px;
                    color:{WHITE}; letter-spacing:-0.01em;">{title}</div>
                <div style="font-family:'Inter',sans-serif; font-weight:300; font-size:11px;
                    color:{DIM}; margin-top:3px; line-height:1.55;">{desc}</div>
            </div>
        </div>"""

    stack = ["TypeScript", "Python", "FastAPI", "Playwright", "Redis", "PostgreSQL", "Gemini API", "Docker"]
    tool_html = "".join(f"""<span style="font-family:'JetBrains Mono',monospace; font-size:8.5px;
        font-weight:500; letter-spacing:0.12em; text-transform:uppercase;
        color:{BLUE}; border:1px solid rgba(96,165,250,0.25);
        padding:4px 10px; border-radius:4px;">{t}</span>""" for t in stack)

    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}
.left {{
    position: absolute; top: 0; left: 0;
    width: 560px; height: 720px;
    padding: 52px 32px 52px 60px;
    display: flex; flex-direction: column; justify-content: space-between;
    z-index: 5;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {BLUE};
}}
.title {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 40px;
    line-height: 1; letter-spacing: -0.03em;
    color: {WHITE}; margin-top: 8px;
}}
.tools {{
    display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px;
}}
.sep {{
    position: absolute; left: 580px; top: 0;
    width: 1px; height: 100%;
    background: rgba(255,255,255,0.05);
    z-index: 3;
}}
.right {{
    position: absolute; left: 600px; top: 0;
    width: 680px; height: 720px;
    padding: 52px 40px 52px 24px;
    display: flex; flex-direction: column; gap: 16px;
    z-index: 2;
}}
.proof-card {{
    background: #111111;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 16px;
    padding: 24px 28px;
    box-shadow: 0 20px 56px rgba(0,0,0,0.65);
    flex: 1;
    display: flex; flex-direction: column; justify-content: center;
}}
.proof-card.accent {{
    border-color: rgba(96,165,250,0.15);
    background: rgba(96,165,250,0.03);
}}
</style>
</head>
<body>
<div class="left">
    <div>
        <div class="eyebrow">System Architecture &middot; DISTILL</div>
        <div class="title">5-Layer<br>Extraction Stack</div>
    </div>
    <div style="flex: 1; display: flex; flex-direction: column; justify-content: center; padding: 8px 0;">
        {layer_html}
    </div>
    <div class="tools">{tool_html}</div>
</div>

<div class="sep"></div>

<div class="right">
    <div class="proof-card accent">
        <div style="font-family:'JetBrains Mono',monospace; font-size:7.5px;
            letter-spacing:0.22em; text-transform:uppercase; color:{DIM}; margin-bottom:8px;">Why it exists</div>
        <div style="font-family:'Poppins',sans-serif; font-size:20px; font-weight:800;
            color:{BLUE}; letter-spacing:-0.02em; line-height:1.1;">Built on the 4th<br>repeated scraper</div>
        <div style="font-family:'Inter',sans-serif; font-size:10.5px; font-weight:300;
            color:{DIM}; margin-top:8px; line-height:1.55;">Four consecutive client projects needed web data in structured form for AI pipelines. Rebuilt the same scraping layer four times. Productized it once. Now runs as shared infrastructure.</div>
    </div>
    <div class="proof-card">
        <div style="font-family:'JetBrains Mono',monospace; font-size:7.5px;
            letter-spacing:0.22em; text-transform:uppercase; color:{DIM}; margin-bottom:8px;">Schema-driven</div>
        <div style="font-family:'Poppins',sans-serif; font-size:20px; font-weight:800;
            color:{WHITE}; letter-spacing:-0.02em; line-height:1.1;">You define the<br>output shape</div>
        <div style="font-family:'Inter',sans-serif; font-size:10.5px; font-weight:300;
            color:{DIM}; margin-top:8px; line-height:1.55;">Pass a JSON schema. Gemini extracts exactly those fields from any page. No text dump. No parsing overhead on the calling system.</div>
    </div>
    <div style="font-family:'JetBrains Mono',monospace; font-size:9px;
        letter-spacing:0.14em; text-transform:uppercase; color:rgba(255,255,255,0.20); padding:4px 0;">
        github.com/m1r4g3-code/Distill
    </div>
</div>

<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


def distill_slide3():
    """Proof grid: 4 cards."""
    proofs = [
        (BLUE,   "1 API Call",           "Replaces a bespoke scraper on every pipeline that needs web data. One endpoint, any URL, any schema.",  False),
        (WHITE,  "JS-Rendered Pages",    "Playwright runs full Chromium. Not raw HTTP. Dynamic loading, cookies, SPAs — all handled.",             False),
        (GREEN,  "Redis Cache",          "Same URL within the TTL window costs zero. Audit still fires. Speed without redundant fetches.",          False),
        (TERRA,  "4x Reuse",            "Built after solving the same scraping problem four times. Abstracted once. Used across all subsequent pipeline builds.", True),
    ]
    positions = [
        ("430px", "60px",  "380px", "260px", "-2deg"),
        ("830px", "60px",  "380px", "260px",  "2deg"),
        ("430px", "370px", "380px", "260px",  "1.5deg"),
        ("830px", "370px", "380px", "260px", "-1.5deg"),
    ]
    cards_html = ""
    for i, (color, title, desc, is_alt) in enumerate(proofs):
        left, top, w, h, rot = positions[i]
        bg = "#0D0D0D" if is_alt else "#111111"
        border = "rgba(193,113,76,0.22)" if is_alt else "rgba(255,255,255,0.09)"
        cards_html += f"""
        <div style="position:absolute; left:{left}; top:{top}; width:{w}; height:{h};
            background:{bg}; border:1px solid {border}; border-radius:18px;
            padding:28px; transform:rotate({rot});
            box-shadow:0 20px 56px rgba(0,0,0,0.65); z-index:2;
            display:flex; flex-direction:column; justify-content:center;">
            <div style="font-family:'JetBrains Mono',monospace; font-size:7.5px;
                letter-spacing:0.22em; text-transform:uppercase; color:{DIM}; margin-bottom:12px;">Proof</div>
            <div style="font-family:'Poppins',sans-serif; font-size:22px; font-weight:800;
                color:{color}; letter-spacing:-0.02em; line-height:1.1;">{title}</div>
            <div style="font-family:'Inter',sans-serif; font-size:10.5px; font-weight:300;
                color:{DIM}; margin-top:12px; line-height:1.6;">{desc}</div>
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<style>
{base_style()}
.left {{
    position: absolute; top: 0; left: 0;
    width: 420px; height: 720px;
    padding: 52px 24px 52px 60px;
    display: flex; flex-direction: column; justify-content: center;
    z-index: 10;
}}
.eyebrow {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 8px; font-weight: 500;
    letter-spacing: 0.28em; text-transform: uppercase;
    color: {BLUE};
}}
.hero-num {{
    font-family: 'Poppins', sans-serif;
    font-weight: 900; font-size: 100px;
    line-height: 0.9; letter-spacing: -0.05em;
    color: {BLUE};
}}
.hero-lbl {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px; font-weight: 500;
    letter-spacing: 0.26em; text-transform: uppercase;
    color: {DIM}; margin-top: 8px;
}}
.tagline {{
    font-family: 'Inter', sans-serif;
    font-weight: 300; font-size: 12px;
    color: {DIM}; line-height: 1.75; margin-top: 16px;
}}
.tagline b {{ color: {WHITE}; font-weight: 400; }}
.sep {{
    position: absolute; left: 415px; top: 0;
    width: 1px; height: 100%;
    background: linear-gradient(to bottom, rgba(255,255,255,0) 0%, rgba(255,255,255,0.07) 30%,
        rgba(255,255,255,0.07) 70%, rgba(255,255,255,0) 100%);
    z-index: 3;
}}
</style>
</head>
<body>
<div class="left">
    <div class="eyebrow">Production Evidence &middot; DISTILL</div>
    <div class="hero-num">4x</div>
    <div class="hero-lbl">reuse &mdash; before it was built</div>
    <div class="tagline">
        <b>1 API call</b> replaces every bespoke scraper.<br>
        <b>JS-rendered</b> pages handled by Playwright.<br>
        <b>Schema-driven</b> extraction via Gemini.
    </div>
</div>
<div class="sep"></div>
{cards_html}
<div class="brand">Hephzibah &middot; 2026</div>
</body></html>"""


# ── Entry point ────────────────────────────────────────────────────────────────

async def main():
    slides = [
        ("rootmem", 1, rootmem_slide1()),
        ("rootmem", 2, rootmem_slide2()),
        ("rootmem", 3, rootmem_slide3()),
        ("distill",  1, distill_slide1()),
        ("distill",  2, distill_slide2()),
        ("distill",  3, distill_slide3()),
    ]

    args = sys.argv[1:]
    if args:
        project_filter = args[0]
        slides = [(p, n, h) for p, n, h in slides if project_filter in p]

    print(f"Rendering {len(slides)} slides...")
    for project, slide_num, html in slides:
        await render_slide(html, project, slide_num)

    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
