#!/usr/bin/env python3
"""把 Verilator 的覆盖数据读成一张表：每个仓命中了几次。

    python3 -B covlist.py build/class_fifo/cov.dat [更多的 .dat …]

给几个文件就把次数加起来：回归里每个种子各写一份，合起来看才是总的覆盖。
"""
import re
import sys
from collections import OrderedDict


def read(paths):
    bins = OrderedDict()                                  # (覆盖点, 仓) → 次数
    for path in paths:
        for line in open(path, encoding="utf-8", errors="replace"):
            m = re.match(r"C '(.*)' (\d+)$", line.rstrip("\n"))
            if not m:
                continue
            # 每个字段是“\x01 名字 \x02 值”，h 是层次名，t 是种类，Bt 是仓的种类（ignore、illegal）
            f = dict(x.split("\x02", 1) for x in m.group(1).split("\x01") if "\x02" in x)
            if f.get("t") != "covergroup" or f.get("Bt") == "ignore":
                continue
            h = f["h"]                                    # 例如 fifo_pkg::coverage::cg.cp_level.empty
            cut = h.index(".<") if ".<" in h else h.rindex(".")               # 交叉的仓写成 <empty,push>
            key = (h[:cut].split("::")[-1], h[cut + 1:])
            bins[key] = bins.get(key, 0) + int(m.group(2))
    return bins


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bins = read(sys.argv[1:])
    if not bins:
        sys.exit("没有找到 covergroup 的数据：编译时要加 --coverage-user")
    points = OrderedDict()
    for (point, name), n in bins.items():
        points.setdefault(point, []).append((name, n))
    pcts = []
    for point, rows in points.items():
        hit = sum(1 for _, n in rows if n)
        pcts.append(100.0 * hit / len(rows))
        print(f"{point}  {hit} / {len(rows)}")
        for name, n in rows:
            print(f"    {name:<16} {n:>7}" + ("" if n else "   ← 从来没有出现过"))
    hit = sum(1 for n in bins.values() if n)
    print(f"合计 {hit} / {len(bins)} 个仓；{len(points)} 个覆盖点平均 {sum(pcts) / len(pcts):.1f}%")


if __name__ == "__main__":
    main()
