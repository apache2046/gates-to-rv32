"""各个实验共用的几样杂事：命令行选项，排表格，从曲线上读数，读 CSV，种下一个错误。"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from math import floor, log, log10
from pathlib import Path

HERE = Path(__file__).resolve().parent


def option(name: str, default: float) -> float:
    """命令行里“--名字 数”的那个数；没有写就用默认值。"""
    return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def answer(obj) -> bool:
    """命令里写了 --json 就只打印数据，给画图的程序和网页用。"""
    if "--json" in sys.argv:
        print(json.dumps(obj, ensure_ascii=False))
    return "--json" in sys.argv


def wide(s: str) -> int:
    """在等宽字体里占几格：汉字占两格。"""
    return sum(2 if ord(c) > 0x2e80 else 1 for c in s)


def table(head: list[str], rows: list[list], indent: str = "  ") -> None:
    """打印一张表：第一列左对齐，其余右对齐。"""
    cells = [[str(c) for c in r] for r in [head, *rows]]
    size = [max(wide(r[k]) for r in cells) for k in range(len(head))]
    for r in cells:
        pad = [" " * (w - wide(c)) for c, w in zip(r, size)]
        print((indent + "   ".join(p + c if k else c + p
                                   for k, (c, p) in enumerate(zip(r, pad)))).rstrip())


def amp(x: float, unit: str = "A") -> str:
    """1.8e-12 → 1.8 pA。"""
    if x == 0:
        return f"0 {unit}"
    k = floor(log10(abs(x)) / 3 + 1e-9)
    return f"{x / 1000.0 ** k:.3g} {'afpnum kMG'[k + 6].strip()}{unit}"


def columns(name: str) -> dict[str, list[float]]:
    """data/ 里的 CSV：第一行是列名，# 开头的是说明。"""
    with open(HERE / "data" / name, encoding="utf-8") as f:
        rows = list(csv.reader(t for t in f if not t.startswith("#")))
    return {k: [float(r[i]) for r in rows[1:]] for i, k in enumerate(rows[0])}


def at(xs: list[float], ys: list[float], x: float) -> float:
    """曲线上离 x 最近的那个点。"""
    return ys[min(range(len(xs)), key=lambda k: abs(xs[k] - x))]


def crossing(xs: list[float], ys: list[float], y0: float) -> float:
    """曲线第一次从下面穿过 y0 时的 x。电流跨很多个数量级，所以两点之间按对数插值。"""
    for a, b, c, d in zip(xs, xs[1:], ys, ys[1:]):
        if 0 < c < y0 <= d:
            return a + (b - a) * log(y0 / c) / log(d / c)
    return float("nan")


def line(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """最小二乘直线 y = a + b x，返回 (a, b)。"""
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def plant() -> str:
    """命令里写了 --bug 名字，就把 bugs/名字.py 里的函数换进仿真器，看看会出什么事。"""
    if "--bug" not in sys.argv:
        return ""
    import diode
    import mos
    import solver
    name = sys.argv[sys.argv.index("--bug") + 1]
    spec = importlib.util.spec_from_file_location(name, HERE / "bugs" / f"{name}.py")
    wrong = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrong)
    for key, value in vars(wrong).items():
        for home in (solver, diode, mos):
            if callable(value) and hasattr(home, key):
                setattr(home, key, value)
    return name
