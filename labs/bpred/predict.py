#!/usr/bin/env python3
"""在真实程序的分支记录上试各种预测器：只问“跳不跳”，数一数猜错几次。

    python3 predict.py                          自带的几种，九个程序，一张表
    python3 predict.py --only twobit,gshare     只看其中几种
    python3 predict.py --file ex/mine.py        再加上别的文件里写的（文件里每一个带 guess 和 learn 的类都算）
    --programs coremark,sort                    只看这几个程序
    --sizes                                     表从 4 项到 4096 项，两位计数器和 gshare 各猜错多少（MPKI）
    --json                                      输出给画图脚本用的数据

写一个预测器，就是写一个类：
    guess(pc, target)          返回 True 是猜它跳
    learn(pc, target, taken)   事后知道了真相，更新自己的表
pc 是分支的地址，target 是跳过去的话去哪里。guess 之后马上就会用同一条分支调用 learn。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brtrace  # noqa: E402


# ───────────────────────── 不看历史的 ─────────────────────────
class never:
    """总猜不跳：没有预测器的流水线就是这样，一直往下取"""
    def guess(self, pc, target):
        return False

    def learn(self, pc, target, taken):
        pass


class always(never):
    """总猜跳"""
    def guess(self, pc, target):
        return True


class btfn(never):
    """往回跳的猜跳，往前跳的猜不跳：循环的末尾总是往回跳"""
    def guess(self, pc, target):
        return target < pc


# ───────────────────────── 记住上一次、上几次 ─────────────────────────
class onebit:
    """每条分支记一位：上次跳了，这次就猜跳"""
    def __init__(self, entries=1024):
        self.table = [False] * entries

    def slot(self, pc):
        return (pc >> 2) % len(self.table)

    def guess(self, pc, target):
        return self.table[self.slot(pc)]

    def learn(self, pc, target, taken):
        self.table[self.slot(pc)] = taken


class twobit:
    """每条分支一个 0 – 3 的计数器：跳了加 1，没跳减 1，2 和 3 猜跳。错一次不改主意，连错两次才改"""
    def __init__(self, entries=1024):
        self.table = [1] * entries

    def slot(self, pc):
        return (pc >> 2) % len(self.table)

    def guess(self, pc, target):
        return self.table[self.slot(pc)] >= 2

    def learn(self, pc, target, taken):
        k = self.slot(pc)
        self.table[k] = min(3, self.table[k] + 1) if taken else max(0, self.table[k] - 1)


class gshare(twobit):
    """还是两位计数器，查表的下标换成“地址 xor 最近几次分支的去向”：同一条分支，前文不同就用不同的计数器"""
    def __init__(self, entries=1024, bits=8):
        super().__init__(entries)
        self.bits, self.shift, self.history = bits, entries.bit_length() - 1 - bits, 0

    def slot(self, pc):
        return (pc >> 2 ^ self.history << self.shift) % len(self.table)

    def learn(self, pc, target, taken):
        super().learn(pc, target, taken)
        self.history = (self.history << 1 | taken) & (1 << self.bits) - 1


BUILTIN = {c.__name__: c for c in (never, always, btfn, onebit, twobit, gshare)}


def run(make, trace) -> int:
    """猜错几次"""
    p, wrong = make(), 0
    for k, pc, target, taken in trace:
        if k == "b":
            wrong += bool(p.guess(pc, target)) != taken
            p.learn(pc, target, taken)
    return wrong


def from_file(path: str) -> dict:
    spec = importlib.util.spec_from_file_location("reader", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {n: c for n, c in vars(mod).items() if isinstance(c, type) and hasattr(c, "guess") and hasattr(c, "learn") and c.__module__ == "reader"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--programs", default="")
    ap.add_argument("--sizes", action="store_true")
    ap.add_argument("--wrong", action="store_true", help="只打印猜错的次数")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.sizes:
        n, trace = brtrace.load(a.programs or "coremark")
        sizes = [4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]
        rows = [[1000 * run(lambda: twobit(s), trace) / n, 1000 * run(lambda: gshare(s, min(8, s.bit_length() - 1)), trace) / n] for s in sizes]
        if a.json:
            print(json.dumps({"sizes": sizes, "twobit": [r[0] for r in rows], "gshare": [r[1] for r in rows]}))
            return 0
        print("项数   两位计数器   gshare（MPKI）")
        for s, r in zip(sizes, rows):
            print(f"{s:>4}{r[0]:>11.1f}{r[1]:>9.1f}")
        return 0
    kinds = dict(BUILTIN)
    if a.file:
        kinds |= from_file(a.file)
    if a.only:
        kinds = {n: kinds[n] for n in a.only.split(",")}
    programs = a.programs.split(",") if a.programs else brtrace.PROGRAMS
    rows = []
    for name in programs:
        n, trace = brtrace.load(name)
        rows.append({"name": name, "insns": n, "branches": sum(k == "b" for k, *_ in trace), "wrong": {k: run(c, trace) for k, c in kinds.items()}})
    if a.json:
        print(json.dumps(rows))
        return 0
    if a.wrong:
        for r in rows:
            for k, w in r["wrong"].items():
                print(f"{r['name']}，{k}：{r['branches']} 条分支，猜错 {w} 次")
        return 0
    print("猜对的百分比  " + "".join(f"{k:>9}" for k in kinds))
    for r in rows:
        print(f"{r['name']:<14}" + "".join(f"{100 - 100 * w / r['branches']:>9.1f}" for w in r["wrong"].values()))
    print(f"{'平均':<12}" + "".join(f"{sum(100 - 100 * r['wrong'][k] / r['branches'] for r in rows) / len(rows):>9.1f}" for k in kinds))
    print("每千条指令猜错几次（MPKI）")
    for r in rows:
        print(f"{r['name']:<14}" + "".join(f"{1000 * w / r['insns']:>9.1f}" for w in r["wrong"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
