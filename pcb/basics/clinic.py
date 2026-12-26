#!/usr/bin/env python3
"""六块病板：每一块在做的时候出了一件事。看检查报告和照片，说出是哪道工序、出了什么事。

    python3 clinic.py             六份报告，照片存在 build/clinic_1.png …… build/clinic_6.png
    python3 clinic.py 3           只看第 3 块

做练习以前，先不要往下看：下面的 CASES 写着每一块出了什么事。
"""
from __future__ import annotations

import sys
from pathlib import Path

import factory
from bitmap import save_png
from files import Files

CASES = ["沉铜 漏做", "蚀刻 不够 12", "钻孔 偏了 0.5", "字符 做早了", "蚀刻 过头 330", "退锡 做晚了"]
HOW = {"漏做": "这道工序没有做", "做早了": "和前一道对调了", "做晚了": "和后一道对调了", "偏了": "位置偏了（只有钻孔）", "不够": "时间短了（只有蚀刻）", "过头": "时间长了（只有蚀刻）"}


def replay(art: Files, step: str, how: str, amount: float = 0.0) -> factory.Board:
    """让 step 这道工序出 how 这件事，别的照旧，做一块板。"""
    order, shift, um = list(factory.STEPS), (0.0, 0.0), 30.0
    k = order.index(step)
    if how == "漏做":
        del order[k]
    elif how in ("做早了", "做晚了"):
        j = k + (1 if how == "做晚了" else -1)
        if not 0 <= j < len(order):
            raise SystemExit(f"{step} 前面或者后面没有工序了，没法对调")
        order[k], order[j] = order[j], order[k]
    elif how == "偏了":
        shift = (amount, 0.0)
    else:
        um = amount
    return factory.make(art, order, shift, um)


def patient(art: Files, n: int) -> factory.Board:
    step, how, *amount = CASES[n - 1].split()
    return replay(art, step, how, float(amount[0]) if amount else 0.0)


def main() -> None:
    art = Files(res=100)
    for n in [int(t) for t in sys.argv[1:]] or range(1, len(CASES) + 1):
        b = patient(art, n)
        out = Path("build") / f"clinic_{n}.png"
        out.parent.mkdir(exist_ok=True)
        save_png(out, *factory.picture(b))
        print(f"第 {n} 块　照片：{out}")
        print("  " + factory.report(b)[1].replace("\n", "\n  "))


if __name__ == "__main__":
    main()
