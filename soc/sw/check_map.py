#!/usr/bin/env python3
"""核对软件、硬件、模拟器三边的存储映射和中断编号：sw/lib/soc.h、rtl/soc_top.sv、iss/rv32.h；有设备树（linux/*.dts）时也核对它。

    python3 -B sw/check_map.py          不一致时退出码是 1
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SOC = Path(__file__).resolve().parents[1]
ROOT = SOC.parent


def num(text: str) -> int:
    return int(text.split("'h")[-1].replace("_", "").rstrip("u"), 16)


def from_rtl() -> tuple[dict[str, tuple[int, int]], dict[str, int]]:
    """soc_top.sv → {名字: (起点, 大小)}、{名字: 中断编号}"""
    t = (SOC / "rtl/soc_top.sv").read_text(encoding="utf-8")
    index = {m[1]: int(m[2]) for m in re.finditer(r"\bP_([A-Z]+) = (\d+)", t)}

    def table(name: str) -> list[int]:                      # 拼接里最左边的是最高的一项
        body = re.search(rf"\b{name}\b[^=]*= \{{(.*?)\n    \}};", t, re.S)[1]
        rows = [re.search(r"32'h[0-9a-f_]+", line)[0] for line in body.splitlines() if "32'h" in line]
        return [num(r) for r in reversed(rows)]
    base, mask = table("P_BASE"), table("P_MASK")
    if not len(base) == len(mask) == len(index):
        raise SystemExit(f"soc_top.sv 的地址表对不上：{len(index)} 个名字、{len(base)} 个起点、{len(mask)} 个掩码")
    places = {k: (base[i], (~mask[i] & 0xffffffff) + 1) for k, i in index.items()}
    s_base, s_mask = table("S_BASE"), table("S_MASK")       # 0 是 RAM（大小是参数），1 是 APB 桥，2 是 flash 窗口
    places["RAM"] = (s_base[0], 0)
    places["FLASH"] = (s_base[-1], (~s_mask[-1] & 0xffffffff) + 1)
    irqs = {m[2].upper(): int(m[1]) for m in re.finditer(r"irq_src\[(\d+)\]\s*= irq_(\w+);", t)}
    return places, irqs


def main() -> int:
    places, irqs = from_rtl()
    h = (SOC / "sw/lib/soc.h").read_text(encoding="utf-8")
    soft = {m[1]: num(m[2]) for m in re.finditer(r"#define (\w+)_BASE\s+(0x[0-9a-f]+)u", h)}
    soft_irqs = {m[1]: int(m[2]) for m in re.finditer(r"#define IRQ_(\w+)\s+(\d+)", h)}
    iss = {m[1]: (int(m[2], 16), int(m[3], 16)) for m in
           re.finditer(r"\{Device::(\w+), (0x[0-9a-f]+), (0x[0-9a-f]+)\}", (ROOT / "iss/rv32.h").read_text(encoding="utf-8"))}
    bad = []
    print("外设        起点         大小      soc.h        中断")
    for name, (base, size) in sorted(places.items(), key=lambda kv: kv[1][0]):
        there = soft.get(name)
        irq = irqs.get(name)
        shown = f"{size >> 20} MiB" if size >= 1 << 20 else f"{size >> 10} KiB" if size else "参数"
        print(f"{name:<10}  0x{base:08x}   {shown:<8}  {'0x%08x' % there if there is not None else '没有':<10}   {irq if irq else ''}")
        if there != base:
            bad.append(f"{name}：soc_top.sv 是 0x{base:08x}，soc.h 是 {'没有' if there is None else '0x%08x' % there}")
        if irq != soft_irqs.get(name):
            bad.append(f"{name}：中断编号，soc_top.sv 是 {irq}，soc.h 是 {soft_irqs.get(name)}")
        if name in iss and iss[name][0] != base:
            bad.append(f"{name}：soc_top.sv 是 0x{base:08x}，模拟器是 0x{iss[name][0]:08x}")
    bad += [f"{n}：soc.h 里有，soc_top.sv 里没有" for n in soft if n not in places]
    ranges = sorted((b, b + s, n) for n, (b, s) in places.items() if s)
    bad += [f"{a[2]} 和 {b[2]} 重叠" for a, b in zip(ranges, ranges[1:]) if b[0] < a[1]]
    for dts in sorted(SOC.glob("linux/*.dts")):             # 设备树里的节点写成 名字@地址
        for m in re.finditer(r"\b[\w,-]+@([0-9a-f]+)\s*\{", dts.read_text(encoding="utf-8")):
            if int(m[1], 16) >= 0x1000 and not any(int(m[1], 16) == b for b, _ in places.values()):
                bad.append(f"{dts.name}：{m[0][:-1].strip()}，硬件在这个地址上没有东西")
    for line in bad:
        print("FAIL  " + line)
    print("PASS  软件、硬件、模拟器的地址一致" if not bad else f"有 {len(bad)} 处不一致")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
