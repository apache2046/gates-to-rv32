#!/usr/bin/env python3
"""程序自己读计数器（make walk、make walk-hpm 调用）。

  python3 -B demo.py walk [--hpm]     运行 prog/walk.c，打印它说的话
  python3 -B demo.py check            装上 rtl/hpm.sv 的 core_sys：官方测试、随机程序逐条对照；八种事件和测试台各数一遍，要对得上
"""
from __future__ import annotations

import sys

import gauge as g
import perf


def walk(hpm: bool) -> dict:
    prog = g.elf("walk", "rv32imac", sources=["../perf/prog/walk.c"], flags="-DHPM" if hpm else "", tag="hpm" if hpm else "")
    return g.go_sys(prog, 10, variant=g.hpm() if hpm else "")


def agree(variant: str) -> list[str]:
    """prog/agree.c 从同一个地方开始数、同一个地方停：八种事件，程序读到的和测试台数到的差在哪里。"""
    off = []
    for first, slack in ((1, 12), (5, 2)):                 # 四个计数器是一个一个读的，起点和终点差几个周期；次数类的事件顶多差一两次
        r = g.go_sys(g.elf("agree", "rv32imac", sources=["../perf/prog/agree.c"], flags=f"-DFIRST={first}", tag=f"first{first}"), 10, variant=variant)
        mine = [int(x) for x in r["text"].split()]
        bench = perf.groups(r) if first == 1 else [r["branch_wrong"] + r["jump_wrong"] + r["ret_wrong"], r["ic_miss"], r["dc_miss"], r["dc_writeback"]]
        off += [f"{first + k} 号事件，程序数到 {a}，测试台数到 {b}" for k, (a, b) in enumerate(zip(mine, bench)) if abs(a - b) > slack]
    return off


def check() -> int:
    variant = g.hpm()
    sim = g.sys_sim("full", variant)
    # csr_map 是课程自己的一项，专门查“没有做的计数器读出来是 0”：现在做了，它就不适用
    tests = [str(f) for f in g.flow.tests_for({}) if f.stem != "csr_map"]
    print(g.sh([str(sim), "--quiet", "--lat", "1-12", *tests]).strip().splitlines()[-1])
    print(g.sh([str(sim), "--random", "200"]).strip().splitlines()[-1])
    off = agree(variant)
    print("FAIL  " + "；".join(off) if off else "PASS  八种事件，程序自己读到的和测试台数到的一致")
    return bool(off)


if __name__ == "__main__":
    if sys.argv[1] == "check":
        sys.exit(check())
    print(walk("--hpm" in sys.argv)["text"].strip())
