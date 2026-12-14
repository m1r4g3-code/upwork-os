"""
project_post_renderer.py -- LinkedIn project carousel renderer (Hephzibah dark, 4:5)

Usage:
  python scripts/rendering/project_post_renderer.py sources/carousels/YYYY-MM-DD-slug.json
  python scripts/rendering/project_post_renderer.py sources/carousels/YYYY-MM-DD-slug.json --out outputs/assets/linkedin-series/slug

Output:
  <out>/slide-01.png ... slide-0N.png   (1080x1350)
  <out>/<slug>.pdf                      (LinkedIn document carousel)

JSON schema:
{
  "slug": "yct-engineering",
  "brand": "HEPHZIBAH",
  "slides": [
    {
      "type": "cover|shot|points|end",
      "label": "EYEBROW TEXT",
      "headline": "Text with one [[accent]] phrase",
      "body": "Optional paragraph.",
      "image": "path/to/screenshot.png",
      "crop": [left, top, right, bottom],      // optional, source pixels
      "frame_title": "text in the window bar", // optional
      "items": [["Title", "Detail"], ...],     // points slides
      "lines": ["mono line", ...],             // end slides
      "code": ["line", "# comment", ""]        // code frame in place of an image
    }
  ]
}

Lemon appears once per slide: wrap the phrase in [[double brackets]] in the headline.
"""

import argparse
import asyncio
import base64
import html
import io
import json
import re
import sys
from pathlib import Path

try:
    from playwright.async_api import async_playwright
except ImportError:
    print("ERROR: playwright not installed. Run: pip install playwright && playwright install chromium")
    sys.exit(1)

from PIL import Image

W, H = 1080, 1350

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1350px; }
body {
  background: #0A0A0A;
  color: #FAFAFA;
  font-family: 'Inter', sans-serif;
  padding: 76px 72px 60px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  position: relative;
}
body::before {
  content: "";
  position: absolute; inset: 0;
  background: radial-gradient(900px 600px at 85% -10%, rgba(255,255,255,0.055), transparent 60%);
  pointer-events: none;
}
.label {
  font-family: 'JetBrains Mono', monospace;
  font-weight: 500;
  font-size: 21px;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: #8A8A84;
}
h1 {
  font-family: 'Poppins', sans-serif;
  font-weight: 700;
  letter-spacing: -0.025em;
  line-height: 1.06;
  margin-top: 30px;
  text-wrap: balance;
}
.cover h1 { font-size: 92px; }
.shot h1, .points h1 { font-size: 60px; }
.end h1 { font-size: 84px; }
h1 .accent { color: #E8FF3A; }
.body {
  font-size: 31px;
  line-height: 1.45;
  color: #B5B5AE;
  margin-top: 26px;
  max-width: 900px;
}
.frame {
  margin-top: auto;
  border-radius: 20px;
  border: 1px solid rgba(255,255,255,0.13);
  background: #111112;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(0,0,0,0.3), 0 24px 70px rgba(0,0,0,0.65);
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.bar {
  height: 46px;
  flex: none;
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 0 20px;
  border-bottom: 1px solid rgba(255,255,255,0.08);
}
.bar i { width: 11px; height: 11px; border-radius: 50%; background: #343436; display: block; }
.bar span {
  font-family: 'JetBrains Mono', monospace;
  font-size: 16px;
  letter-spacing: 0.06em;
  color: #6E6E69;
  margin-left: 12px;
}
.frame img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: top left; min-height: 0; }
.frame.contain { background: #0B0B0C; }
.frame.contain img { object-fit: contain; object-position: center; padding: 34px; }
.code {
  flex: 1; display: flex; flex-direction: column; justify-content: center;
  padding: 44px 48px; gap: 14px;
  font-family: 'JetBrains Mono', monospace; font-size: 30px; line-height: 1.5;
}
.code div { color: #F2F2EC; white-space: pre-wrap; word-break: break-all; }
.code div.c { color: #6E6E69; }
.code div.gap { height: 22px; }
.items { margin-top: 40px; display: flex; flex-direction: column; }
.item {
  display: grid;
  grid-template-columns: 74px 1fr;
  padding: 34px 0;
  border-top: 1px solid rgba(255,255,255,0.1);
}
.item:last-child { border-bottom: 1px solid rgba(255,255,255,0.1); }
.item .n {
  font-family: 'JetBrains Mono', monospace;
  font-size: 22px;
  color: #6E6E69;
  padding-top: 10px;
}
.item .t {
  font-family: 'Poppins', sans-serif;
  font-weight: 600;
  font-size: 38px;
  line-height: 1.15;
  letter-spacing: -0.01em;
}
.item .d { font-size: 28px; line-height: 1.42; color: #A9A9A2; margin-top: 12px; }
.points .items { flex: 1; margin-top: 48px; }
.points .item { flex: 1; align-content: center; padding: 20px 0; }
.points .item .t { font-size: 44px; }
.points .item .d { font-size: 31px; margin-top: 16px; }
.points .spacer { display: none; }
.lines { margin-top: 44px; display: flex; flex-direction: column; gap: 18px; }
.lines div {
  font-family: 'JetBrains Mono', monospace;
  font-size: 26px;
  color: #C9C9C2;
  letter-spacing: 0.01em;
}
.spacer { flex: 1; }
.foot {
  flex: none;
  margin-top: 40px;
  display: flex;
  align-items: center;
  gap: 24px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 18px;
  letter-spacing: 0.24em;
  color: #5F5F5A;
}
.track { flex: 1; height: 2px; background: rgba(255,255,255,0.1); position: relative; }
.track b { position: absolute; left: 0; top: 0; bottom: 0; background: rgba(255,255,255,0.55); display: block; }
"""


def esc(text: str) -> str:
    return html.escape(text or "", quote=False)


def headline_html(text: str) -> str:
    return re.sub(r"\[\[(.+?)\]\]", r'<span class="accent">\1</span>', esc(text))


def image_data_uri(path: str, crop) -> str:
    img = Image.open(path).convert("RGB")
    if crop:
        img = img.crop(tuple(crop))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def code_html(slide: dict) -> str:
    rows = []
    for line in slide["code"]:
        if not line:
            rows.append('<div class="gap"></div>')
        elif line.startswith("#"):
            rows.append(f'<div class="c">{esc(line)}</div>')
        else:
            rows.append(f"<div>{esc(line)}</div>")
    title = esc(slide.get("frame_title", ""))
    return (f'<div class="frame" style="flex:1;margin-top:44px"><div class="bar"><i></i><i></i><i></i>'
            f'<span>{title}</span></div><div class="code">{"".join(rows)}</div></div>')


def frame_html(slide: dict, root: Path) -> str:
    if slide.get("code"):
        return code_html(slide)
    if not slide.get("image"):
        return ""
    src = image_data_uri(str(root / slide["image"]), slide.get("crop"))
    title = esc(slide.get("frame_title", ""))
    cls = "frame contain" if slide.get("fit") == "contain" else "frame"
    height = slide.get("frame_height")
    style = f' style="height:{height}px"' if height else ' style="flex:1;margin-top:44px"'
    return (f'<div class="{cls}"{style}><div class="bar"><i></i><i></i><i></i>'
            f'<span>{title}</span></div><img src="{src}"></div>')


def build_slide_html(slide: dict, num: int, total: int, brand: str, root: Path) -> str:
    stype = slide.get("type", "shot")
    parts = [f'<div class="label">{esc(slide.get("label", ""))}</div>',
             f'<h1>{headline_html(slide.get("headline", ""))}</h1>']
    if slide.get("body"):
        parts.append(f'<div class="body">{esc(slide["body"])}</div>')
    if slide.get("items"):
        rows = "".join(
            f'<div class="item"><div class="n">{i:02d}</div><div><div class="t">{esc(t)}</div>'
            f'<div class="d">{esc(d)}</div></div></div>'
            for i, (t, d) in enumerate(slide["items"], 1))
        parts.append(f'<div class="items">{rows}</div>')
    if slide.get("lines"):
        parts.append('<div class="lines">' + "".join(f"<div>{esc(l)}</div>" for l in slide["lines"]) + "</div>")
    frame = frame_html(slide, root)
    parts.append(frame if frame else '<div class="spacer"></div>')
    pct = round(num / total * 100)
    parts.append(f'<div class="foot"><span>{esc(brand)}</span><div class="track"><b style="width:{pct}%"></b></div>'
                 f'<span>{num:02d} / {total:02d}</span></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@600;700&family=Inter:wght@400;500&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body class="{stype}">{''.join(parts)}</body></html>"""


async def render(pages: list[str], out_dir: Path) -> list[Path]:
    paths = []
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": W, "height": H})
        for i, doc in enumerate(pages, 1):
            await page.set_content(doc, wait_until="networkidle")
            await page.evaluate("document.fonts.ready")
            path = out_dir / f"slide-{i:02d}.png"
            await page.screenshot(path=str(path))
            paths.append(path)
        await browser.close()
    return paths


def main():
    parser = argparse.ArgumentParser(description="Hephzibah LinkedIn project carousel renderer")
    parser.add_argument("json_file")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    data = json.loads(Path(args.json_file).read_text(encoding="utf-8"))
    slug = data["slug"]
    out_dir = Path(args.out) if args.out else root / "outputs" / "assets" / "linkedin-series" / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    slides = data["slides"]
    brand = data.get("brand", "HEPHZIBAH")
    pages = [build_slide_html(s, i, len(slides), brand, root) for i, s in enumerate(slides, 1)]
    paths = asyncio.run(render(pages, out_dir))

    images = [Image.open(p).convert("RGB") for p in paths]
    pdf_path = out_dir / f"{slug}.pdf"
    images[0].save(pdf_path, save_all=True, append_images=images[1:], resolution=144)
    print(f"Rendered {len(paths)} slides -> {out_dir}")
    print(f"PDF -> {pdf_path}")


if __name__ == "__main__":
    main()
