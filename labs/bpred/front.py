#!/usr/bin/env python3
"""取指那一侧的整套预测器，用 Python 写一遍：不光猜跳不跳，还要猜跳到哪里。

    python3 front.py kinds [程序 …]        四种配置（cpu/sys/rtl/bpred.sv 的 KIND 0 – 3）各猜错几次
    python3 front.py btb 程序              BTB 从 4 项到 256 项
    python3 front.py stack 程序            返回地址栈从 0 项到 16 项
    加 --json 输出给画图脚本用的数据；加 --start=3 让两位计数器从 3 开始（平时从 1 开始，和电路一样）

和电路有两处不同：这里每条转移指令猜完马上就更新，电路要等它走到 M 段，这中间后面几条已经猜过了；
这里从程序计时的那一段开始，电路在那之前已经跑过一段启动代码，计数器里已经有数了。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brtrace  # noqa: E402

NAMES = ["不猜", "静态", "BTB + 两位计数器", "再加历史和返回栈"]


class Front:
    """guess(种类, 地址, 目标) 给出猜的下一个地址；learn(…) 告诉它真正去了哪里"""

    def __init__(self, kind=3, btb=256, counters=1024, bits=8, depth=8, start=1):
        self.kind, self.btb_n, self.bits, self.depth = kind, btb, bits, depth
        self.btb: list = [None] * btb                         # 每项 (地址, 种类, 目标)
        self.cnt = [start] * counters
        self.shift = counters.bit_length() - 1 - bits         # 历史 xor 在下标的高几位
        self.history, self.stack, self.top = 0, [0] * max(depth, 1), 0

    def slot(self, pc):
        return (pc >> 2 ^ (self.history << self.shift if self.kind == 3 else 0)) % len(self.cnt)

    def guess(self, k, pc, target):
        """取指时只知道 pc。k 和 target 是给静态预测用的：它在 D 段，那时已经看得见指令了"""
        if self.kind == 0:
            return pc + 4
        if self.kind == 1:
            return target if k in "jc" or (k == "b" and target < pc) else pc + 4
        entry = self.btb[(pc >> 2) % self.btb_n]
        if entry is None or entry[0] != pc:
            return pc + 4                                     # BTB 里没有：不知道这里有转移指令
        _, kind, where = entry
        if kind == "b" and self.cnt[self.slot(pc)] < 2:
            return pc + 4
        if kind == "r" and self.kind == 3 and self.depth:
            return self.stack[self.top % self.depth]
        return where

    def learn(self, k, pc, target, taken, wrong):
        if self.kind < 2:
            return
        known = self.btb[(pc >> 2) % self.btb_n]
        known = known is not None and known[0] == pc
        if k == "b":
            s = self.slot(pc)
            self.cnt[s] = min(3, self.cnt[s] + 1) if taken else max(0, self.cnt[s] - 1)
            if known or wrong:                                # 不在 BTB 里、又没有跳的分支，预测器从来不知道有它
                self.history = (self.history << 1 | taken) & (1 << self.bits) - 1
        if k in "cC" and self.depth:
            self.top += 1
            self.stack[self.top % self.depth] = pc + 4
        if k == "r":
            self.top -= 1
        if wrong and taken:
            self.btb[(pc >> 2) % self.btb_n] = (pc, k, target)


def run(front: Front, trace) -> dict:
    """{'b': (几条分支, 猜错几条), 'r': 函数返回, 'j': 其余的跳转}"""
    out = {"b": [0, 0], "r": [0, 0], "j": [0, 0]}
    for k, pc, target, taken in trace:
        wrong = front.guess(k, pc, target) != (target if taken else pc + 4)
        front.learn(k, pc, target, taken, wrong)
        row = out[k if k in "br" else "j"]
        row[0] += 1
        row[1] += wrong
    return out


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in ("kinds", "btb", "stack"):
        print(__doc__)
        return 2
    mode, args = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("-")]
    start = next((int(a[8:]) for a in sys.argv if a.startswith("--start=")), 1)
    if mode == "kinds":
        rows = []
        for name in args or brtrace.PROGRAMS:
            n, trace = brtrace.load(name)
            rows.append({"name": name, "insns": n, "kinds": [run(Front(k, start=start), trace) for k in range(4)]})
        if "--json" in sys.argv:
            print(json.dumps(rows))
            return 0
        print("每千条指令猜错几次    " + "".join(f"{f'KIND {k}':>9}" for k in range(4)) + "      KIND 3 猜错的：分支 返回 别的")
        for r in rows:
            total = [sum(w for _, w in d.values()) for d in r["kinds"]]
            print(f"{r['name']:<22}" + "".join(f"{1000 * t / r['insns']:>9.1f}" for t in total) + f"{r['kinds'][3]['b'][1]:>22}{r['kinds'][3]['r'][1]:>5}{r['kinds'][3]['j'][1]:>5}")
        return 0
    name = args[0] if args else "coremark"
    n, trace = brtrace.load(name)
    sizes = [4, 8, 16, 32, 64, 128, 256] if mode == "btb" else [0, 1, 2, 4, 8, 16]
    data = [run(Front(3, btb=s) if mode == "btb" else Front(3, depth=s), trace) for s in sizes]
    if "--json" in sys.argv:
        print(json.dumps({"name": name, "insns": n, "sizes": sizes, "runs": data}))
        return 0
    print(f"{name}：" + ("BTB" if mode == "btb" else "返回地址栈") + "的项数     猜错的分支    返回      别的跳转    每千条指令一共猜错")
    for s, d in zip(sizes, data):
        print(f"{s:>20}{d['b'][1]:>16,}{d['r'][1]:>9,}{d['j'][1]:>12,}{1000 * sum(w for _, w in d.values()) / n:>16.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
