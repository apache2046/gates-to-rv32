#!/usr/bin/env python3
"""每个程序都用得到的几件小事：读 data/ 里的表、临时改输入、排整齐的表格、数一数检查过了几条。

直接运行它，打印一组输入和各自的依据：python3 common.py cost
"""
from __future__ import annotations

import csv
import sys
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"


def number(text: str):
    try:
        return float(text) if "." in text or "e" in text.lower() else int(text)
    except ValueError:
        return text


def rows(name: str) -> list[dict]:
    """读一张表：# 开头的行是说明，第一行是列名，像数的都换成数。name 是 data/ 里的表名，或者一个文件的路径。"""
    path = Path(name) if name.endswith(".csv") else HERE / "data" / f"{name}.csv"
    lines = [t for t in path.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    return [{k: number(v.strip()) for k, v in r.items()} for r in csv.DictReader(lines)]


def inputs(group: str, argv=(), quiet=False) -> dict:
    """一个程序的全部输入 {名字: 数}。argv 里的 名字=数 临时改掉几个（make cost SET="area=600"）。"""
    p = {r["name"]: r["value"] for r in rows("inputs") if r["group"] == group}
    for a in argv:
        name, _, text = a.partition("=")
        if name not in p:
            sys.exit(f"没有叫 {name} 的输入，这一组有：{' '.join(p)}")
        new = number(text)
        if isinstance(new, str):
            sys.exit(f"{name} 要写成 {name}=一个数，现在写的是 {a}")
        if not quiet:
            print(f"改了输入：{name} 从 {p[name]:g} 改成 {new:g}")
        p[name] = new
    return p


def width(s: str) -> int:
    """在等宽字体里占几格：一个汉字占两格。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def table(head: list[str], body: list[list], align: str = "") -> None:
    """打印一张对齐的表。align 每列一个字母，r 靠右，其余靠左；没写的列靠右。"""
    cells = [[str(c) for c in r] for r in [head, *body]]
    wide = [max(width(r[k]) for r in cells) for k in range(len(head))]
    for r in cells:
        out = []
        for k, c in enumerate(r):
            gap = " " * (wide[k] - width(c))
            out.append(c + gap if (align[k:k + 1] or "r") != "r" else gap + c)
        print("  " + "  ".join(out).rstrip())


class Checks:
    """数检查：每条打印 ok 或者 FAIL；done() 给出退出码。"""

    def __init__(self):
        self.bad = 0

    def __call__(self, good, what: str) -> bool:
        self.bad += not good
        print(("ok    " if good else "FAIL  ") + what)
        return bool(good)

    def done(self) -> int:
        return 1 if self.bad else 0


def main(argv: list[str]) -> int:
    groups = list(dict.fromkeys(r["group"] for r in rows("inputs")))
    want = argv or groups
    if set(want) - set(groups):
        sys.exit(f"没有这一组。有的是：{' '.join(groups)}")
    table(["组", "名字", "取值", "单位", "依据", "是什么"], [[r["group"], r["name"], f"{r['value']:g}", r["unit"], r["basis"], r["what"]] for r in rows("inputs") if r["group"] in want], "llrlll")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
