#!/usr/bin/env python3
"""“打架”那一份，放到晶体管里看：输出脚那根线，nand3_1 推着，一只缓冲器的输出也推着，而缓冲器的输入就是这根线自己。要装 ngspice。

    python3 fight.py

缓冲器用两只反相器代替：inv_1 接 inv_2，和 buf_2 里面一样是两级。开始时线上放着旧值，然后只看 nand3_1 推不推得动它。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "spice"))
from spicelib import deck, run  # noqa: E402

LIB = "sky130_fd_sc_hd__"
NAND = f"x1 0 vdd a a a vdd y 0 {LIB}nand3_1"
BUF = (f"x2 0 vdd y vdd n 0 {LIB}inv_1", f"x3 0 vdd n vdd y 0 {LIB}inv_2")


def one(old: int, buffer: bool) -> tuple[float, float]:
    """线上原来是 old，nand3_1 要把它推到另一头。→ 9 ns 以后的电压（V）、从电源流走的电流（µA）。"""
    y, n, a = 1.8 * old, 1.8 * (1 - old), 1.8 * old                       # 三个输入都是 1，输出该是 0；都是 0，该是 1
    r = run(deck(f"va a 0 {a}", NAND, *(BUF if buffer else ()), "cl y 0 5f", f".ic v(y)={y}" + (f" v(n)={n}" if buffer else ""),
                 control=["tran 0.01n 10n", "meas tran y find v(y) at=9n", "meas tran i find i(vdd) at=9n"]), f"llm_fight{old}{int(buffer)}")
    return r.meas["y"], abs(r.meas["i"]) * 1e6


def main() -> int:
    ok = True
    print("9 ns 以后            nand3_1 单独推        缓冲器也推着")
    for old in (0, 1):
        (v, i), (w, j) = one(old, False), one(old, True)
        print(f"该从 {old} 变成 {1 - old}          {v:.2f} V，漏 {i:3.0f} µA       {w:.2f} V，漏 {j:3.0f} µA")
        ok &= abs(v - 1.8 * (1 - old)) < 0.05 and (w > 0.9) == bool(old) and j > 50
    print("PASS  单独推，两次都到了头；加上缓冲器，旧值被咬住，后面的门看到的还是原来那一个，还一直漏电" if ok else "FAIL  和正文说的不一样")
    return int(not ok)


if __name__ == "__main__":
    sys.exit(main())
