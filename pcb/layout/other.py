#!/usr/bin/env python3
"""别人的布线器布同一块四层板 core：49 个器件的位置完全一样，两份结果都由 KiCad 10.0.8 的 DRC 检查。

数是存好的，在 data/other.csv，怎样来的写在 data/SOURCE.txt。我们自己的那一行当场再数一遍，对不上就报错。
"""
from __future__ import annotations

import csv
import json
import math
import sys

from parts import HERE, Desk, wide


def ours() -> tuple[float, float, int]:
    """(电源和地的线, 信号线, 过孔)，从 pcb/flow 做好的结果里数。"""
    routes = json.loads((Desk("core").b.OUT / "routes.json").read_text(encoding="utf-8"))
    mm = {True: 0.0, False: 0.0}
    for t in routes["tracks"]:
        mm[t["net"].lstrip("/").startswith(("+", "GND"))] += math.dist(t["a"], t["b"])
    return mm[True], mm[False], len(routes["vias"])


def main() -> int:
    rows = list(csv.DictReader((HERE / "data" / "other.csv").open(encoding="utf-8")))
    power, signal, vias = ours()
    a = rows[0]
    if abs(power - float(a["电源线"])) > 0.1 or abs(signal - float(a["信号线"])) > 0.1 or vias != int(a["过孔"]):
        print(f"FAIL  存的和现在的对不上：{power:.1f} {signal:.1f} {vias}")
        return 1
    print("  布线器                     没接上  违例   线长     其中电源   过孔   最小间距")
    for r in rows:
        print(f"  {wide(r['布线器'], 27)}{r['没接上']:<8}{r['违例']:<5}{float(r['线长']):5.0f} mm"
              f"{float(r['电源线']):7.0f} mm{r['过孔']:>7}{r['最小间距']:>9} mm")
    more = float(rows[1]["线长"]) - float(a["线长"])
    extra = float(rows[1]["电源线"]) - float(a["电源线"])
    print(f"  多出来的 {more:.0f} mm 里，{extra:.0f} mm 是电源和地的线")
    return 0


if __name__ == "__main__":
    sys.exit(main())
