#!/usr/bin/env python3
"""check_xrefs —— 书稿里的 [[c05#timing|…]] 这种跨章链接，目标的锚点在生成的网页里真的存在吗。

用法：python3 tools/check_xrefs.py        有坏链接时以非零状态退出
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import book  # noqa: E402


def main() -> int:
    files = {c["id"]: ROOT / "book" / f"{c['id'][1:] if c['id'][0] == 'c' else c['id']}-{c['slug']}.html" for c in book.CHAPTERS}
    ids: dict[str, set[str]] = {}
    for cid, f in files.items():
        if f.exists():
            ids[cid] = set(re.findall(r'\bid="([^"]+)"', f.read_text(encoding="utf-8")))
    bad = checked = 0
    for src in sorted((ROOT / "src").glob("*.txt")):
        here = src.stem
        for m in re.finditer(r"\[\[([a-z0-9]*)#([\w-]+)(?:\|[^\]]*)?\]\]", src.read_text(encoding="utf-8")):
            target = m.group(1) or here
            checked += 1
            if target not in ids:
                print(f"FAIL {src.name}：[[{m.group(1)}#{m.group(2)}]] 指向的页面还没有生成")
                bad += 1
            elif m.group(2) not in ids[target]:
                print(f"FAIL {src.name}：[[{m.group(1)}#{m.group(2)}]]，{files[target].name} 里没有 id=\"{m.group(2)}\"")
                bad += 1
    print(("PASS" if not bad else "FAIL") + f" xrefs：检查了 {checked} 个带锚点的链接，坏了 {bad} 个")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
