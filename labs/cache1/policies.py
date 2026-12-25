#!/usr/bin/env python3
"""在真实程序上比三种做法：LRU、FIFO、LRU 加下一行预取。后两种用你在 ex/ 里写的（--dir sol 用参考答案）。

    python3 policies.py build/dhrystone.trace --kind i --size 1K --ways 2
"""
import argparse
import importlib.util
from pathlib import Path

from cachesim import load, misses, size_of


def function(folder, module, name):
    """从 ex/ 或 sol/ 里取出一个函数；两边的文件同名，所以按路径装载"""
    path = Path(folder) / f"{module}.py"
    spec = importlib.util.spec_from_file_location(f"{module}_from_{folder}", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return getattr(m, name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trace")
    ap.add_argument("--kind", default="d", choices=["i", "d", "id"])
    ap.add_argument("--size", default="1K")
    ap.add_argument("--line", type=int, default=16)
    ap.add_argument("--ways", type=int, default=2)
    ap.add_argument("--dir", default="ex")
    a = ap.parse_args()
    trace, n = load(a.trace, a.kind)
    shape = (size_of(a.size), a.line, a.ways)
    lru = misses(trace, *shape)
    fifo = function(a.dir, "fifo", "misses")(trace, *shape)
    miss, moved = function(a.dir, "prefetch", "simulate")(trace, *shape)
    print(f"{a.trace}：{len(trace)} 次访问，{shape[0]} 字节，每行 {a.line}，{a.ways} 路")
    print(f"  LRU          miss {lru:>7}，搬了 {lru:>7} 行")
    print(f"  FIFO         miss {fifo:>7}，搬了 {fifo:>7} 行")
    print(f"  LRU + 预取   miss {miss:>7}，搬了 {moved:>7} 行")


if __name__ == "__main__":
    main()
