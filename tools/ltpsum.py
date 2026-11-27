#!/usr/bin/env python3
"""ltpsum —— 把 Yosys `ltp` 的长篇输出压成几行：最长路径有多少级、从哪里出发、到哪里结束、途中经过了哪些信号。

用法：python3 tools/ltpsum.py build/depth_rv32_single.txt [--full]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def summary(text: str) -> dict:
    m = re.search(r"Longest topological path in (\S+) \(length=(\d+)\)", text)
    if not m:
        raise ValueError("没有找到 ltp 的结果")
    part = text[m.end():]
    part = part[:part.index("\n\n")] if "\n\n" in part else part
    # each step of the path: "  12: \signal [3]" possibly followed by "(via $_AND_ $abc$…)"
    nets = [n.strip() for n in re.findall(r"^\s*\d+:\s+(\S.*?)(?:\s+\(via.*)?$", part, re.M)]
    named = [re.sub(r"^\\", "", n) for n in nets if n.startswith("\\")]
    cells = re.search(r"^\s*(\d+)\s+cells$", text, re.M)
    ffs = sum(int(c) for c in re.findall(r"^\s*(\d+)\s+\$_S?DFFE?_\w+\s*$", text, re.M))
    return {"length": int(m.group(2)), "nets": nets, "named": named, "cells": int(cells.group(1)) if cells else 0, "ffs": ffs}


def main(argv: list[str]) -> int:
    text = Path(argv[0]).read_text()
    try:
        s = summary(text)
    except ValueError as exc:
        print(f"ltpsum：{exc}")
        return 1
    print(f"最长的组合路径：{s['length']} 级门")
    if s["named"]:
        print(f"  起点  {s['named'][0]}")
        seen, mid = set(), []
        for n in s["named"][1:-1]:
            base = re.sub(r"\s*\[\d+\]$", "", n)
            if base.endswith(".ret"):           # 退休口只是这些信号的别名，不是电路里的一站
                continue
            if base not in seen:
                seen.add(base)
                mid.append(base)
        if mid:
            print("  途经  " + " → ".join(mid[:12]) + (" → …" if len(mid) > 12 else ""))
        print(f"  终点  {s['named'][-1]}")
    if "--full" in argv:
        print("\n".join(s["nets"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
