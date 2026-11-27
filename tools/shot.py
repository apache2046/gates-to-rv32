"""Screenshot a local HTML / SVG file with headless Chrome (page QA).

    python3 tools/shot.py page.html out.png [--width 1440] [--height 2400] [--dark] [--hash '#sec']

The whole window is captured, so pick --height to cover the part you want.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "chromium", "chromium-browser",
]


def chrome() -> str:
    for c in CANDIDATES:
        if Path(c).exists() or shutil.which(c):
            return c
    raise SystemExit("找不到 Chrome / Chromium，无法截图")


def shoot(src: Path, out: Path, width: int = 1440, height: int = 2400, dark: bool = False,
          fragment: str = "", scale: float = 1.0) -> None:
    url = src.resolve().as_uri() + fragment
    with tempfile.TemporaryDirectory() as profile:
        cmd = [chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
               f"--user-data-dir={profile}", f"--window-size={width},{height}",
               f"--force-device-scale-factor={scale}", "--virtual-time-budget=4000",
               f"--screenshot={out.resolve()}"]
        if dark:
            cmd.append("--force-dark-mode")
            cmd.append("--blink-settings=preferredColorScheme=0")
        cmd.append(url)
        run = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if not out.exists():
        sys.stderr.write(run.stderr[-2000:])
        raise SystemExit("截图失败")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=2400)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--hash", default="")
    a = ap.parse_args()
    shoot(a.src, a.out, a.width, a.height, a.dark, a.hash, a.scale)
    print(a.out, a.out.stat().st_size)


if __name__ == "__main__":
    main()
