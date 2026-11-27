#!/usr/bin/env python3
"""sramsum —— sky130 的 SRAM 硬宏（OpenRAM 生成）有多大：容量、端口、外形、每一位摊到多少面积。

用法：python3 tools/sramsum.py [--json]

读 .tools/pdk/sky130_sram_macros/ 下每个宏的 LEF（外形）和 OpenRAM 配置文件（字数、字宽、端口）。
配置文件是 Python 写的，这里只当文本用正则取几个数，不执行它。
先要运行 python3 tools/setup.py --pdk。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRAM = ROOT / ".tools" / "pdk" / "sky130_sram_macros"


def macro(d: Path) -> dict | None:
    lef, cfg = d / f"{d.name}.lef", d / f"{d.name}.py"
    if not lef.is_file() or not cfg.is_file():
        return None
    m = re.search(r"^\s*SIZE\s+([\d.]+)\s+BY\s+([\d.]+)\s*;", lef.read_text(errors="replace"), re.M)
    text = cfg.read_text(errors="replace")

    def num(key: str) -> int:
        k = re.search(rf"^{key}\s*=\s*(\d+)", text, re.M)
        return int(k.group(1)) if k else 0
    w, h = float(m.group(1)), float(m.group(2))
    bits = num("word_size") * num("num_words")
    ports = []
    for key, name in (("num_rw_ports", "读写"), ("num_r_ports", "只读"), ("num_w_ports", "只写")):
        ports += [name] * num(key)
    return {"name": d.name, "words": num("num_words"), "width": num("word_size"), "bits": bits, "bytes": bits // 8,
            "ports": ports, "size": [w, h], "area": w * h, "area_per_bit": w * h / bits if bits else 0.0}


def main(argv: list[str]) -> int:
    rows = [r for d in sorted(SRAM.glob("sky130_sram_*")) if d.is_dir() and (r := macro(d))]
    if not rows:
        print(f"没有找到 SRAM 宏：先运行 python3 tools/setup.py --pdk（应当出现在 {SRAM.relative_to(ROOT)}/）")
        return 1
    if "--json" in argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for r in rows:
        print(r["name"])
        print(f"  {r['words']} × {r['width']} 位（{r['bytes'] // 1024} KiB），端口 {' + '.join(r['ports'])}，"
              f"外形 {r['size'][0]:.2f} × {r['size'][1]:.2f} µm，面积 {r['area']:,.0f} µm²，每位 {r['area_per_bit']:.1f} µm²")
    if len(rows) >= 2:
        a, b = rows[0], rows[-1]
        per_bit = (b["area"] - a["area"]) / (b["bits"] - a["bits"])
        fixed = a["area"] - per_bit * a["bits"]
        print(f"按这两个宏粗算：每多一位约 {per_bit:.1f} µm²；不管多大都要付的“外围”（译码、读出放大、控制）约 {fixed:,.0f} µm²")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
