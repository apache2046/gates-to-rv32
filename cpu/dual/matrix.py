#!/usr/bin/env python3
"""“错误 × 防线”：把 bugs/ 里每一份改坏的处理器交给每一道防线各跑一遍（make matrix 调用）。

用法：python3 -B matrix.py [--only A,G] [--checks dense,fv] [--json] [--fresh] [--jobs 2]
每一格都是一次真实的 make。同一个错误的几种仿真共用一个目录（build/m_名字），免得重复编译；形式验证各用各的。
处理器、测试台和要跑的程序都没有变的格子，直接用上次的结果（build/matrix.json，见 cachekey.py）。cpu/ooo 的 matrix.py 用的也是这里的 run()。
"""
from __future__ import annotations

import argparse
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
sys.path[:0] = [str(HERE), str(ROOT / "tools")]
import cachekey  # noqa: E402
from env import tool_env  # noqa: E402

# (文件名, 编号, 改坏了什么)。S 开头的只是变慢，结果都对
BUGS = [
    ("pair_rule__rs2", "A", "配对时只看了 `rs1` 要不要用前一条的结果"),
    ("core_dual__loaduse1", "B", "load-use 的检测漏了 1 号槽里的取数"),
    ("core_dual__fwdprio", "C", "一对写了同一个寄存器，forwarding 拿的是老的那条"),
    ("regfile2__order", "D", "一对写了同一个寄存器，寄存器堆里留下的是老的那条"),
    ("core_dual__hold", "E", "停着的时候，没有把 forwarding 来的操作数存下来"),
    ("core_dual__wrongpath", "F", "0 号槽猜错了方向，1 号槽的照样执行"),
    ("core_dual__redirprio", "G", "两个槽都说猜错了，听了新的那条"),
    ("core_dual__trapstore", "H", "0 号槽引发异常，1 号槽的存数照样写了存储器"),
    ("core_dual__trappc", "I", "1 号槽引发异常，`mepc` 记成了 0 号槽的地址"),
    ("core_dual__started", "J", "访存开始以后还能被中断顶掉"),
    ("core_dual__divirq", "K", "刚算完的除法会被中断顶掉"),
    ("core_dual__minstret", "L", "一对指令，`minstret` 只加 1"),
    ("iqueue__room", "M", "取指队列差一格就满时还往里放"),
    ("pair_rule__slowmem", "S1", "有一条访存就不配对"),
    ("core_dual__slowup", "S2", "1 号槽的分支不更新分支预测"),
]
SLOW = "VSFLAGS=--max\\ 1000000"
# 名字：(列标题, make 的目标, 是不是单独一个目录)
CHECKS = {
    "cosim": ("示例程序", "cosim-all", False),
    "official": ("官方测试", f"vsim-rvtests {SLOW}", False),
    "platform": ("官方测试：异常和中断", f"platform {SLOW}", False),
    "random": ("随机程序", f"vsim-random N=60 {SLOW}", False),
    "dense": ("随机程序，相关性加密", f"dense N=60 {SLOW}", False),
    "irq": ("随机程序，插入中断", f"irq N=60 {SLOW}", False),
    "model": ("周期模型", "model", False),
    "fv": ("形式验证", "fv", True),
}


def how(check: str, out: str) -> str:
    """失败的输出 → 一句话。"""
    if check == "fv":
        m = re.search(r"被违反的断言 ([\w、]+)", out)
        return f"`{m.group(1).split('、')[0]}`" if m else "?"
    if check == "model":
        m = re.search(r"FAIL  (\d+) 个程序里有 (\d+) 个对不上", out)
        return f"{m.group(2)} 个程序的周期数不对" if m else "?"
    if check == "cosim":
        m = re.search(r"FAIL  (\w+)：(第 \d+ 条|停机时)", out)
        return f"`{m.group(1)}`" + ("" if m.group(2)[0] == "停" else f" {m.group(2)}") if m else "停不下来" if "没有停机" in out or "超时" in out else "?"
    m = re.search(r"FAIL  (\d+) 个程序里有 (\d+) 个没有通过", out)
    if not m:
        return "?"
    first = re.search(r"FAIL  ([a-z]\w*)：(.*)", out)
    stuck = len(re.findall(r"还没有停机", out))
    n = int(m.group(2))
    if check in ("official", "platform") and n == 1:
        return f"`{first.group(1)}`" + ("停不下来" if stuck else "")
    return f"{n} 个{'停不下来' if stuck == n else '不过'}"


def keys(here: Path, bugs: list, checks: dict) -> dict[tuple[str, str], str]:
    """每一格的钥匙：这一格真正用到的东西。
    仿真：处理器、测试台、Makefile 里相关的那几行，还有要跑的程序和标准答案的指纹。形式验证用不到测试台，只看处理器和它自己的环境。"""
    mk = (here / "Makefile").read_text(encoding="utf-8")
    rules = re.findall(r"^(?:(?:PROGS|ISA|TRAPS|FVDEPTH|NOTHERE|PLATHEX|SMALLHEX|MODELFLAGS)\s*=.*|(?:platform|platform-run|dense|irq|model):.*\n(?:\t.*\n)+)", mk, re.M)
    rtl = sorted({*here.glob("*.sv"), *(ROOT / "cpu/dual").glob("*.sv"), *(ROOT / "cpu/common").glob("*.sv"), ROOT / ".tools/oss-cad-suite/VERSION"})     # cpu/ooo 也用这里的零件
    tb = {p for d in (here / "tb", ROOT / "cpu/dual/tb") for p in d.glob("*") if p.suffix in (".sv", ".cpp") or p.name == "fv.py"}
    formal = {p for p in tb if p.name.startswith(("fv", "any_"))}
    env = sorted(formal | {ROOT / "cpu/tb/rv_spec.sv", ROOT / "cpu/tb/fv.py"})
    bench = sorted((tb - formal) | {ROOT / "iss/lockstep.cpp", ROOT / "iss/lockstep.h"})

    def files(paths: list[Path]) -> str:
        return cachekey.sha(*(x for f in paths for x in (str(f.relative_to(ROOT)), f)))
    base = {True: cachekey.sha(*(r for r in rules if r.startswith("FVDEPTH")), files(rtl), files(env)), False: cachekey.sha(*rules, files(rtl), files(bench))}
    prints = cachekey.fingerprints(here, {c: v[1] for c, v in checks.items()})
    return {(b[0], c): cachekey.sha(base[bool(own)], "" if own else prints[c], target, here / f"bugs/{b[0]}.sv", here / "model.py" if c == "model" else "")
            for b in bugs for c, (_, target, own) in checks.items()}


def run(here: Path, bugs: list, checks: dict, argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    ap.add_argument("--checks", default="")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args(argv)
    (here / "build").mkdir(exist_ok=True)
    store, lock = here / "build/matrix.json", threading.Lock()
    done = json.loads(store.read_text(encoding="utf-8")) if store.exists() and not a.fresh else {}
    only, names = set(filter(None, a.only.split(","))), [c for c in checks if not a.checks or c in a.checks.split(",")]
    bugs = [b for b in bugs if not only or b[0] in only or b[1] in only]

    key = keys(here, bugs, checks)

    def cell(bug: str, check: str) -> dict:
        k = key[bug, check]
        if k in done:
            return done[k]
        target, own = checks[check][1].replace("\\ ", "\0").split(), checks[check][2]
        cmd = ["make", "-s", *(t.replace("\0", " ") for t in target), f"BUG={bug}", f"B=build/m_{bug}" + ("_" + check if own else "")]
        t = time.time()
        p = subprocess.run(cmd, cwd=here, env=tool_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = p.stdout.decode("utf-8", "replace")
        res = {"caught": p.returncode != 0, "how": how(check, out) if p.returncode else "", "secs": round(time.time() - t, 1)}
        if res["how"] == "?":
            res["tail"] = out[-800:]
        with lock:
            done[k] = res
            store.write_text(json.dumps(done, ensure_ascii=False), encoding="utf-8")
        return res

    # 一个错误的几种仿真排成一队，形式验证另排一队
    shared = [c for c in names if not checks[c][2]]
    jobs = [(b[0], shared) for b in bugs if shared] + [(b[0], [c]) for b in bugs for c in names if checks[c][2]]
    got: dict[tuple[str, str], dict] = {}

    def line(job):
        for c in job[1]:
            got[job[0], c] = cell(job[0], c)
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(line, jobs))
    rows = [{"bug": b, "no": no, "what": what, "cells": {c: got[b, c] for c in names}} for b, no, what in bugs]
    if a.json:
        print(json.dumps({"checks": {c: checks[c][0] for c in names}, "rows": rows}, ensure_ascii=False))
        return 0
    for r in rows:
        print(f"{r['no']:<3}{r['what'].replace('`', '')}（{r['bug']}）")
        for c in names:
            x = r["cells"][c]
            print(f"     {'抓到' if x['caught'] else '漏掉'}  {checks[c][0]}" + (f"：{x['how'].replace('`', '')}" if x["how"] else "") + f"  [{x['secs']} s]" + (f"\n{x['tail']}" if "tail" in x else ""))
    return 0


if __name__ == "__main__":
    sys.exit(run(HERE, BUGS, CHECKS))
