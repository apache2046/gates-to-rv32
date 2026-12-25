#!/usr/bin/env python3
"""“错误 × 防线”：把 bugs/ 里每一份改坏的处理器交给每一道防线各跑一遍（make matrix 调用）。

用法：python3 -B matrix.py [--only T4,T8] [--checks irq,fvirq] [--json] [--fresh]
      python3 -B matrix.py --quick       不填整张表：每个错误从快的防线试起，被抓到就换下一个；有一个谁也抓不到就算失败
每一格都是一次真实的 make，各用各的目录，互不干扰；同时跑 2 个（--jobs）。源文件没有变的格子直接用上次的结果（build/matrix.json）；
改了 Makefile 里的深度、程序个数之类，要加 --fresh。
第一行是没有改坏的处理器：它必须每一道都通过，否则“抓到”两个字说明不了什么。
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from env import tool_env  # noqa: E402

BUGS = [
    ("", "—", "没有改坏的处理器"),
    ("core_trap__storetrap", "T1", "进 trap 的那个周期，存数照样写了存储器"),
    ("core_trap__flushex", "T2", "进 trap 时，EX 段的那条没有作废"),
    ("core_trap__mepc", "T3", "`mepc` 记成了后一条指令的地址"),
    ("csr__mret", "T4", "`mret` 没有恢复中断开关"),
    ("core_trap__irqwb", "T5", "被中断顶掉的指令仍算执行过"),
    ("core_trap__csrstall", "T6", "CSR 的结果紧跟着用时没有 stall"),
    ("csr__vector", "T7", "向量模式下，异常也按编号跳"),
    ("csr__prio", "T8", "两种中断一起来时，先响应了定时器"),
    ("core_trap__instret", "T9", "`minstret` 把引发异常的指令也数了"),
    ("core_trap__irqload", "T10", "进 trap 的那个周期，取数照样读了总线"),
    ("core_trap__late", "T11", "MEM 段是取数时不响应中断"),
]
# 名字：(列标题, make 的目标和变量)
CHECKS = {
    "ui": ("官方测试 rv32ui", ["rvtests"]),
    "random": ("随机程序，没有中断", ["random", "GENFLAGS=--no-traps"]),
    "traps": ("随机程序，有异常", ["random"]),
    "irq": ("随机程序，有异常和中断", ["random", "GENFLAGS=--inject 37"]),
    "mi": ("官方 rv32mi 和 `irq_clint`", ["rvtests", "MAP=platform", "TESTS=--suite rv32mi,course --skip irq_plic"]),
    "fv": ("形式验证，不取 SYSTEM", ["fv"]),
    "fvirq": ("形式验证，什么都取", ["fv-irq"]),
}


def how(out: str) -> str:
    """失败的输出 → 一句话：在哪里露的馅。"""
    if m := re.search(r"被违反的断言 ([\w、]+)", out):
        return "`" + m.group(1).split("、")[0] + "`"
    if m := re.search(r"FAIL  指令测试（RTL）：(\d+) / (\d+) 通过，失败的是 (.+)", out):
        names, n = m.group(3).split(), int(m.group(2)) - int(m.group(1))
        return f"`{names[0]}`" if n == 1 else f"`{names[0]}` 等 {n} 个"
    if m := re.search(r"FAIL  种子 (\d+)：第 (\d+) 条", out):
        return f"种子 {m.group(1)} 第 {m.group(2)} 条"
    if m := re.search(r"FAIL  种子 (\d+)：停机时", out):
        return f"种子 {m.group(1)} 停机时"
    if m := re.search(r"FAIL  种子 (\d+)：", out):
        return f"种子 {m.group(1)} 停不下来"
    return "?"


def key(bug: str, args: list[str]) -> str:
    h = hashlib.sha256("\0".join(args).encode())
    files = [HERE / f"bugs/{bug}.sv"] if bug else []
    files += [HERE / "csr.sv", HERE / "core_trap.sv", ROOT / ".tools/oss-cad-suite/VERSION", *sorted((ROOT / "cpu/common").glob("*.sv"))]
    tb = ROOT / "cpu/tb"
    if args[0].startswith("fv"):                                # 形式验证只和电路、环境、规范有关
        files += [tb / "fv.py", tb / "rv_spec.sv", HERE / "fv_trap.sv" if args[0] == "fv-irq" else tb / "fv_core.sv"]
    else:
        files += [tb / "tb_cpu.sv", tb / "machine.sv"] + [ROOT / "tools" / f"{n}.py" for n in ("rvasm", "rvsim", "rvgen", "rvcheck", "rvtests")]
        if args[0] == "rvtests":
            files += sorted((ROOT / "cpu/tests/course").glob("*.s")) + sorted((ROOT / "cpu/tests/hex").rglob("*.hex"))
    for f in files:
        h.update(f.name.encode() + (f.read_bytes() if f.exists() else b""))
    return h.hexdigest()[:20]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--checks", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    (HERE / "build").mkdir(exist_ok=True)
    store, lock = HERE / "build/matrix.json", threading.Lock()
    done = json.loads(store.read_text(encoding="utf-8")) if store.exists() and not a.fresh else {}
    checks = [c for c in CHECKS if not a.checks or c in a.checks.split(",")]
    bugs = [b for b in BUGS if not a.only or b[1] in a.only.split(",") or not b[0]]

    def cell(job):
        bug, check = job
        args = CHECKS[check][1]
        k = key(bug, args)
        if k in done:
            return done[k]
        t = time.time()
        cmd = ["make", "-s", *args, f"B=build/m_{bug or 'good'}_{check}"] + ([f"BUG={bug}"] if bug else [])
        p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
        res = {"caught": p.returncode != 0, "how": how(out) if p.returncode else "", "secs": round(time.time() - t, 1)}
        if res["how"] == "?":
            res["tail"] = out[-900:]
        with lock, open(HERE / "build/matrix.lock", "w") as f:       # 可能有几个 matrix.py 同时在算：先锁住，合并，再写
            fcntl.flock(f, fcntl.LOCK_EX)
            if store.exists():
                done.update(json.loads(store.read_text(encoding="utf-8")))
            done[k] = res
            store.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
        return res

    if a.quick:
        def first(b):
            return next(((c, r["how"]) for c in ("irq", "mi", "fvirq") if (r := cell((b[0], c)))["caught"]), None)
        with ThreadPoolExecutor(a.jobs) as pool:
            hit = list(pool.map(first, BUGS[1:]))
        for (_, no, what), h in zip(BUGS[1:], hit):
            print(f"{'抓住了' if h else 'FAIL  没有人抓到'} {no:<4}{what.replace('`', '')}" + (f"：{CHECKS[h[0]][0].replace('`', '')}，{h[1].replace('`', '')}" if h else ""))
        return 0 if all(hit) else 1

    jobs = [(b[0], c) for c in checks for b in bugs]
    with ThreadPoolExecutor(a.jobs) as pool:
        got = dict(zip(jobs, pool.map(cell, jobs)))
    rows = [{"bug": b, "no": no, "what": what, "cells": {c: got[b, c] for c in checks}} for b, no, what in bugs]
    false = [CHECKS[c][0] for c in checks if got["", c]["caught"]]
    if a.json:
        print(json.dumps({"checks": {c: CHECKS[c][0] for c in checks}, "rows": rows}, ensure_ascii=False))
        return 1 if false else 0
    for r in rows:
        print(f"{r['no']:<4}{r['what'].replace('`', '')}" + (f"（{r['bug']}）" if r["bug"] else ""))
        for c in checks:
            x = r["cells"][c]
            word = ("抓到" if x["caught"] else "漏掉") if r["bug"] else ("误报" if x["caught"] else "通过")
            print(f"      {word}  {CHECKS[c][0].replace('`', '')}" + (f"：{x['how'].replace('`', '')}" if x["how"] else "") + f"  [{x['secs']} s]" + (f"\n{x['tail']}" if "tail" in x else ""))
    n = sum(any(x["caught"] for x in r["cells"].values()) for r in rows if r["bug"])
    print(f"{n} / {len(rows) - 1} 个错误至少被一道防线抓到" + (f"；没有改坏的处理器却被这几道误报：{'、'.join(false)}" if false else "；没有改坏的处理器每一道都通过"))
    return 1 if false or n < len(rows) - 1 else 0


if __name__ == "__main__":
    sys.exit(main())
