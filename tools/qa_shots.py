"""Page QA: screenshot a whole page with headless Chrome and cut it into tiles.

    python3 tools/qa_shots.py book/01-toolbox.html [--width 1440] [--dark] [--tile 1300] [--max 20000]

Tiles are written to build/qa/<page>[-dark]-NN.png.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402
from shot import shoot  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--tile", type=int, default=1300)
    ap.add_argument("--max", type=int, default=16000)
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--only", default="", help="tile numbers to keep, e.g. 3,4")
    a = ap.parse_args()
    src = ROOT / a.page
    out = ROOT / "build" / "qa"
    out.mkdir(parents=True, exist_ok=True)
    stem = src.stem + ("-dark" if a.dark else "") + (f"-w{a.width}" if a.width != 1440 else "")
    full = out / f"{stem}-full.png"
    page = src
    if a.dark:
        # force the dark theme regardless of the stored preference
        page = out / f"{stem}.html"
        page.write_text(src.read_text(encoding="utf-8").replace('<html lang="zh-CN" data-theme="light">', '<html lang="zh-CN" data-theme="dark">')
                        .replace("applyTheme(saved ||", "applyTheme('dark' ||"), encoding="utf-8")
    shoot(page, full, a.width, a.max)
    img = Image.open(full).convert("RGB")
    # trim the empty tail: find the last row that differs from the bottom-right background colour
    bg = Image.new("RGB", img.size, img.getpixel((img.width - 5, img.height - 5)))
    box = ImageChops.difference(img, bg).crop((a.width // 3, 0, img.width, img.height)).getbbox()
    end = min(img.height, (box[3] if box else img.height) + 40)
    keep = {int(x) for x in a.only.split(",") if x}
    n = 0
    for top in range(0, end, a.tile):
        n += 1
        if keep and n not in keep:
            continue
        img.crop((0, top, img.width, min(top + a.tile, end))).save(out / f"{stem}-{n:02d}.png")
    full.unlink()
    print(f"{stem}: 页面高 {end}px，{n} 张切片 → build/qa/{stem}-NN.png")


if __name__ == "__main__":
    main()
