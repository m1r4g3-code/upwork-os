"""
remove_bg.py — white background removal for logos using Pillow.
Usage: python scripts/remove_bg.py outputs/assets/logos/raw/n8n.png
       python scripts/remove_bg.py outputs/assets/logos/raw/  (batch folder)
Output: outputs/assets/logos/<filename>.png (transparent)
"""

import sys
import os
from pathlib import Path
from PIL import Image
import numpy as np

OUT_DIR = Path("outputs/assets/logos")

def remove_white_bg(img_path: Path, threshold: int = 230, feather: bool = True):
    from PIL import ImageFilter
    img = Image.open(img_path).convert("RGBA")

    # Step 1: flood-fill background from all 4 corners to find connected background
    # Work on a greyscale version to find the fill seed
    grey = img.convert("L")
    w, h = img.size
    flood = Image.new("L", (w, h), 0)

    # Use ImageDraw floodfill from each corner to mark background pixels
    from PIL import ImageDraw
    # Create a mask of "probably background" pixels by flood-filling from corners
    grey_arr = np.array(grey)
    rgba_arr = np.array(img, dtype=np.float32)

    r, g, b, a = rgba_arr[:,:,0], rgba_arr[:,:,1], rgba_arr[:,:,2], rgba_arr[:,:,3]
    brightness = (r + g + b) / 3
    saturation = np.max(rgba_arr[:,:,:3], axis=2) - np.min(rgba_arr[:,:,:3], axis=2)

    # A pixel is "background-like" if it is bright (>threshold) AND low saturation
    is_bg_color = (brightness > threshold) & (saturation < 40)

    # BFS flood fill from corners to find connected background region
    from collections import deque
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()

    # Seed from all 4 corners + all edge pixels that look like bg
    for y in [0, h-1]:
        for x in range(w):
            if is_bg_color[y, x] and not visited[y, x]:
                queue.append((y, x))
                visited[y, x] = True
    for x in [0, w-1]:
        for y in range(h):
            if is_bg_color[y, x] and not visited[y, x]:
                queue.append((y, x))
                visited[y, x] = True

    while queue:
        cy, cx = queue.popleft()
        for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
            ny, nx = cy+dy, cx+dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_color[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))

    # visited = connected background mask
    bg_mask = visited

    if feather:
        whiteness = np.clip((brightness - threshold) / (255 - threshold), 0, 1)
        rgba_arr[:,:,3] = np.where(bg_mask, np.maximum(0, (1 - whiteness) * 255), a)
    else:
        rgba_arr[:,:,3] = np.where(bg_mask, 0, a)

    result = Image.fromarray(rgba_arr.astype(np.uint8))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / img_path.name
    out_path = out_path.with_suffix(".png")
    result.save(out_path, "PNG")
    print(f"  saved: {out_path}")
    return out_path


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/remove_bg.py <image_or_folder>")
        sys.exit(1)

    target = Path(sys.argv[1])
    threshold = int(sys.argv[2]) if len(sys.argv) > 2 else 235

    if target.is_dir():
        files = list(target.glob("*.png")) + list(target.glob("*.jpg")) + list(target.glob("*.jpeg"))
        if not files:
            print(f"No images found in {target}")
            sys.exit(1)
        print(f"Processing {len(files)} images...")
        for f in files:
            remove_white_bg(f, threshold)
    elif target.is_file():
        remove_white_bg(target, threshold)
    else:
        print(f"Not found: {target}")
        sys.exit(1)

    print(f"\nDone. Transparent PNGs in: {OUT_DIR}/")


if __name__ == "__main__":
    main()
