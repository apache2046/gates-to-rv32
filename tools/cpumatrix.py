#!/usr/bin/env python3
"""cpumatrix —— “错误 × 防线”矩阵：把 cpu/bugs/ 里每个只改了一处的处理器，交给五道防线各跑一遍。

用法：python3 tools/cpumatrix.py --core rv32_single|rv32_pipe [--depth N] [--json] [--only 名字,名字]
在哪个目录运行都可以。每一格都是一次真实的 make；整张表要几分钟。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "book"))
from env import tool_env  # noqa: E402

BUGS = {
    "rv32_single": [
        ("lsu__lh", "1", "`lh` 的符号扩展看错了位"),
        ("rv32_single__bge", "2", "`bge` 用成了无符号比较"),
        ("decoder__srai", "3", "`srai` 被当成 `srli`"),
        ("rv32_single__jalr", "4", "`jalr` 没把目标最低位清零"),
        ("decoder__sltiu", "5", "立即数运算误看了第 30 位"),
        ("rv32_single__retx0", "6", "只错在退休口：写 `x0` 也报告了数据"),
    ],
    "rv32_pipe": [
        ("rv32_pipe__fwdprio", "A", "两级都能转发时选了旧的"),
        ("rv32_pipe__loaduse2", "B", "取数后使用：只查了 `rs1`"),
        ("rv32_pipe__flush1", "C", "冲刷只作废了一条"),
        ("rv32_pipe__storefwd", "D", "存数的数据没走转发"),
        ("rv32_pipe__bypass", "E", "寄存器堆不能同拍先写后读"),
        ("rv32_pipe__stallpc", "F", "停顿时 PC 没停住"),
        ("rv32_pipe__fwdx0", "G", "把写 `x0` 的结果也转发了"),
    ],
    "rv32_core": [
        ("rv32_core__storetrap", "T1", "陷入的那一拍照样写了存储器"),
        ("rv32_core__flushex", "T2", "陷入时漏掉了 EX 段的指令"),
        ("rv32_core__mepc", "T3", "`mepc` 记错了指令"),
        ("csr__mret", "T4", "`mret` 没恢复中断开关"),
        ("rv32_core__irqwb", "T5", "被中断顶掉的指令仍算执行过"),
        ("rv32_core__csrstall", "T6", "CSR 指令后没有停顿"),
    ],
}
FV_DEPTH = {"rv32_single": 6, "rv32_pipe": 12, "rv32_core": 12}

# (列标题, make 目标, 找“第一处失败”的正则, 显示格式)
METHODS = [
    ("示例程序 / 只比停机状态", "run-all", r"FAIL  (\w+)", "{0}"),
    ("官方测试 / 程序自判", "riscv-tests SELFCHECK=1", r"FAIL  (\w+) +\S", "{0}"),
    ("示例程序 / 逐条对拍", "cosim-all", r"FAIL  (\w+)：第 (\d+) 条", "{0} 第 {1} 条"),
    ("随机指令流 / 逐条对拍", "random", r"FAIL  种子 (\d+)：第 (\d+) 条", "种子 {0} 第 {1} 条"),
    ("形式验证", "fv", r"failed assertion fv_core\.(\w+)", "{0}"),
]
# 带陷入的核：示例程序里有靠中断时刻的，只比停机状态没有意义；换成“带中断的随机指令流”
METHODS_TRAPS = [
    METHODS[2],
    METHODS[1],
    METHODS[3],
    ("随机指令流加中断 / 逐条对拍", "random-irq", r"FAIL  种子 (\d+)：第 (\d+) 条", "种子 {0} 第 {1} 条"),
    METHODS[4],
]


def methods(core: str) -> list:
    return METHODS_TRAPS if core == "rv32_core" else METHODS


def one(core: str, bug: str, target: str, pat: str, fmt: str, depth: int) -> dict:
    cmd = f"make -s {target} CORE={core} BUG={bug}" + (f" DEPTH={depth}" if target == "fv" else "")
    t = time.time()
    run = subprocess.run(cmd, shell=True, cwd=ROOT / "cpu", capture_output=True, text=True, env=tool_env())
    out = run.stdout + run.stderr
    cell = {"cmd": cmd, "caught": run.returncode != 0, "how": "", "secs": round(time.time() - t, 1)}
    if run.returncode:
        m = re.search(pat, out)
        hung = re.search(r"\*\*\* \[(?:run|cosim)-(\w+)\]", out) if "超时" in out else None
        if m:
            cell["how"] = fmt.format(*m.groups())
        elif hung:
            cell["how"] = f"{hung.group(1)} 不停机"
        elif "超时" in out or "没有停机" in out:
            cell["how"] = "不停机"
        elif "响应了中断" in out:
            cell["how"] = "关中断时响应了中断"
        else:
            cell["how"] = "?"
            cell["tail"] = out[-400:]
    return cell


def matrix(core: str, depth: int | None = None, only: list[str] | None = None) -> list[dict]:
    rows = []
    for bug, no, what in BUGS[core]:
        if only and bug not in only and no not in only:
            continue
        cells = [one(core, bug, target, pat, fmt, depth or FV_DEPTH[core]) for _, target, pat, fmt in methods(core)]
        rows.append({"bug": bug, "no": no, "what": what, "cells": cells})
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="错误 × 防线")
    ap.add_argument("--core", default="rv32_single", choices=sorted(BUGS))
    ap.add_argument("--depth", type=int)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    rows = matrix(a.core, a.depth, [t for t in a.only.split(",") if t])
    if a.json:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    for row in rows:
        print(f"{row['no']}  {row['bug']}：{row['what'].replace('`', '')}")
        for (title, *_), cell in zip(methods(a.core), row["cells"]):
            mark = ("抓到  " + cell["how"]) if cell["caught"] else "漏掉"
            print(f"      {title:<16} {mark}   （{cell['secs']} 秒）")
            if "tail" in cell:
                print("        " + cell["tail"].replace("\n", "\n        "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
