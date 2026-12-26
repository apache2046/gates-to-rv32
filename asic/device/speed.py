#!/usr/bin/env python3
"""实验 9：给电子限速。前面的算法让电子想跑多快就跑多快，真的电子到每秒 80 公里就再也快不上去。    make speed

长管子上量出来的三个数不动，每种长度只换上它自己的阈值，再加书上的一个数：限速。
看两件事：电流还差多少；漏极那一头还剩多少电子。
"""
from __future__ import annotations

from barrier import NA, TEMP, TIP, TOX, VFB
from mos import Mos, current
from short import measure
from show import answer, at, table
from silicon import Q, vt

VSAT = 8e6                                    # 限速，厘米 / 秒：沟道里的电子（胡正明的教科书，第 6 章）
MU = 307.0                                    # 迁移率：make mosfet 从长管子上量出来的


def channel(mos: Mos, vg: float, vd: float, span: float) -> list[tuple]:
    """从源极走到漏极，每一处：离源极多远（厘米），电子多密（/cm2），跑多快（厘米 / 秒）。

    电场 E 推着走，速度 = MU E / (1 + E / strong)，E 到了 strong 正好是限速。每一处的电流都是
    电荷 q x 速度，倒过来就知道：水位升高 dV，要走 (MU q / 电流 - 1 / strong) dV 那么长的路。
    水位一格一格往上加，走完全长时电子正好跑到限速，那一格就是漏极；一直跑不到，漏极就是 vd。
    """
    strong, step = 2 * VSAT / MU, 0.001
    v, total, q = 0.0, 0.0, mos.solve(vg).sheet()
    levels = [(v, total, q)]
    while v < vd and MU * total / (VSAT * q) - v / strong < span:
        more = mos.solve(vg, v + step).sheet()
        v, total, q = v + step, total + (q + more) / 2 * step, more
        levels.append((v, total, q))
    i = MU * total / (span + v / strong)
    return [(MU * sofar / i - level / strong, q / Q, i / q) for level, sofar, q in levels]


def transistor(r: dict, longest: dict) -> tuple[Mos, float]:
    """r：short.py 量出来的一只管子。返回换上它的阈值（漏压 1.8 V 时）的 MOS 电容，和源漏之间有多长。"""
    shift = r["vt_high"] - longest["vt_high"]
    return Mos(TOX, NA, vfb=VFB + shift, temp=TEMP), r["length"] * 1e-4 - 2 * TIP


def crowd(walk: list[tuple]) -> float:
    """沟道里一共有多少电子，每厘米宽。"""
    return sum((n + m) / 2 * (y - x) for (x, n, _), (y, m, _) in zip(walk, walk[1:]))


def thin(walk: list[tuple]) -> list[tuple]:
    """画图用：位置和密度都换成和全长、和源极那头的比，留下一百多个点。"""
    some = walk[::max(1, len(walk) // 150)] + walk[-1:]
    return [(x / walk[-1][0], n / walk[0][1]) for x, n, _ in some]


def drip(leak: float, span: float) -> tuple[float, float]:
    """关着的时候。leak：漏多少安。返回隔多久溜过去一个电子，和它在路上花多久（秒）。
    沟道里几乎没有电场，电子靠扩散走过去，平均要 长度的平方 / (2 x MU x 热电压)。"""
    return Q / leak, span ** 2 / (2 * MU * vt(TEMP))


def main() -> None:
    real, rows, walks = measure(False), [], []
    for r in real:
        mos, span = transistor(r, real[-1])
        free = MU / span * current(mos, 1.8, 1.8, steps=32)
        walks.append(channel(mos, 1.8, 1.8, span))
        (_, n, speed), end = walks[-1][0], walks[-1][-1][1]
        rows.append([r["length"], r["on"] * 1e6, free * 100, Q * n * speed * 100, end / n])
    if answer(dict(rows=rows, walks=[thin(walks[0]), thin(walks[-1])])):
        return
    print("栅压、漏压都是 1.8 V 时的电流，uA/um")
    table(["长 um", "ngspice", "不限速", "几倍", "限速", "几倍", "漏极那头的电子还剩"],
          [[f"{ln:g}", f"{on:.1f}", f"{a:.1f}", f"{a / on:.2f}", f"{b:.1f}", f"{b / on:.2f}",
            f"{end:.0%}"] for ln, on, a, b, end in rows])
    print("\n0.15 um 的那只，从源极走到漏极")
    x, n, speed = zip(*walks[0])
    spots = [0, 30e-7, 60e-7, 90e-7, 120e-7, x[-1]]
    table(["离源极 nm", *(f"{s * 1e7:.0f}" for s in spots)],
          [["电子 个/um2", *(f"{at(x, n, s) * 1e-8:,.0f}" for s in spots)],
           ["速度 km/s", *(f"{at(x, speed, s) * 1e-5:.0f}" for s in spots)]])
    wait, trip = drip(real[0]["off"] * 0.18, x[-1])
    print(f"\n取 0.18 um 宽的一段。开着：一共 {crowd(walks[0]) * 0.18e-4:,.0f} 个电子")
    print(f"关着：每 {wait * 1e6:.0f} us 溜过去一个电子，路上只花 {trip * 1e12:.0f} ps，平均 {trip / wait:.0e} 个")


if __name__ == "__main__":
    main()
