"""Figure QA: put every figure of a built page on one compact sheet and screenshot it.

    python3 tools/qa_figs.py book/02-bits.html [--dark] [--cols 2] [--only 1,2]

Writes build/qa/<page>-figs[-dark]-NN.png (two figures per row, numbered as on the page).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import ROOT  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("page")
    ap.add_argument("--dark", action="store_true")
    ap.add_argument("--cols", type=int, default=2)
    ap.add_argument("--only", default="")
    ap.add_argument("--tile", type=int, default=1500)
    a = ap.parse_args()
    src = ROOT / a.page
    html = src.read_text(encoding="utf-8")
    style = re.search(r"<style>.*?</style>", html, re.S).group(0)
    defs = re.search(r'<svg width="0" height="0".*?</svg>', html, re.S).group(0)
    figs = re.findall(r"<figure\b.*?</figure>", html, re.S)
    widgets = re.findall(r'<div class="widget".*?<div class="w-body"></div></div>', html, re.S)
    cells = "".join(f'<div class="cell">{f}</div>' for f in figs)
    theme = "dark" if a.dark else "light"
    sheet = (f'<!doctype html><html lang="zh-CN" data-theme="{theme}"><head><meta charset="utf-8">{style}'
             f'<style>body{{padding:16px}}.grid{{display:grid;grid-template-columns:repeat({a.cols},minmax(0,1fr));gap:12px;align-items:start}}'
             '.cell figure{margin:0}.wide{width:auto!important;margin:0!important;transform:none!important}</style></head>'
             f'<body>{defs}<div class="grid">{cells}</div></body></html>')
    out = ROOT / "build" / "qa"
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{src.stem}-figs" + ("-dark" if a.dark else "")
    page = out / f"{stem}.html"
    page.write_text(sheet, encoding="utf-8")
    cmd = [sys.executable, "-B", str(Path(__file__).with_name("qa_shots.py")), str(page.relative_to(ROOT)),
           "--width", str(900 * a.cols), "--tile", str(a.tile)]
    if a.only:
        cmd += ["--only", a.only]
    subprocess.run(cmd, check=True)
    print(f"{len(figs)} 张图，{len(widgets)} 个交互部件")


if __name__ == "__main__":
    main()
