#!/usr/bin/env python3
"""把真实的程序跑一遍，记下每一次分支和跳转，再做几样统计。

    python3 brtrace.py mix  [程序 …]      分支占多少，成立多少，往回跳的和往前跳的各成立多少
    python3 brtrace.py bias [程序 …]      每一条分支有多“偏心”：写在程序里的同一条分支，每次的去向有多一致
    python3 brtrace.py show 程序 [N]      最常执行的 N 条分支，各自最近 40 次的去向
    python3 brtrace.py context 程序 [K]   最常执行的那条分支，按“前面 K 次分支的去向”分开统计
    加 --json 输出给画图脚本用的数据

程序是 cpu/bench 里的，rv32im，只记计时的那一段。记录放在 build/程序.br，第一行是执行了几条指令，以后每行一次转移：
    种类 指令的地址 目标的地址 跳没跳
种类：b 分支  j 跳转  c 调用函数  C 调用函数，地址在寄存器里  r 从函数返回  i 跳到寄存器里的地址（不是返回）
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
import rvsim  # noqa: E402
from env import iss_bin  # noqa: E402

START, STOP = "00102013", "00202013"                         # rt_start、rt_stop 的机器码
PROGRAMS = ["coremark", "dhrystone", "sort", "matmul", "fib", "list", "interp", "crc", "divide"]
LINKS = (1, 5)                                               # 放返回地址的寄存器：x1，有时是 x5


def kind(raw: int) -> tuple[str, int] | None:
    """(种类, 相对的目标)；不是转移指令返回 None。间接跳转的目标要看下一条才知道，先写 0"""
    i = rvsim.decode(raw)
    if i is None:
        return None
    if i.name in rvsim.BRANCHES:
        return "b", i.imm
    if i.name == "jal":
        return ("c" if i.rd in LINKS else "j"), i.imm
    if i.name == "jalr":
        return ("C" if i.rd in LINKS else "r" if i.rs1 in LINKS else "i"), 0
    return None


def record(name: str) -> Path:
    """跑一遍，写出 build/程序.br；程序没有变就用上次的"""
    elf = bench.build(name, "rv32im")
    out = HERE / "build" / f"{name}.br"
    if out.exists() and out.stat().st_mtime > max(elf.stat().st_mtime, Path(__file__).stat().st_mtime):
        return out
    out.parent.mkdir(exist_ok=True)
    lines = out.with_suffix(".lines")
    subprocess.run([str(iss_bin()), "--isa", "rv32im_zicsr_zifencei_zicntr", "--quiet", "--lines", str(lines), str(elf)], check=True, stdout=subprocess.DEVNULL)
    known: dict[str, tuple[str, int] | None] = {}
    rows, n, on, last = [], 0, False, None                   # last：上一条要是转移指令，等着看它去了哪里
    with open(lines) as f:
        for line in f:
            pc, insn = int(line[:8], 16), line[9:17]
            if last:
                k, at, off = last
                rows.append(f"{k} {at:08x} {(at + off) & 0xFFFFFFFF if off else pc:08x} {int(k != 'b' or pc != at + 4)}")
                last = None
            if insn == START:
                on = True
            elif insn == STOP:
                break
            elif on:
                n += 1
                if insn not in known:
                    known[insn] = kind(int(insn, 16))
                if known[insn]:
                    last = (known[insn][0], pc, known[insn][1])
    lines.unlink()
    out.write_text(f"{n}\n" + "\n".join(rows) + "\n")
    return out


def load(name: str) -> tuple[int, list[tuple[str, int, int, bool]]]:
    """(指令数, [(种类, 地址, 目标, 跳了没有)])"""
    first, *rest = record(name).read_text().splitlines()
    return int(first), [(k, int(a, 16), int(t, 16), x == "1") for k, a, t, x in (r.split() for r in rest)]


def mix(name: str) -> dict:
    n, trace = load(name)
    b = [(a, t, x) for k, a, t, x in trace if k == "b"]
    back, ahead = [x for a, t, x in b if t < a], [x for a, t, x in b if t > a]
    return {"name": name, "insns": n, "branch": len(b), "other": len(trace) - len(b), "taken": sum(x for *_, x in b), "back": len(back), "back_taken": sum(back), "ahead": len(ahead),
            "ahead_taken": sum(ahead), "static": len({a for a, *_ in b})}


def bias(names: list[str]) -> list[float]:
    """每 10% 一格，按执行次数加权：成立的比例落在这一格里的分支，占全部执行次数的百分之几"""
    bins, total = [0] * 10, 0
    for name in names:
        seen: dict[int, list[int]] = defaultdict(lambda: [0, 0])
        for k, a, _, x in load(name)[1]:
            if k == "b":
                seen[a][x] += 1
        w = sum(sum(v) for v in seen.values())
        for no, yes in seen.values():
            bins[min(9, int(10 * yes / (no + yes)))] += (no + yes) / w      # 每个程序一样重，不让长的压过短的
        total += 1
    return [100 * v / total for v in bins]


def context(name: str, k: int) -> list[tuple[str, int, int]]:
    """[(前文，最新的在右边, 执行几次, 其中成立几次)]，执行得多的排在前面"""
    trace = [(a, x) for kind_, a, _, x in load(name)[1] if kind_ == "b"]
    top = max({a for a, _ in trace}, key=lambda a: sum(b == a for b, _ in trace))
    seen: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    past = "N" * k
    for a, x in trace:
        if a == top:
            seen[past][0] += 1
            seen[past][1] += x
        past = (past + ("T" if x else "N"))[-k:]
    return sorted(((p, n, t) for p, (n, t) in seen.items()), key=lambda r: -r[1])


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in ("mix", "bias", "show", "context"):
        print(__doc__)
        return 2
    mode, args = sys.argv[1], [a for a in sys.argv[2:] if not a.startswith("-")]
    if mode == "show":
        trace, top = load(args[0])[1], int(args[1]) if len(args) > 1 else 8
        seen: dict[int, list[bool]] = defaultdict(list)
        for k, a, _, x in trace:
            if k == "b":
                seen[a].append(x)
        for a in sorted(seen, key=lambda a: -len(seen[a]))[:top]:
            v = seen[a]
            print(f"{a:08x}  执行 {len(v):>7,} 次，成立 {100 * sum(v) / len(v):5.1f}%   … {''.join('T' if x else 'N' for x in v[-40:])}")
        return 0
    if mode == "context":
        rows = context(args[0], int(args[1]) if len(args) > 1 else 4)
        if "--json" in sys.argv:
            print(json.dumps(rows))
            return 0
        print("前面几次    执行      成立")
        for p, n, t in rows:
            print(f"{p:<8}{n:>8,}{100 * t / n:>9.1f}%")
        return 0
    names = args or PROGRAMS
    data = [mix(n) for n in names] if mode == "mix" else bias(names)
    if "--json" in sys.argv:
        print(json.dumps(data))
    elif mode == "mix":
        print("            指令数     分支占   成立     往回跳的成立     往前跳的成立   程序里有几条分支")
        for r in data:
            print(f"{r['name']:<11}{r['insns']:>9,}{100 * r['branch'] / r['insns']:>8.1f}%{100 * r['taken'] / r['branch']:>7.1f}%"
                  f"{100 * r['back_taken'] / max(1, r['back']):>12.1f}%{100 * r['ahead_taken'] / max(1, r['ahead']):>16.1f}%{r['static']:>14}")
    else:
        for k, v in enumerate(data):
            print(f"成立 {10 * k:>2} – {10 * k + 10:>3}%  {v:5.1f}%  {'█' * round(v / 2)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
