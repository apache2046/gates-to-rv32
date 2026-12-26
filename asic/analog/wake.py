#!/usr/bin/env python3
"""64 个“记一位”的环（两个反相器首尾相接）一起通电，看它们各自停在 0 还是 1。没有复位，没有人往里写过东西。

    python3 wake.py        make wake

corner="mm"：每只管子的阈值电压都加上一点随机的差别，大小按代工厂的失配模型来；seed 换一个数，就是换一颗芯片。
仿真里没有热噪声，同一颗芯片同样上电，每次的结果必然一样；真的芯片里，两边差别很小的那几个环会时 0 时 1。
"""
from __future__ import annotations

from anlib import deck, parallel, run

N = 64
LOOP = """.subckt loop q qb vdd
XP1 q  qb vdd vdd  sky130_fd_pr__pfet_01v8_hvt  w=1    l=0.15
XN1 q  qb 0   0    sky130_fd_pr__nfet_01v8      w=0.65 l=0.15
XP2 qb q  vdd vdd  sky130_fd_pr__pfet_01v8_hvt  w=1    l=0.15
XN2 qb q  0   0    sky130_fd_pr__nfet_01v8      w=0.65 l=0.15
C1  q  0  1f
C2  qb 0  1f
.ends"""


def wake(seed: int, corner: str = "mm", ramp: float = 10e-6, temp: float = 25) -> str:
    """电源在 ramp 秒内升到 1.8 V，过一会儿读出 64 个环的值。"""
    stop = 1.4 * ramp
    r = run(deck(LOOP, f".option seed={seed}", f"Vdd vdd 0 PWL(0 0 {ramp} 1.8)", *(f"x{k} q{k} qb{k} vdd loop" for k in range(N)), corner=corner, temp=temp,
                 control=[f"tran {stop / 700} {stop} uic", *(f"meas tran q{k} find v(q{k}) at={0.99 * stop}" for k in range(N))]), f"wake_{corner}_{seed}_{ramp:g}_{temp:g}")
    return "".join("1" if r.meas[f"q{k}"] > 0.9 else "0" for k in range(N))


def main() -> None:
    cases = (("一号芯片，25 °C，电源 10 µs 升上去", (1,)), ("一号芯片，电源改用 1 ms 升上去", (1, "mm", 1e-3)), ("一号芯片，85 °C", (1, "mm", 10e-6, 85)),
             ("二号芯片", (2,)), ("三号芯片", (3,)), ("所有管子都一模一样的“芯片”", (1, "tt")))
    got = parallel(lambda c: wake(*c[1]), cases)
    for k, ((name, _), bits) in enumerate(zip(cases, got)):
        diff = sum(a != b for a, b in zip(bits, got[0]))
        print(f"{name}\n  {' '.join(bits[j:j + 8] for j in range(0, N, 8))}   {bits.count('1')} 个 1" + (f"，{diff} 位不同" if k else ""))


if __name__ == "__main__":
    main()
