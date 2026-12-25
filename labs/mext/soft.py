#!/usr/bin/env python3
"""没有乘除指令时，真实的程序为乘法和除法花了多少条指令。

    python3 soft.py [程序 …]        默认看 cpu/bench 里的六个
    加 --json 输出给画图脚本用的数据

每个程序编译两份：-march=rv32i（乘除都调用 libgcc 里的函数）和 -march=rv32im。各在 ISS 上跑一遍，
按 pc 落在哪个函数里把每条指令归类。只数程序自己标出来的那一段（rt_start 到 rt_stop），不算初始化和打印。
"""
from __future__ import annotations

import json
import subprocess
import sys
from bisect import bisect_right
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
from env import tool_env  # noqa: E402

START, STOP = "00102013", "00202013"                     # rt_start、rt_stop 的机器码
SOFT = {"__mulsi3": "乘", "__umulsidi3": "乘", "__muldi3": "乘", "__divsi3": "除", "__udivsi3": "除", "__modsi3": "除", "__umodsi3": "除", "__hidden___udivsi3": "除"}


def functions(elf: Path) -> tuple[list[int], list[str]]:
    """全部函数的起始地址（从小到大）和名字"""
    out = subprocess.run(["riscv-none-elf-nm", "-n", str(elf)], env=tool_env(), capture_output=True, text=True, check=True).stdout
    table = [(int(a, 16), name) for a, kind, name in (t.split() for t in out.splitlines() if len(t.split()) == 3) if kind in "tT"]
    return [a for a, _ in table], [n for _, n in table]


def measure(name: str, isa: str) -> dict:
    """{"total": 指令数, "乘": [条数, 调用次数], "除": …, "hw": 用掉几条硬件乘除}"""
    elf = bench.build(name, isa)
    addrs, names = functions(elf)
    lines = Path("build") / f"{name}_{isa}.lines"
    lines.parent.mkdir(exist_ok=True)
    subprocess.run([str(ROOT / "iss/build/iss"), "--isa", f"{isa}_zicsr_zifencei_zicntr", "--quiet", "--lines", str(lines), str(elf)], check=True, stdout=subprocess.DEVNULL)
    total, hw, on, last = 0, 0, False, ""
    kinds = {"乘": [0, 0], "除": [0, 0]}
    where: dict[str, str] = {}                            # pc → 归到哪一类（同一个 pc 只查一次表）
    with open(lines) as f:
        for line in f:
            pc, insn = line[:8], line[9:17]
            if insn == START:
                on = True
            elif insn == STOP:
                break
            elif on:
                total += 1
                if pc not in where:
                    where[pc] = SOFT.get(names[bisect_right(addrs, int(pc, 16)) - 1], "")
                k = where[pc]
                if k:
                    kinds[k][0] += 1
                    kinds[k][1] += k != last              # 从别处进来算一次调用
                last = k
                code = int(insn, 16)
                hw += code & 0x7f == 0x33 and code >> 25 == 1
    lines.unlink()
    return {"total": total, **kinds, "hw": hw}


def main() -> int:
    names = [a for a in sys.argv[1:] if not a.startswith("-")] or ["matmul", "divide", "coremark", "dhrystone", "sort", "crc"]
    rows = [{"name": n, "soft": measure(n, "rv32i"), "hard": measure(n, "rv32im")} for n in names]
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    print("            rv32i 总条数   其中乘除函数       rv32im 总条数   其中乘除指令    总条数之比")
    for r in rows:
        s, h = r["soft"], r["hard"]
        part = s["乘"][0] + s["除"][0]
        print(f"{r['name']:<12}{s['total']:>12,}{part:>13,} {100 * part / s['total']:3.0f}%{h['total']:>16,}{h['hw']:>13,}{s['total'] / h['total']:>13.2f}")
    print()
    for kind in ("乘", "除"):
        calls, n = sum(r["soft"][kind][1] for r in rows), sum(r["soft"][kind][0] for r in rows)
        print(f"{kind}法函数一共被调用 {calls:,} 次，平均每次 {n / calls:.1f} 条指令")
    return 0


if __name__ == "__main__":
    sys.exit(main())
