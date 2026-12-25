#!/usr/bin/env python3
"""故意把内核改错，看哪些测试抓得到。每一种错误配每一个测试程序，都在指令集模拟器上跑。

    python3 kernel/torture.py            打印表格（一两分钟）
    python3 kernel/torture.py --json     给网页用
    python3 kernel/torture.py --check    make check 用：每种错误至少被一个测试抓到，没有错误的内核全部通过，
                                         几个演示程序该出错的要出错
    python3 kernel/torture.py lost t5    只跑名字里有这些字的
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

SOC = Path(__file__).absolute().parents[1]
MAX = "ISSOPT=--max 5000000000"
SHORT = "ISSOPT=--max 60000000"

# 编号、换上哪份文件（或者怎样编译）、错在哪里
BUGS = [
    ("—", [], "没有改错的内核"),
    ("B1", ["BUG=switch__s11"], "换人时忘了 s11"),
    ("B2", ["BUG=entry__t5"], "trap 入口忘了 t5"),
    ("B3", ["BUG=entry__mepc"], "返回前没有恢复 mepc"),
    ("B4", ["BUG=entry__mstatus"], "返回前没有恢复 mstatus"),
    ("B5", ["BUG=entry__early"], "寄存器还没取完就开中断"),
    ("B6", ["BUG=kernel__nolock"], "动就绪队列时没有关中断"),
    ("B7", ["BUG=sync__lost"], "先看 count，后关中断"),
    ("B8", ["BUG=sync__keep"], "放锁时没有还优先级"),
    ("B9", ["DEFS=-DSHARED="], "和中断共用的变量忘了 volatile"),
]
# 名字、make 的参数
TESTS = [
    ("ksched", ["iss-ksched", SHORT]),
    ("stress10", ["iss-kstress", "NOCHECK=1", SHORT]),
    ("check10", ["iss-kstress", SHORT]),
    ("check1000", ["iss-kstress", MAX]),
    ("ksweep", ["iss-ksweep", SHORT]),
]
# 演示程序里故意出错的那几种。名字，make 的参数，返回 0 吗，输出里要有什么
DEMOS = [
    ("kover：记号被踩掉，当场停下", ["run-kover"], False, r"panic in task deep, tick \d+: stack overflow"),
    ("kover：不看记号，倒下的是别人", ["run-kover", "DEFS=-DNO_CANARY"], False, r"exception \d+ in task victim"),
    ("kover：记号被整个跳过去", ["run-kover", "DEFS=-DLAZY"], False, r"exception \d+ in task victim"),
    ("kpreempt：忘了 mepc", ["run-kpreempt", "BUG=preempt_entry__mepc", "PLUS=--max 1M"], False, r"没有停机"),
    ("kuser：内核相信用户给的指针", ["run-kuser", "DEFS=-DTRUST_USER"], False, r"exception 5 in task hole at"),
    ("kprint：不拿锁，字搅在一起", ["run-kprint"], True, r"^(?!(this is line \d of task [AB]\n){6})"),
    ("kprint：先拿锁再打印", ["run-kprint", "DEFS=-DLOCK=1"], True, r"^(this is line \d of task [AB]\n){6}"),
]


def make(args: list[str]) -> tuple[int, str]:
    defs = " ".join(a[5:] for a in args if a.startswith("DEFS="))       # 两处都给了 DEFS 的，合成一个
    args = [a for a in args if not a.startswith("DEFS=")] + ([f"DEFS={defs}"] if defs else [])
    p = subprocess.run(["make", "-s", *args], cwd=SOC, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def symptom(rc: int, out: str) -> str:
    """从输出里看它是怎样露馅的；没有露馅就是空的"""
    if m := re.search(r"panic in task \w+, tick \d+: check: (.+)", out):
        return "检查：" + {"interrupts are on": "中断开着", "a borrowed priority": "优先级不对", "a task waits for": "有货却在等", "a mutex": "锁的主人不对"}.get(
            next((k for k in ("interrupts are on", "a borrowed priority", "a task waits for", "a mutex") if m[1].startswith(k)), ""), "队列坏了")
    if re.search(r"a register changed", out):
        return "寄存器变了"
    if m := re.search(r"exception (\d+)", out):
        return f"异常 {m[1]}"
    if m := re.search(r"positions, (\d+) of them lose", out):
        return f"{m[1]} 处丢了唤醒" if int(m[1]) else ""
    if m := re.search(r"FAIL  \w+: ([^:]+):", out):
        return "账不对"
    if "panic" in out:
        return "内核停机"
    return "" if rc == 0 else "停不下来"


def matrix(only: list[str]) -> list[dict]:
    rows = []
    for ident, how, what in BUGS:
        if only and not any(o in " ".join([ident, *how]) for o in only):
            continue
        cells = {}
        for name, args in TESTS:
            if name in ("ksched", "ksweep") and how and how[0].startswith("DEFS"):
                cells[name] = "—"                                       # 这个错误在 kstress.c 里，别的程序没有这个变量
                continue
            if name == "check1000" and cells.get("check10"):
                cells[name] = "同左"                                    # 10 轮就抓到的，不用再跑 1000 轮
                continue
            rc, out = make([*args, *(["DEFS=-DROUNDS=1000"] if name == "check1000" else []), *how])
            if re.search(r"\berror: |undefined reference", out):
                sys.exit(out)
            cells[name] = symptom(rc, out)
        rows.append({"id": ident, "how": how[0] if how else "", "what": what, "cells": cells})
        if "--json" not in sys.argv:
            print(f"{ident:<3} {what}", flush=True)
            for name, text in cells.items():
                print(f"      {name:<10} {text or '通过，没有发现'}", flush=True)
    return rows


def main() -> int:
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    rows = matrix(only)
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False))
        return 0
    if "--check" not in sys.argv:
        return 0
    bad = 0
    for r in rows:
        caught = [t for t, s in r["cells"].items() if s and s != "—"]
        if (r["id"] == "—") == bool(caught):
            bad += 1
            print(f"FAIL  {r['id']} {r['what']}：" + (f"被 {caught} 报错" if caught else "没有一个测试抓得到"))
    for name, args, good, want in DEMOS:
        rc, out = make(args)
        ok = (rc == 0) == good and re.search(want, out) is not None
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}", flush=True)
        if not ok:
            print(out)
    print("FAIL  kernel" if bad else f"PASS  kernel：{len(rows) - 1} 种错误全部抓到")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
