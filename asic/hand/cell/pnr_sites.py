"""一个单元占几格：自己的看 layouts/，库里的看 .lib 里的面积。不用装版图工具。"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB = HERE.parents[2] / ".tools/pdk/sky130_fd_sc_hd/timing/sky130_fd_sc_hd__tt_025C_1v80.lib"


@lru_cache(None)
def _areas() -> dict[str, float]:
    if not LIB.exists():
        sys.exit("要有 sky130 的单元库：在课程根目录运行 python3 tools/setup.py --pdk")
    return {m[1]: float(m[2]) for m in re.finditer(r'cell \("?sky130_fd_sc_hd__(\w+)"?\)\s*\{.*?\n\s+area : ([\d.]+)', LIB.read_text(encoding="utf-8"), re.S)}


def sites(cell: str) -> int:
    f = HERE / "layouts" / f"{cell}.txt"
    if f.exists():
        return int(re.search(r"^size\s+(\d+)", f.read_text(encoding="utf-8"), re.M)[1])
    return round(_areas()[cell] / 1.2512)
