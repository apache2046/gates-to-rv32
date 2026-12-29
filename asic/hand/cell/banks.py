#!/usr/bin/env python3
"""动手改版图以前先估一估：让没有问到的三个 bank 停下来，最多能省多少电。只要 Python。

    python3 banks.py [sort | crc]

输入是处理器跑程序时记下来的真的读写（../place/rec/trace_*.txt）。照着地址和数据，数出每一类线一共要翻几次，乘上 ½CV²。
电容是从上一版布完线的版图（handcell_rf_h3）里量出来的平均值，连线和接着的输入脚都在里面。没有算毛刺，也没有算单元里面的能量。

“反相的”是选择线的另一相。每个 bank 出来以后还要过两级选择。

    都动    四个 bank 都跟着地址的低三位走
    停下    没有问到的 bank 停在自己的第 0 个字上，不管低三位是什么。反相器换成与非门就行
    记住    没有问到的 bank 停在上一次问它的那个字上。每个 bank、每个口要三个锁存器
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAP = {"选择线": 43.3, "反相的": 50.4, "位线": 17.8, "一级选择": 16.2, "二级选择": 3.5, "出口": 26.5}          # fF，一根
VDD, MHZ, SKIP = 1.8, 100, 100                                                                                              # 前 100 个周期只用来填满寄存器


def count(rows: list[list[str]], how: str) -> dict[str, float]:
    regs, last, flips, n = [0] * 32, {}, dict.fromkeys(CAP, 0), 0
    at = {(p, h): 0 for p in (0, 1) for h in range(4)}                                                                     # 每个口、每个 bank 现在选着哪个字

    def see(kind: str, key: tuple, value: int) -> None:
        if n > SKIP:
            flips[kind] += bin(last.get(key, value) ^ value).count("1")
        last[key] = value
    for we, wa, wd, r1, r2 in rows:
        if we == "1" and int(wa, 16):
            regs[int(wa, 16)] = int(wd, 16)
        for p, r in enumerate((int(r1, 16), int(r2, 16))):
            bank, low, line = r >> 3, r & 7, []
            for h in range(4):
                if how == "都动" or h == bank:
                    at[p, h] = low
                elif how == "停下":
                    at[p, h] = 0
                see("选择线", ("s", p, h), 1 << at[p, h])
                see("反相的", ("n", p, h), 1 << at[p, h])
                line.append(regs[8 * h + at[p, h]])
                see("位线", ("b", p, h), line[h])
            half = [line[2 * k + (bank & 1)] for k in (0, 1)]
            for k in (0, 1):
                see("一级选择", ("x", p, k), half[k])
            see("二级选择", ("m", p), half[bank >> 1])
            see("出口", ("z", p), half[bank >> 1] if r else 0)
        n += 1
    return {k: 0.5 * c * VDD ** 2 * flips[k] / (n - SKIP - 1) * MHZ / 1000 for k, c in CAP.items()}                          # fJ × MHz ÷ 1000 = µW


def main(progs: list[str]) -> int:
    for prog in progs or ["sort", "crc"]:
        rows = [x.split() for x in (HERE.parent / f"place/rec/trace_{prog}.txt").read_text(encoding="utf-8").split("\n") if x.strip()]
        print(f"{prog}，µW，{MHZ} MHz")
        print("      " + "".join(f"{k:>{11 - len(k)}}" for k in CAP) + "      合计    省下")
        base = 0.0
        for how in ("都动", "停下", "记住"):
            e = count(rows, how)
            total = sum(e.values())
            base = base or total
            print(f"  {how}" + "".join(f"{x:>11.1f}" for x in e.values()) + f"{total:>10.0f}{base - total:>8.0f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
