#!/usr/bin/env python3
"""生成本目录下“只改了一处”的有错的饱和累加器：python3 -B bugs/make.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GOOD = HERE.parent / "satacc.sv"
BUGS = [
    ("edge", "一", "正好等于 -128 的时候也当成了饱和", "assign under = (sum < -9'sd128);", "assign under = (sum <= -9'sd128);"),
    ("clr", "二", "clr 和 en 同时为 1 时，先顾着加法", "if (rst || clr) begin", "if (rst || (clr && !en)) begin"),
    ("sticky", "三", "sat 一旦置 1，就要等清零才放下来", "sat <= over || under;", "sat <= sat || over || under;"),
]


def main() -> int:
    good = GOOD.read_text(encoding="utf-8")
    for name, no, note, old, new in BUGS:
        if good.count(old) != 1:
            print(f"satacc_{name}: 要替换的文字出现了 {good.count(old)} 次，应为 1 次")
            return 1
        (HERE / f"satacc_{name}.sv").write_text(f"// 有错的 satacc，错误 {no}：由 satacc.sv 改了一处得到。错在哪里，先自己找。\n" + good.replace(old, new), encoding="utf-8")
        print(f"satacc_{name}.sv  错误 {no}  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
