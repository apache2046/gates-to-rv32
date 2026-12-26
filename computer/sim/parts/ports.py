#!/usr/bin/env python3
"""器件模型的引脚表，直接从源文件里读出来：端口的名字都是“p引脚号_功能”。

    python3 -B sim/parts/ports.py                 打印全部模型
    python3 -B sim/parts/ports.py flash_w25q128   只看一个，每只脚一行

在别的脚本里：from ports import modules; modules()["flash_w25q128"]["6"] 是 "p6_clk"。
KiCad 的网表里只有引脚号，有了这张表就能把线接到模型上，引脚号对不上也马上看得出来。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def modules() -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for f in sorted(HERE.glob("*.sv")):
        text = re.sub(r"//.*", "", f.read_text(encoding="utf-8"))
        for m in re.finditer(r"^module\s+(\w+)\b(.*?)\);\s*$", text, re.S | re.M):
            head = m[2][m[2].rfind(") (") + 1:] if ") (" in m[2] else m[2]
            ports = re.findall(r"\bp(\d+)(_\w+)?\b", head)
            if ports:
                out[m[1]] = {n: f"p{n}{rest}" for n, rest in ports}
    return out


if __name__ == "__main__":
    table = modules()
    for want in sys.argv[1:]:
        if want not in table:
            sys.exit(f"没有这个模型：{want}")
        for n, name in table[want].items():
            print(f"{n:>3}  {name}")
    if not sys.argv[1:]:
        for name, ports in table.items():
            print(f"{name}（{len(ports)} 只脚）")
            line = "   "
            for n, p in ports.items():
                t = f" {n} {p.split('_', 1)[1]}"
                if len(line) + len(t) > 150:
                    print(line)
                    line = "   "
                line += t + ","
            print(line.rstrip(","))
