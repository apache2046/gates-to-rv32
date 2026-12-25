#!/usr/bin/env python3
"""make check：每个结论抽查一项；故意弄坏的必须被发现。"""
from __future__ import annotations

import subprocess
import sys

import power
from flow import HERE

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def judge(name: str, path: str) -> int:
    return subprocess.run([sys.executable, "-B", "judge.py", name, path], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).returncode


h = power.hand(True)
expect(abs(h["mine"] / h["tool"] - 1) < 0.03, f"自己算的翻转功耗和 OpenSTA 相差 {100 * (h['mine'] / h['tool'] - 1):+.1f}%")
a, b = power.core("core_single", "spin"), power.core("core_single", "spin", icg=True)
expect(b["total"] < 0.2 * a["total"], f"core_single 原地转圈：{a['total']:.0f} µW，加上时钟门控 {b['total']:.0f} µW")
expect(a["clknet"] + a["flops"] > 0.95 * a["total"], "不门控、原地转圈时，几乎全部功耗都在时钟上")
x, y = (power.small(d, "mul_iso", defs=(f"MODE={d[-1]}", "EVERY=8")) for d in ("pw_mul0", "pw_mul1"))
expect(y["total"] < 0.5 * x["total"], f"乘法器八个周期用一次：{x['total']:.0f} µW，操作数隔离后 {y['total']:.0f} µW")
g = power.small("pw_mul0", "mul_iso", defs=("MODE=0", "EVERY=1"), sdf=True)
z = power.small("pw_mul0", "mul_iso", defs=("MODE=0", "EVERY=1"))
expect(g["comb"] > 1.2 * z["comb"], f"算上延迟，乘法器的组合逻辑从 {z['comb']:.0f} 变成 {g['comb']:.0f} µW：毛刺")
r = power.race(True)
expect(r["core_single"]["slack"] > 0 and len(set(r["core_single"]["answers"])) == 1, f"单周期处理器：门控时钟晚到，保持时间余量还有 {r['core_single']['slack']:+.3f} ns，三种仿真答案一样")
expect(r["core_multi"]["slack"] < 0 and r["core_multi"]["answers"][0] == r["core_multi"]["answers"][1] != r["core_multi"]["answers"][2], f"多周期处理器：余量 {r['core_multi']['slack']:+.3f} ns，门控单元照实算延迟，答案就错了")
expect(judge("gate", "bugs/gate_and.sv") != 0, "拿使能直接和时钟相与的门控，判题发现得了")
expect(judge("slowcnt", "bugs/slowcnt_rst.sv") != 0, "复位期间不给高位时钟的计数器，判题发现得了")
sys.exit(1 if bad else 0)
