#!/usr/bin/env python3
"""从 trapview.sv 的逐周期记录里算中断的时间账。

用法：
    python3 irqtime.py one  build/tick.pipe build/tick.sym [--nth 1] [--json]     一次中断：每个周期 MEM 段里是谁，谁花了多久
    python3 irqtime.py wait build/*.pipe [--json]                                很多次中断：从请求到响应等了几个周期，分成几种情形
    python3 irqtime.py levels build/nest.pipe build/nest.trace [--json]          谁在什么时候占着处理器：主程序、handler、handler 里的 handler

记账的办法：异常和中断都在 MEM 段见分晓，所以就站在 MEM 段看。每个周期那里要么有一条指令，要么是 bubble，
每个周期只属于一件事，加起来不多不少。handler 里的指令按标号分段：标号写在汇编里（save、which、work、restore）。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def read(path: str) -> list[dict]:
    """每个周期一项：t 周期，valid / pc 是 MEM 段，req 是三位请求（外部、定时器、软件），mie 总开关，irq 响应中断，exc 引发异常，mret 返回。"""
    out = []
    for line in Path(path).read_text(encoding="utf-8").split("\n"):
        w = line.split()
        if not line or "IQ" not in w or len(w) < w.index("IQ") + 5:
            continue
        m, q = w.index("MEM"), w.index("IQ")
        out.append({"t": int(w[0]), "valid": w[m + 1] == "1", "pc": int(w[m + 2], 16), "req": w[q + 1], "mie": w[q + 2] == "1",
                    "irq": w[w.index("TR") + 1][1] == "1", "exc": w[q + 3] == "1", "mret": w[q + 4] == "1"})
    return out


def one(cycles: list[dict], symbols: dict[str, int], nth: int) -> dict:
    """第 nth 次中断的账：[{"name", "from", "to"}]，首尾相接，从请求来到主程序的那条指令重新走到 MEM。"""
    index = [i for i, c in enumerate(cycles) if c["irq"]]
    if len(index) < nth:
        raise SystemExit(f"记录里只有 {len(index)} 次中断")
    hit = index[nth - 1]
    start = hit
    while start > 0 and cycles[start - 1]["req"] != "000" and cycles[start - 1]["mie"]:
        start -= 1
    marks = sorted((addr, name) for name, addr in symbols.items() if name in ("save", "which", "work", "restore", "vector"))

    def phase(pc: int) -> str:
        name = "handler"
        for addr, label in marks:
            if pc >= addr:
                name = label
        return name
    parts = [{"name": "wait", "from": cycles[start]["t"], "to": cycles[hit]["t"] - 1}] if start < hit else []
    parts.append({"name": "enter", "from": cycles[hit]["t"], "to": cycles[hit]["t"]})
    back = None
    for c in cycles[hit + 1:]:
        if back is not None and c["valid"]:                     # 主程序的指令又走到了 MEM
            parts[-1]["to"] = c["t"] - 1
            around = [d for d in cycles if cycles[start]["t"] - 4 <= d["t"] <= c["t"] + 4]
            return {"parts": parts, "pc": cycles[hit]["pc"], "back": c["pc"], "enter": cycles[hit]["t"], "again": c["t"], "request": cycles[start]["t"],
                    "signals": [[d["t"], int(d["req"][1]), int(d["mie"])] for d in around]}
        name = parts[-1]["name"] if not c["valid"] else "return" if c["mret"] else phase(c["pc"])
        if name != parts[-1]["name"]:
            parts[-1]["to"] = c["t"] - 1
            parts.append({"name": name, "from": c["t"], "to": c["t"]})
        if c["mret"]:
            back = c["t"]
    raise SystemExit("这次中断还没有返回，记录就结束了")


WORDS = {"wait": ("等待", "请求已经来了，MEM 段还是 bubble：没有可以借位置的指令"),
         "enter": ("硬件", "响应：改四个 CSR 和 pc，作废四条；handler 的第一条从 IF 走到 MEM"),
         "vector": ("handler", "向量表里的那条跳转指令"),
         "save": ("handler", "保存现场"), "which": ("handler", "看清是哪一种中断"), "work": ("handler", "干正事"),
         "restore": ("handler", "恢复现场"), "return": ("硬件", "mret：恢复 MIE 和 pc，作废三条；主程序的指令从 IF 走到 MEM"), "handler": ("handler", "")}


def show_one(d: dict) -> None:
    print("周期        多久  谁        做什么")
    for p in d["parts"]:
        who, what = WORDS[p["name"]]
        n = p["to"] - p["from"] + 1
        span = f"{p['from']}" if n == 1 else f"{p['from']} – {p['to']}"
        print(f"{span:<10}  {n:>3}   {who:<{8 - (0 if who.isascii() else len(who))}}  {what}")
    hw = sum(p["to"] - p["from"] + 1 for p in d["parts"] if p["name"] in ("enter", "return"))
    all_ = d["again"] - d["enter"]
    print(f"被打断的指令在 0x{d['pc']:x}：第 {d['enter']} 个周期被顶掉，第 {d['again']} 个周期重新走到 MEM。")
    print(f"主程序一共停了 {all_} 个周期：硬件 {hw} 个，handler {all_ - hw} 个")


def waits(files: list[str]) -> dict:
    """每次中断从“请求在、开关也开着”到响应等了几个周期；以及请求来的时候开关关着的有多少次、等了多久。"""
    ready, masked, first = Counter(), [], Counter()
    for f in files:
        cs = read(f)
        since = None                                            # 请求从哪个周期开始
        opened = None                                           # 从哪个周期开始两道开关都开着
        for i, c in enumerate(cs):
            if c["req"] == "000":
                since = opened = None
                continue
            since = c["t"] if since is None else since
            if c["mie"]:
                opened = c["t"] if opened is None else opened
            else:
                opened = None
            if c["irq"]:
                if opened == since:
                    ready[c["t"] - since] += 1
                else:
                    masked.append(c["t"] - since)
                nxt = next((d["t"] for d in cs[i + 1:i + 40] if d["valid"]), None)
                if nxt is not None:
                    first[nxt - c["t"]] += 1
                since = opened = None
    return {"ready": dict(sorted(ready.items())), "masked": sorted(masked), "enter": dict(sorted(first.items()))}


def show_waits(d: dict) -> None:
    n = sum(d["ready"].values())
    print(f"请求来的时候开关开着：{n} 次")
    for k, v in d["ready"].items():
        print(f"    等 {k} 个周期  {v:>6} 次  {100 * v / n:5.1f} %")
    m = d["masked"]
    if m:
        print(f"请求来的时候开关关着（正在 handler 里，或者程序自己关了）：{len(m)} 次，等了 {m[0]} – {m[-1]} 个周期，中位数 {m[len(m) // 2]}")
    print("从响应到 handler 的第一条走到 MEM：" + "，".join(f"{k} 个周期 {v} 次" for k, v in d["enter"].items()))


CAUSE = {11: "外部中断", 7: "定时器中断", 3: "软件中断", 0: "异常"}


def levels(cycles: list[dict], trace: list[str]) -> dict:
    """谁在什么时候占着处理器：每一层 handler 从响应到 mret 是一段；还有串口上每个字符是哪个周期写出去的，请求和响应各在哪个周期。"""
    parts, stack, asked, served = [], [("主程序", 0)], {}, []
    parts.append({"who": "主程序", "level": 0, "from": cycles[0]["t"], "to": cycles[0]["t"]})
    chars = [(int(w[0], 16), chr(int(w[6], 16) & 255)) for w in (t.split() for t in trace) if len(w) > 6 and w[4] == "10000000" and w[5] != "0"]
    out = []
    for c in cycles:
        parts[-1]["to"] = c["t"]
        for bit, n in ((0, 11), (1, 7), (2, 3)):                # 请求从什么时候开始；撤掉以后重新算
            if c["req"][bit] == "1":
                asked.setdefault(n, c["t"])
            else:
                asked.pop(n, None)
        if chars and c["valid"] and c["pc"] == chars[0][0] and not c["irq"]:
            out.append([c["t"], chars.pop(0)[1]])
        if c["irq"] or c["exc"] or c["mret"]:
            if c["mret"]:
                stack.pop()
            else:
                n = next(k for bit, k in ((0, 11), (2, 3), (1, 7)) if c["req"][bit] == "1") if c["irq"] else 0
                stack.append((CAUSE[n], len(stack)))
                if n:
                    served.append({"who": CAUSE[n], "asked": asked[n], "served": c["t"]})
            parts.append({"who": stack[-1][0], "level": stack[-1][1], "from": c["t"] + 1, "to": c["t"] + 1})
    return {"parts": parts, "uart": out, "served": served, "cycles": cycles[-1]["t"]}


def show_levels(d: dict) -> None:
    for p in d["parts"]:
        print(f"第 {p['from']:>3} – {p['to']:>3} 个周期  {'　　' * p['level']}{p['who']}" + (" handler" if p["level"] else ""))
    for s in d["served"]:
        print(f"{s['who']}：第 {s['asked']} 个周期请求，第 {s['served']} 个周期响应，等了 {s['served'] - s['asked']} 个周期")
    print("串口：" + "，".join(f"第 {t} 个周期 {c}" for t, c in d["uart"]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["one", "wait", "levels"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--nth", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.what == "one":
        d = one(read(a.files[0]), json.loads(Path(a.files[1]).read_text(encoding="utf-8")), a.nth)
        print(json.dumps(d, ensure_ascii=False)) if a.json else show_one(d)
    elif a.what == "levels":
        d = levels(read(a.files[0]), Path(a.files[1]).read_text(encoding="utf-8").split("\n"))
        print(json.dumps(d, ensure_ascii=False)) if a.json else show_levels(d)
    else:
        d = waits(a.files)
        print(json.dumps(d, ensure_ascii=False)) if a.json else show_waits(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
