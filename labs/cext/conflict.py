#!/usr/bin/env python3
"""代码小了，I-cache 的 miss 为什么反而会变多？把取指的地址拿出来，放进几种 cache 里数一数。

    python3 conflict.py [程序] [字节]          默认 dhrystone、2048 字节，一行 16 字节

组相联的 cache 用两路，和 core_sys 的一样，换掉的是最久没有用的那一路。全相联是对照：什么都能放在任何地方，
它还会 miss 的，才是真的装不下；只有组相联才 miss 的，是几段代码抢同一组。
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "cpu/bench")]
import build as bench  # noqa: E402
from env import iss_bin  # noqa: E402

LINE, START, STOP = 16, "00102013", "00202013"                # rt_start、rt_stop 的机器码


def fetches(name: str, isa: str) -> tuple[int, list[int]]:
    """(指令数, 依次取的是哪些行；同一行连着取只记一次)"""
    lines = Path("build") / f"{name}_{isa}.lines"
    lines.parent.mkdir(exist_ok=True)
    subprocess.run([str(iss_bin()), "--isa", isa + "_zicsr_zifencei_zicntr", "--quiet", "--lines", str(lines), str(bench.build(name, isa))], check=True, stdout=subprocess.DEVNULL)
    out, n, on = [], 0, False
    with open(lines) as f:
        for line in f:
            pc, insn = int(line[:8], 16), line[9:17]
            if insn == START:
                on = True
            elif insn == STOP:
                break
            elif on:
                n += 1
                for at in {pc // LINE, (pc + (3 if insn[7] in "37bf" else 1)) // LINE}:
                    if not out or out[-1] != at:
                        out.append(at)
    lines.unlink()
    return n, out


def misses(trace: list[int], sets: int, ways: int) -> int:
    cache: list[list[int]] = [[] for _ in range(sets)]
    bad = 0
    for at in trace:
        s = cache[at % sets]
        if at in s:
            s.remove(at)
        else:
            bad += 1
            if len(s) == ways:
                s.pop(0)
        s.append(at)
    return bad


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    name, size = args[0] if args else "dhrystone", int(args[1]) if len(args) > 1 else 2048
    rows = []
    for isa in ("rv32im", "rv32imc"):
        n, trace = fetches(name, isa)
        k = size // LINE
        rows.append({"isa": isa, "lines": len(set(trace)), "two": 1000 * misses(trace, k // 2, 2) / n, "full": 1000 * misses(trace, 1, k) / n})
    if "--json" in sys.argv:
        print(json.dumps(rows))
        return 0
    print(f"{name}，I-cache {size} 字节（{size // LINE} 行）")
    print("           用到几行    两路组相联：每千条 miss    全相联：每千条 miss")
    for r in rows:
        print(f"{r['isa']:<10}{r['lines']:>8}{r['two']:>22.1f}{r['full']:>24.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
