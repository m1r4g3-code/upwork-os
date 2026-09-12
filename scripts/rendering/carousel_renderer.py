"""
carousel_renderer.py -- LinkedIn Carousel Renderer (Apple Dark brand system)

Usage:
  python scripts/carousel_renderer.py sources/carousels/YYYY-MM-DD-slug.json
  python scripts/carousel_renderer.py sources/carousels/YYYY-MM-DD-slug.json --out outputs/assets/my-dir

Output:
  outputs/assets/YYYY-MM-DD-slug/slide-01.png ... slide-0N.png
  outputs/assets/YYYY-MM-DD-slug/YYYY-MM-DD-slug.pdf

JSON schema (sources/carousels/):
{
  "slug": "manual-tasks-audit",
  "date": "2026-08-20",
  "slides": [
    {
      "slide_num": 1,
      "total": 6,
      "type": "hook|data|framework|list|steps|cta|workflow",
      "label": "optional label text",
      "accent_value": "11",
      "accent_unit": "hrs / week",
      "accent_size": 72,
      "headline": "Your team isn't slow.",
      "body": "Subtext line here.",
      "items": [],
      "footnote": "",
      "cta_line": "",
      "image": "outputs/assets/email-success.png"  // workflow slides only
    }
  ]
}

Slide types:
  hook      -- big accent number + headline + body
  data      -- same as hook, typically for cost/stat slides
  framework -- headline + checklist items with check/cross icons
  list      -- headline + bulleted list
  steps     -- optional accent value + headline + numbered steps
  cta       -- big headline + body + optional cta_line + brand mark
  workflow  -- split layout: text left + image panel right (image optional)
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("ERROR: playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("ERROR: Pillow not installed. Run: pip install Pillow")
    sys.exit(1)

# ── Brand tokens (LinkedIn Apple Dark) ──────────────────────────────────────
CANVAS   = "#141414"
SURFACE  = "#1C1C1E"
SURF2    = "#2C2C2E"
TEXT     = "#F5F5F7"
TEXT_SEC = "#98989D"
ACCENT   = "#0A84FF"
MONO_DIM = "#48484A"
BORDER   = "rgba(255,255,255,0.07)"

GOOGLE_FONTS = "https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800&family=Inter:wght@400;500&family=JetBrains+Mono:wght@400;500&display=swap"

BORDER_RADIUS = "24px"

# Apple-grade shadow — symmetric, fits within card margin, visible on all sides
DROP_SHADOW = (
    "0 0 0 1px rgba(255,255,255,0.07),"   # subtle inner edge ring
    "0 4px 24px rgba(0,0,0,0.92),"
    "0 8px 48px rgba(0,0,0,0.78),"
    "0 2px 8px  rgba(0,0,0,0.60)"
)


def build_slide_html(slide: dict) -> str:
    stype        = slide.get("type", "hook")
    slide_num    = slide.get("slide_num", 1)
    total        = slide.get("total", 6)
    label        = slide.get("label", "")
    accent_val   = slide.get("accent_value", "")
    accent_unit  = slide.get("accent_unit", "")
    accent_size  = slide.get("accent_size", 72)
    headline     = slide.get("headline", "")
    body         = slide.get("body", "")
    items        = slide.get("items", [])
    footnote     = slide.get("footnote", "")
    cta_line     = slide.get("cta_line", "")
    slide_accent = slide.get("accent_color", ACCENT)  # per-slide brand color

    # resolve image path to absolute file:/// URL (workflow slides)
    img_raw  = slide.get("image", "")
    img_url  = ""
    if img_raw:
        img_abs = os.path.abspath(img_raw).replace("\\", "/")
        img_url = f"file:///{img_abs}"

    # resolve logo path (list/tool slides)
    logo_raw = slide.get("logo", "")
    logo_url = ""
    if logo_raw:
        logo_abs = os.path.abspath(logo_raw).replace("\\", "/")
        logo_url = f"file:///{logo_abs}"

    # stat_context (stat type and workflow type)
    stat_ctx  = slide.get("stat_context", "")

    # ── Content blocks ─────────────────────────────────────────────────────
    def accent_block(size=None):
        if not accent_val:
            return ""
        fs = size or accent_size
        return f"""<div class="accent-block">
          <span class="accent-val" style="font-size:{fs}px;color:{slide_accent}">{accent_val}</span>
          {"<span class='accent-unit'>" + accent_unit + "</span>" if accent_unit else ""}
        </div>"""

    def items_html():
        out = ""
        for item in items:
            if isinstance(item, str):
                title = item
                sub   = ""
                check = None
            else:
                title = item.get("title", "")
                sub   = item.get("sub", "")
                check = item.get("check", None)

            if stype == "framework":
                icon_color = slide_accent if check else TEXT_SEC
                icon = "&#10003;" if check else "&#9675;"
                out += f"""<div class="list-item">
                  <span class="list-icon" style="color:{icon_color}">{icon}</span>
                  <div>
                    <div class="list-title">{title}</div>
                    {"<div class='list-sub'>" + sub + "</div>" if sub else ""}
                  </div>
                </div>"""
            elif stype == "steps":
                idx = items.index(item) + 1 if isinstance(item, str) else item.get("num", items.index(item) + 1)
                out += f"""<div class="list-item">
                  <span class="step-num">{idx:02d}</span>
                  <div>
                    <div class="list-title">{title}</div>
                    {"<div class='list-sub'>" + sub + "</div>" if sub else ""}
                  </div>
                </div>"""
            else:
                out += f"""<div class="list-item">
                  <span class="list-icon" style="color:{slide_accent}">&#8250;</span>
                  <div>
                    <div class="list-title">{title}</div>
                    {"<div class='list-sub'>" + sub + "</div>" if sub else ""}
                  </div>
                </div>"""
        return out

    # ── Workflow slide (with optional image panel) ──────────────────────────
    if stype == "workflow":
        trigger   = slide.get("trigger", "")
        steps     = slide.get("steps", [])
        steps_html = "".join(
            f'<div class="list-item">'
            f'<span class="list-icon" style="color:{slide_accent}">&#8250;</span>'
            f'<div class="list-title">{s if isinstance(s, str) else s.get("title","")}</div>'
            f'</div>'
            for s in steps
        )

        img_panel = ""
        if img_url:
            img_panel = f"""
            <div class="wf-img-strip" style="background-image: url('{img_url}')">
              <div class="wf-img-overlay"></div>
            </div>
            """

        content = f"""
        <div class="wf-stack">
          <div class="wf-top-content">
            <h1 class="headline wf-hl">{headline}</h1>
            {"<p class='trigger-line'>" + trigger + "</p>" if trigger else ""}
            <div class="stat-row">
              <span class="accent-val" style="font-size:{accent_size}px;color:{slide_accent}">{accent_val}</span>
              {"<span class='stat-ctx'>" + stat_ctx + "</span>" if stat_ctx else ""}
            </div>
            <div class="list-block">{steps_html}</div>
            {"<p class='footnote'>" + footnote + "</p>" if footnote else ""}
          </div>
          {img_panel}
        </div>
        """

    elif stype in ("hook", "data"):
        content = f"""
        {accent_block()}
        <h1 class="headline">{headline}</h1>
        {"<p class='body-text'>" + body + "</p>" if body else ""}
        """
    elif stype == "stat":
        content = f"""
        <div class="stat-row">
          <span class="accent-val" style="font-size:{accent_size}px;color:{slide_accent}">{accent_val}</span>
          {"<span class='stat-unit'>" + accent_unit + "</span>" if accent_unit else ""}
        </div>
        {"<p class='stat-context-line'>" + stat_ctx + "</p>" if stat_ctx else ""}
        <h1 class="headline">{headline}</h1>
        {"<p class='body-text'>" + body + "</p>" if body else ""}
        """
    elif stype == "framework":
        checks = slide.get("checks", [])
        if checks:
            checks_html = "".join(
                f"""<div class="check-row">
                  <span class="check-q">{q}</span>
                  <span class="check-a" style="color:{slide_accent}">{a}</span>
                </div>"""
                for q, a in checks
            )
            content = f"""
            <h1 class="headline">{headline}</h1>
            <div class="checks-block">{checks_html}</div>
            {"<p class='body-text' style='margin-top:14px'>" + body + "</p>" if body else ""}
            {"<p class='footnote'>" + footnote + "</p>" if footnote else ""}
            """
        else:
            content = f"""
            <h1 class="headline">{headline}</h1>
            <div class="list-block">{items_html()}</div>
            {"<p class='footnote'>" + footnote + "</p>" if footnote else ""}
            """
    elif stype == "list":
        logo_img = f'<img class="tool-logo" src="{logo_url}" alt="">' if logo_url else ""
        content = f"""
        {logo_img}
        <h1 class="headline">{headline}</h1>
        <div class="list-block">{items_html()}</div>
        {"<p class='body-text' style='margin-top:10px'>" + body + "</p>" if body else ""}
        {"<p class='footnote'>" + footnote + "</p>" if footnote else ""}
        """
    elif stype == "steps":
        content = f"""
        {accent_block(size=52) if accent_val else ""}
        <h1 class="headline">{headline}</h1>
        <div class="list-block">{items_html()}</div>
        {"<p class='footnote'>" + footnote + "</p>" if footnote else ""}
        """
    elif stype == "cta":
        content = f"""
        <h1 class="headline cta-hl">{headline}</h1>
        {"<p class='body-text'>" + body + "</p>" if body else ""}
        {"<p class='cta-line'>" + cta_line + "</p>" if cta_line else ""}
        <div class="brand-cta">HEPHZIBAH</div>
        """
    else:
        content = f"<h1 class='headline'>{headline}</h1><p class='body-text'>{body}</p>"

    label_html = (
        f'<div class="slide-label">{label}</div>'
        if label
        else '<div class="label-spacer"></div>'
    )

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<link href="{GOOGLE_FONTS}" rel="stylesheet">
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 540px; height: 540px;
  background: #000000;
  overflow: hidden;
  font-family: 'Inter', sans-serif;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.slide {{
  width: 472px; height: 472px;
  padding: 28px 32px 18px;
  display: flex;
  flex-direction: column;
  background: {CANVAS};
  border-radius: {BORDER_RADIUS};
  box-shadow: {DROP_SHADOW};
  overflow: hidden;
  position: relative;
}}
.top {{
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0;
}}
.slide-label {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 9px;
  font-weight: 500;
  letter-spacing: 0.28em;
  text-transform: uppercase;
  color: {slide_accent};
  margin-bottom: 18px;
  flex-shrink: 0;
}}
.label-spacer {{ height: 27px; flex-shrink: 0; }}
.accent-block {{
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 14px;
  flex-shrink: 0;
}}
.accent-val {{
  font-family: 'Poppins', sans-serif;
  font-weight: 800;
  line-height: 1;
  color: {slide_accent};
  letter-spacing: -0.03em;
}}
.accent-unit {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 400;
  color: {TEXT_SEC};
  letter-spacing: 0.08em;
  line-height: 1;
  padding-bottom: 6px;
}}
.headline {{
  font-family: 'Poppins', sans-serif;
  font-weight: 700;
  font-size: 22px;
  line-height: 1.3;
  color: {TEXT};
  letter-spacing: -0.01em;
  margin-bottom: 14px;
}}
.cta-hl {{
  font-size: 28px;
  line-height: 1.2;
  margin-bottom: 14px;
}}
.body-text {{
  font-family: 'Inter', sans-serif;
  font-weight: 400;
  font-size: 13px;
  line-height: 1.68;
  color: {TEXT_SEC};
}}
.list-block {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 2px;
}}
.list-item {{
  display: flex;
  align-items: flex-start;
  gap: 10px;
}}
.list-icon {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 14px;
  font-weight: 500;
  line-height: 1.5;
  flex-shrink: 0;
  width: 18px;
  text-align: center;
}}
.step-num {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 10px;
  font-weight: 500;
  color: {ACCENT};
  letter-spacing: 0.06em;
  line-height: 1.65;
  flex-shrink: 0;
  width: 24px;
}}
.list-title {{
  font-family: 'Inter', sans-serif;
  font-size: 12.5px;
  font-weight: 500;
  color: {TEXT};
  line-height: 1.5;
}}
.list-sub {{
  font-family: 'Inter', sans-serif;
  font-size: 11px;
  font-weight: 400;
  color: {TEXT_SEC};
  line-height: 1.5;
  margin-top: 2px;
}}
.footnote {{
  font-family: 'Inter', sans-serif;
  font-size: 11px;
  color: {TEXT_SEC};
  line-height: 1.55;
  margin-top: 14px;
}}
.cta-line {{
  font-family: 'Inter', sans-serif;
  font-size: 13px;
  font-weight: 500;
  color: {TEXT};
  line-height: 1.6;
  margin-top: 12px;
}}
/* Workflow slide */
.wf-hl {{
  font-size: 19px;
  margin-bottom: 5px;
}}
.trigger-line {{
  font-family: 'Inter', sans-serif;
  font-size: 10.5px;
  font-weight: 400;
  color: {TEXT_SEC};
  line-height: 1.5;
  margin-bottom: 11px;
  flex-shrink: 0;
}}
.stat-row {{
  display: flex;
  align-items: baseline;
  gap: 9px;
  margin-bottom: 9px;
  flex-shrink: 0;
}}
.stat-ctx {{
  font-family: 'Inter', sans-serif;
  font-size: 10.5px;
  font-weight: 400;
  color: {TEXT_SEC};
  line-height: 1.4;
  max-width: 180px;
}}
/* Workflow stacked layout (text top, image bottom) */
.wf-stack {{
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
  overflow: hidden;
  gap: 12px;
}}
.wf-top-content {{
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}}
.wf-img-strip {{
  flex: 1;
  min-height: 90px;
  max-height: 128px;
  background-size: cover;
  background-position: center center;
  border-radius: 12px;
  position: relative;
  overflow: hidden;
  margin: 0 -32px;
}}
.wf-img-overlay {{
  position: absolute;
  inset: 0;
  background: linear-gradient(
    to bottom,
    rgba(20,20,20,0.55) 0%,
    rgba(20,20,20,0.15) 60%,
    rgba(20,20,20,0.65) 100%
  );
}}
/* Tool logo (list/tool slides) */
.tool-logo {{
  height: 28px;
  width: auto;
  max-width: 120px;
  object-fit: contain;
  margin-bottom: 12px;
  flex-shrink: 0;
}}
/* Stat type */
.stat-unit {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 400;
  color: {TEXT_SEC};
  letter-spacing: 0.08em;
  padding-bottom: 6px;
  align-self: flex-end;
}}
.stat-context-line {{
  font-family: 'Inter', sans-serif;
  font-size: 11.5px;
  font-weight: 400;
  color: {TEXT_SEC};
  line-height: 1.55;
  margin-bottom: 14px;
  margin-top: 4px;
}}
/* Framework checks (decision table) */
.checks-block {{
  display: flex;
  flex-direction: column;
  gap: 0;
  margin-top: 6px;
}}
.check-row {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 11px 14px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
}}
.check-row:first-child {{
  border-top: 1px solid rgba(255,255,255,0.06);
}}
.check-q {{
  font-family: 'Inter', sans-serif;
  font-size: 12px;
  font-weight: 400;
  color: {TEXT_SEC};
  line-height: 1.4;
  flex: 1;
  padding-right: 12px;
}}
.check-a {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 11px;
  font-weight: 500;
  letter-spacing: 0.06em;
  flex-shrink: 0;
}}
/* CTA brand */
.brand-cta {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 8px;
  font-weight: 500;
  letter-spacing: 0.36em;
  text-transform: uppercase;
  color: {MONO_DIM};
  margin-top: auto;
  padding-top: 18px;
  flex-shrink: 0;
}}
/* Footer */
.bottom {{
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 14px;
  border-top: 1px solid {BORDER};
  margin-top: 12px;
  flex-shrink: 0;
}}
.brand-footer {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 8px;
  font-weight: 500;
  letter-spacing: 0.28em;
  text-transform: uppercase;
  color: {MONO_DIM};
}}
.counter {{
  font-family: 'JetBrains Mono', monospace;
  font-size: 9px;
  font-weight: 400;
  color: {MONO_DIM};
  letter-spacing: 0.1em;
}}
</style>
</head>
<body>
<div class="slide">
  <div class="top">
    {label_html}
    {content}
  </div>
  <div class="bottom">
    <span class="brand-footer">HEPHZIBAH</span>
    <span class="counter">{slide_num:02d} / {total:02d}</span>
  </div>
</div>
</body>
</html>"""


async def render_all_slides(slides_html: list[tuple[str, str]], tmp_dir: str) -> None:
    """Render all slides reusing one browser instance for speed."""
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        context = await browser.new_context(
            viewport={"width": 540, "height": 540},
            device_scale_factor=2
        )
        page = await context.new_page()

        for html, out_path in slides_html:
            slide_name = Path(out_path).stem
            tmp = os.path.join(tmp_dir, f"{slide_name}_tmp.html")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(html)

            abs_tmp = os.path.abspath(tmp)
            await page.goto(
                f"file:///{abs_tmp.replace(os.sep, '/')}",
                wait_until="domcontentloaded",
                timeout=15000
            )
            await page.wait_for_timeout(1200)
            await page.screenshot(path=out_path, full_page=False)

            os.remove(tmp)
            size_kb = os.path.getsize(out_path) // 1024
            print(f"[carousel] {Path(out_path).name}  ({size_kb} KB)")

        await browser.close()


def resolve_out_dir(json_path: str, out_arg: str | None) -> str:
    if out_arg:
        return out_arg
    p = Path(json_path)
    stem = p.stem  # e.g. 2026-08-20-5-workflows
    return str(Path("outputs/assets") / stem)


def main():
    parser = argparse.ArgumentParser(description="Hephzibah LinkedIn carousel renderer")
    parser.add_argument("json_file", help="Path to carousel JSON (sources/carousels/YYYY-MM-DD-slug.json)")
    parser.add_argument("--out", default=None, help="Output directory (default: outputs/assets/slug/)")
    args = parser.parse_args()

    if not os.path.exists(args.json_file):
        print(f"ERROR: JSON file not found: {args.json_file}")
        sys.exit(1)

    with open(args.json_file, encoding="utf-8") as f:
        data = json.load(f)

    slides = data.get("slides", [])
    if not slides:
        print("ERROR: No slides found in JSON.")
        sys.exit(1)

    out_dir = resolve_out_dir(args.json_file, args.out)
    os.makedirs(out_dir, exist_ok=True)

    # tmp dir for intermediate HTML files
    tmp_dir = os.path.join(os.path.dirname(args.json_file), "_tmp_carousel")
    os.makedirs(tmp_dir, exist_ok=True)

    print(f"[carousel] Rendering {len(slides)} slides to {out_dir}")

    slides_html = []
    for slide in slides:
        num = slide.get("slide_num", slides.index(slide) + 1)
        out_path = os.path.join(out_dir, f"slide-{num:02d}.png")
        html = build_slide_html(slide)
        slides_html.append((html, out_path))

    asyncio.run(render_all_slides(slides_html, tmp_dir))

    # clean up tmp dir
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass

    # ── Combine PNGs into a single PDF for LinkedIn upload ─────────────────
    png_paths = [p for _, p in slides_html]
    slug = Path(args.json_file).stem
    pdf_path = os.path.join(out_dir, f"{slug}.pdf")

    images = [Image.open(p).convert("RGB") for p in png_paths]
    images[0].save(
        pdf_path,
        save_all=True,
        append_images=images[1:],
        resolution=150
    )
    pdf_kb = os.path.getsize(pdf_path) // 1024
    print(f"[carousel] PDF: {pdf_path} ({pdf_kb} KB)")
    print(f"\n[carousel] Done. Upload {Path(pdf_path).name} to LinkedIn as a Document post.")


if __name__ == "__main__":
    main()
