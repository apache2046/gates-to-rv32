#!/usr/bin/env python3
"""“错误 × 防线”：把 bugs/ 里每一份改坏的流水线交给每一道防线各跑一遍（make matrix 调用）。

用法：python3 -B matrix.py [--only A,G] [--checks run,fv] [--json] [--fresh]
每一格都是一次真实的 make，各用各的目录，互不干扰；同时跑几个由环境变量 JOBS 决定（默认 2）。源文件没有变的格子直接用上次的结果（build/matrix.json）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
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
    ("fwdprio", "A", "两段都能给时，选了旧的那一份"),
    ("loaduse2", "B", "load-use 的检测只看了 `rs1`"),
    ("flush1", "C", "flush 只作废了 IF 里的那条"),
    ("storefwd", "D", "存数要写的值没有走 forwarding"),
    ("bypass", "E", "寄存器堆不能同一个周期先写后读"),
    ("stallpc", "F", "stall 时 PC 没有停住"),
    ("fwdx0", "G", "把写 `x0` 的结果也送了出去"),
    ("nobubble", "H", "stall 时没有往 EX 塞 bubble"),
    ("deadjump", "I", "作废了的跳转照样改 PC"),
    ("ghost", "J", "作废了的指令照样写寄存器"),
    ("slow1", "S1", "见到取数指令就 stall"),
    ("slow2", "S2", "分支不成立也作废两条"),
]
# 名字：(列标题, make 的目标, 从输出里找“怎样抓到的”)
CHECKS = {
    "run": ("示例程序，只比停机状态", "run-all"),
    "official": ("官方测试，程序自判", "rvtests SELFCHECK=1"),
    "cosim": ("示例程序，逐条对照", "cosim-all"),
    "random": ("随机程序，逐条对照", "random"),
    "fv": ("形式验证", "fv"),
    "inv": ("不变量，归纳", "inv"),
    "perf": ("账本", "perf"),
}


PROGS = re.search(r"^PROGS\s*=\s*(.*)$", (HERE / "Makefile").read_text(encoding="utf-8"), re.M).group(1).split()


def how(check: str, out: str) -> str:
    """失败的输出 → 一句话。"""
    def find(rx):
        return re.search(rx, out)
    hung = find(r"\*\*\* \[(?:run|cosim)-(\w+)\]") if "超时" in out else None
    if hung:
        return f"`{hung.group(1)}` 停不下来"
    m = {"run": r"FAIL  (\w+)：停机时", "official": r"FAIL  指令测试（RTL）：(\d+) / (\d+) 通过，失败的是 (.+)", "cosim": r"FAIL  (\w+)：第 (\d+) 条",
         "random": r"FAIL  种子 (\d+)：第 (\d+) 条", "fv": r"被违反的断言 ([\w、]+)（(\d+) s）", "inv": r"FAIL  .*?：([\w、]+) 不成立", "perf": r"FAIL  (\S.*)"}[check]
    m = find(m)
    if not m and check == "cosim" and find(r"FAIL  (\w+)：停机时"):       # 记录一条不差，寄存器却不对：有人在退休记录之外写了寄存器
        return f"`{find(r'FAIL  (.+?)：停机时').group(1)}` 停机时的寄存器"
    if not m:
        return "停不下来" if "超时" in out or "没有停机" in out else "?"
    if check == "run":
        return f"`{m.group(1)}`"
    if check == "official":
        names = m.group(3).split()
        return f"{int(m.group(2)) - int(m.group(1))} 个不过" + (f"：`{names[0]}`" if len(names) == 1 else "")
    if check == "cosim":
        return f"`{m.group(1)}` 第 {m.group(2)} 条"
    if check == "random":
        return f"种子 {m.group(1)} 第 {m.group(2)} 条"
    if check in ("fv", "inv"):
        return "`" + m.group(1).split("、")[0] + "`"
    slower = len(re.findall(r"^FAIL  变慢了", out, re.M))
    return f"{slower} 行变慢" if slower else "移动不合规则"


def essence(p: Path) -> bytes:
    """算钥匙用的内容：Verilog 去掉注释和空白，改几句注释不必重跑；别的文件原样。"""
    if not p.exists():
        return b""
    if p.suffix not in (".sv", ".svh"):
        return p.read_bytes()
    return re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", p.read_text(encoding="utf-8"))).encode()


def key(bug: str, target: str) -> str:
    """只算这道防线真正用到的文件：形式验证和不变量与汇编器、模拟器、示例程序都无关，那些文件改了不必重跑。"""
    h = hashlib.sha256((target + " FVDEPTH=12" * (target == "fv")).encode())
    tb, tools = ROOT / "cpu/tb", ROOT / "tools"
    files = [HERE / f"bugs/core_pipe__{bug}.sv", *sorted((ROOT / "cpu/common").glob("*.sv")), ROOT / ".tools/oss-cad-suite/VERSION"]
    if target == "fv":
        files += [tb / "fv_core.sv", tb / "rv_spec.sv", tb / "fv.py"]
    elif target == "inv":
        files += [HERE / "pipe_inv.svh", HERE / "inv.py"]
    else:
        files += [tb / "machine.sv", tb / "tb_cpu.sv", *(tools / f"{n}.py" for n in ("rvasm", "rvsim", "rvgen", "rvcheck", "rvtests"))]
        files += [next(p for p in (HERE / f"prog/{n}.s", ROOT / f"cpu/prog/{n}.s") if p.exists()) for n in PROGS]
    if target == "perf":
        files += [HERE / "pipeview.sv", HERE / "cpi_base.json", tools / "pipeview.py", tools / "pipestat.py"]
    for f in files:
        h.update(f.name.encode() + essence(f))
    return h.hexdigest()[:20]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--checks", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args()
    (HERE / "build").mkdir(exist_ok=True)
    store, lock = HERE / "build/matrix.json", threading.Lock()
    done = json.loads(store.read_text(encoding="utf-8")) if store.exists() and not a.fresh else {}
    only, checks = set(filter(None, a.only.split(","))), [c for c in CHECKS if not a.checks or c in a.checks.split(",")]
    bugs = [b for b in BUGS if not only or b[0] in only or b[1] in only]

    def cell(job):
        bug, check = job
        target = CHECKS[check][1]
        k = key(bug, target)
        if k in done:
            return done[k]
        t = time.time()
        cmd = ["make", "-s", *target.split(), f"BUG=core_pipe__{bug}", f"B=build/m_{bug}_{check}"]
        p = subprocess.run(cmd, cwd=HERE, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
        res = {"caught": p.returncode != 0, "how": how(check, out) if p.returncode else "", "secs": round(time.time() - t, 1)}
        if res["how"] == "?":
            res["tail"] = out[-600:]
        with lock:
            done[k] = res
            store.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
        return res

    jobs = [(b[0], c) for b in bugs for c in checks]
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "2"))) as pool:
        got = dict(zip(jobs, pool.map(cell, jobs)))
    rows = [{"bug": b, "no": no, "what": what, "cells": {c: got[b, c] for c in checks}} for b, no, what in bugs]
    if a.json:
        print(json.dumps({"checks": {c: CHECKS[c][0] for c in checks}, "rows": rows}, ensure_ascii=False))
        return 0
    for r in rows:
        print(f"{r['no']:<3}{r['what'].replace('`', '')}（core_pipe__{r['bug']}）")
        for c in checks:
            x = r["cells"][c]
            print(f"     {'抓到' if x['caught'] else '漏掉'}  {CHECKS[c][0]}" + (f"：{x['how'].replace('`', '')}" if x["how"] else "") + (f"\n{x['tail']}" if "tail" in x else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
