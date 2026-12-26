"""各个实验共用的几样杂事：读命令行选项，排表格，读 data/ 里的表，种下一个错误。"""
import csv
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def given(name):
    """命令行里“--名字 值”的那个值，大小写都行；没有写就是空的。"""
    args = [a.lower() for a in sys.argv]
    return sys.argv[args.index(name) + 1] if name in args else ""


def option(name, default):
    """命令行里“--名字 数”的那个数；没有写就用默认值。"""
    return float(given(name) or default)


def short(x):
    """小数只留五位有效数字，画图足够了。"""
    if isinstance(x, float):
        return float(f"{x:.5g}")
    if isinstance(x, dict):
        return {k: short(v) for k, v in x.items()}
    return [short(v) for v in x] if isinstance(x, (list, tuple)) else x


def answer(obj):
    """命令里写了 --json 就只打印数据，给画图的程序和网页用。"""
    if "--json" in sys.argv:
        print(json.dumps(short(obj), ensure_ascii=False, separators=(",", ":")))
    return "--json" in sys.argv


def wide(s):
    """在等宽字体里占几格：汉字占两格。"""
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def table(head, rows, indent="  "):
    """打印一张表：第一列左对齐，其余右对齐。"""
    cells = [[str(c) for c in r] for r in [head, *rows]]
    size = [max(wide(r[k]) for r in cells) for k in range(len(head))]
    for r in cells:
        pad = [" " * (w - wide(c)) for c, w in zip(r, size)]
        print((indent + "   ".join(p + c if k else c + p
                                   for k, (c, p) in enumerate(zip(r, pad)))).rstrip())


def rows(name):
    """data/ 里的 CSV：第一行是列名，# 开头的行是说明。返回一行一个字典，能变成数的变成数。"""
    def num(s):
        try:
            return float(s)
        except ValueError:
            return s
    with open(HERE / "data" / name, encoding="utf-8") as f:
        return [{k: num(v) for k, v in r.items()}
                for r in csv.DictReader(t for t in f if not t.startswith("#"))]


def plant(*homes):
    """命令里写了 --bug 名字，就把 bugs/名字.py 里的东西换进 homes 这些模块，看看会出什么事。"""
    name = given("--bug")
    if not name:
        return ""
    spec = importlib.util.spec_from_file_location(name, HERE / "bugs" / f"{name}.py")
    wrong = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrong)
    for key, value in vars(wrong).items():
        for home in homes:
            if callable(value) and hasattr(home, key):
                setattr(home, key, value)
    print(f"（故意弄坏了：bugs/{name}.py）")
    return name
