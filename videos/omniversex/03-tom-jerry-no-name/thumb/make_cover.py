"""Short 03 cover: the one face frame (Saturday Evening Puss 133.21 s), red circle on her face, one caption at the bottom.
Same measured rules as Short 01 v2: one big emotional face fills the frame + one short caption, sharp frame 0."""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
src, outdir = sys.argv[1], sys.argv[2]
X0 = int(sys.argv[3]) if len(sys.argv) > 3 else 630
im = Image.open(src).convert("RGB")
im = im.crop((X0, 0, X0 + 405, 720)).resize((1080, 1920), Image.LANCZOS)
im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=250, threshold=1))
im = ImageEnhance.Color(im).enhance(1.25); im = ImageEnhance.Contrast(im).enhance(1.08)
F = "C:/Windows/Fonts/ariblk.ttf"
def word(img, text, y, size, fill):
    d = ImageDraw.Draw(img)
    while True:   # shrink until the caption fits 980 px wide
        f = ImageFont.truetype(F, size); w = d.textlength(text, font=f)
        if w + 2 * (size // 9) <= 980: break
        size -= 6
    x = (1080 - w) / 2
    d.text((x + 8, y + 10), text, font=f, fill=(0, 0, 0), stroke_width=size // 9, stroke_fill=(0, 0, 0))
    d.text((x, y), text, font=f, fill=fill, stroke_width=size // 9, stroke_fill=(0, 0, 0))
CIRCLE = tuple(int(v) for v in sys.argv[4].split(",")) if len(sys.argv) > 4 else (250, 760, 770, 1220)
variants = {"A-noname": ("NO NAME?!", (255, 255, 255)), "B-herface": ("HER FACE?!", (255, 214, 0)), "C-clean": (None, None)}
for name, (txt, col) in variants.items():
    v = im.copy(); ImageDraw.Draw(v).ellipse(CIRCLE, outline=(230, 20, 20), width=22)
    if txt: word(v, txt, 1520, 170, col)
    v.save(f"{outdir}/cover-{name}.jpg", quality=93)
    v.resize((180, 320), Image.LANCZOS).save(f"{outdir}/cover-{name}-feed.png")
