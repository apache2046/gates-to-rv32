#!/usr/bin/env python3
"""把工厂能犯的错都犯一遍，看哪一种检查抓得住。

    python3 -B faults.py                       照 bugs/faults.txt 逐条改配方、做一片、通电、量尺寸
    python3 -B faults.py shift LICM1           接触孔的掩膜往左往右放歪，歪多少才出事
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import probe
import recipe
from litho1d import pad

HERE = Path(__file__).resolve().parent
BASE = HERE / "recipes/inverter.txt"


def listed() -> list[tuple[str, str, str, str, str]]:
    """bugs/faults.txt 的每一行：(名字, 改法, 说法, Y, 报告里必须出现的话)。"""
    lines = (HERE / "bugs/faults.txt").read_text(encoding="utf-8").split("\n")
    return [tuple(p.strip() for p in t.split("|", 4)) for t in lines if t.strip() and not t.startswith("#")]


def commit(edit: str):
    """犯这一处错，做一片：(Y 的两个值, 毛病, 不合格的尺寸, 整份报告)。"""
    r = recipe.load(BASE, edit)
    w = r.run()
    y, why, rows = probe.judge(w, r)
    return y[0] + y[1], why, [p["name"] for p, _, ok in rows if not ok], "\n".join(probe.report(w, r))


def left(s: str, n: int) -> str:
    return s + pad("", n - sum(2 if ord(c) > 0x2E80 else 1 for c in s))


def show_all() -> int:
    print(left("名字", 11) + left("犯的错", 30) + "Y（A=0,1）  不合格的尺寸  谁抓到的")
    missed = 0
    for name, edit, title, _, _ in [("（没错）", "", "照配方做", "10", ""), *listed()]:
        y, why, sizes, _ = commit(edit)
        who = "、".join(t for t, v in (("通电", y != "10" or bool(why)), ("量尺寸", bool(sizes))) if v)
        missed += bool(edit) and not who
        print(left(name, 11) + left(title, 30) + f"{y[0]}  {y[1]}{len(sizes):15d}        {who or '-'}")
    print(f"\n{len(listed())} 种错，漏掉 {missed} 种")
    return 1 if missed else 0


def show_shift(mask: str) -> None:
    where = {"LICM1": ("contact", 1), "LI1M": ("li1", 2), "P1M": ("gate", 1), "CTM1": ("mcon", 4)}
    step, k = where[mask]
    word = " ".join(recipe.load(BASE).steps[recipe.load(BASE).index(step)].acts[k - 1][1])
    print(f"掩膜 {mask} 横着放歪多少 nm（往右是正）")
    for dx in range(-80, 81, 10):
        y, why, sizes, _ = commit(f"set {step} {k} {word} 300 shift {dx} 0")
        ok = y == "10" and not why and not sizes
        print(f"{dx:5d}   " + ("好" if ok else f"坏：Y = {y[0]} {y[1]}　" + "，".join(why + [t + "不对" for t in sizes])))


if __name__ == "__main__":
    if sys.argv[1:2] == ["shift"]:
        show_shift(sys.argv[2] if len(sys.argv) > 2 else "LICM1")
    else:
        sys.exit(show_all())
