#!/usr/bin/env python3
"""核对：C++ 的 sweep 和 Python 的 cachesim.py 对每一种形状数出来的 miss 必须一个不差。

    python3 compare.py build/sweep 程序.elf 轨迹.trace
"""
import subprocess
import sys

from cachesim import load, misses


def main() -> int:
    sweep, elf, path = sys.argv[1:4]
    out = subprocess.run([sweep, elf], capture_output=True, text=True, check=True).stdout.splitlines()
    n = int(out[0].split()[1])
    traces = {k: load(path, k)[0] for k in "id"}
    assert load(path, "i")[1] == n, "两边量的不是同一段程序"
    bad = 0
    rows = [r for r in out[1:] if ' first ' not in r]
    for row in rows:
        kind, size, line, ways, accesses, want = row.split()[0], *map(int, row.split()[1:])
        got = misses(traces[kind], size, line, ways)
        if len(traces[kind]) != accesses or got != want:
            bad += 1
            print(f"FAIL  {row}：cachesim.py 数出来 {got}")
    print(f"{'FAIL' if bad else 'PASS'}  {n} 条指令，{len(rows)} 种形状，{bad} 种不一致")
    return bad != 0


if __name__ == "__main__":
    sys.exit(main())
