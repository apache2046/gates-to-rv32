"""几个实验共用的杂事：读命令行选项，排表格，读 data/ 里的表。"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def given(name, default=""):
    """命令行里“--名字 值”的那个值，大小写都行。"""
    args = [a.lower() for a in sys.argv]
    key = "--" + name.lower()
    return sys.argv[args.index(key) + 1] if key in args else default


def option(name, default):
    """同上，是一个数。"""
    return float(given(name) or default)


def short(x):
    """画图用五位有效数字就够。"""
    if isinstance(x, float):
        return float(f"{x:.5g}")
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return [short(v) for v in x] if isinstance(x, (list, tuple)) else x


def answer(obj):
    """写了 --json 就只打印数据，给画图的程序和网页用。"""
    if "--json" in sys.argv:
        print(json.dumps(short(obj), ensure_ascii=False, separators=(",", ":")))
    return "--json" in sys.argv


def wide(s):
    """在等宽字体里占几格：汉字占两格。"""
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def table(head, rows, indent="  ", left=(0,)):
    """打印一张表：left 里的列左对齐，其余右对齐。"""
    cells = [[str(c) for c in r] for r in [head, *rows]]
    size = [max(wide(r[k]) for r in cells) for k in range(len(head))]
    for r in cells:
        pad = [" " * (w - wide(c)) for c, w in zip(r, size)]
        print((indent + "   ".join(c + p if k in left else p + c for k, (c, p) in enumerate(zip(r, pad)))).rstrip())


def rows(name):
    """data/ 里的 CSV：第一行是列名，# 开头的是说明。能变成数的变成数。"""
    def num(s):
        try:
            return float(s)
        except ValueError:
            return s
    with open(HERE / "data" / name, encoding="utf-8") as f:
        return [{k: num(v) for k, v in r.items()} for r in csv.DictReader(t for t in f if not t.startswith("#"))]
