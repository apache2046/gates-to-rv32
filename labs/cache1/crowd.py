#!/usr/bin/env python3
"""I-cache 直接映射时，常用的行挤在哪几格里，各是哪个函数的代码。

    python3 crowd.py build/dhrystone.trace build/dhrystone.elf --size 2K
"""
import argparse
import subprocess
import sys
from collections import Counter
from pathlib import Path

from cachesim import load, size_of

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from env import riscv_prefix, tool_env  # noqa: E402


def functions(elf):
    """符号表里的函数，按地址排好：[(起始地址, 名字)]"""
    out = subprocess.run([riscv_prefix() + "nm", "-n", elf], env=tool_env(), capture_output=True, text=True, check=True).stdout
    rows = (line.split() for line in out.splitlines())
    return [(int(addr, 16), name) for addr, kind, name in rows if kind in "tT"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace")
    ap.add_argument("elf")
    ap.add_argument("--size", default="2K")
    ap.add_argument("--line", type=int, default=16)
    ap.add_argument("--often", type=int, default=100, help="用过这么多次才算常用")
    a = ap.parse_args()
    trace, _ = load(a.trace, "i")
    code = functions(a.elf)
    slots = size_of(a.size) // a.line

    count = Counter(pc // a.line for pc in trace)
    hot = sorted(block for block, n in count.items() if n >= a.often)
    names = {}                                  # 每一行里真的执行过的是哪些函数
    for pc in set(trace):
        names.setdefault(pc // a.line, set()).add([name for addr, name in code if addr <= pc][-1])
    at = {}                                     # 每一格有哪几行来抢
    for block in hot:
        at.setdefault(block % slots, []).append(block)
    fought = {i: blocks for i, blocks in sorted(at.items()) if len(blocks) > 1}

    print(f"碰过 {len(count)} 行，其中 {len(hot)} 行用了 {a.often} 次以上，放得下它们要 {len(hot) * a.line} 字节；"
          f"它们散在 {(hot[-1] + 1 - hot[0]) * a.line} 字节里")
    print(f"{slots * a.line} 字节直接映射有 {slots} 格：{len(at)} 格有人用，其中 {len(fought)} 格有两行以上来抢")
    for i, blocks in fought.items():
        print(f"  第 {i:>3} 格：" + "，".join(f"{b * a.line:08x} {'/'.join(sorted(names[b]))}" for b in blocks))


if __name__ == "__main__":
    main()
