#!/usr/bin/env python3
"""实验 7：把 MOS 电容拉成晶体管，预测一只长沟道管子的电流，再去对。

    make mosfet           对 SKY130 的模型：nfet_01v8，宽 0.65、长 20 um，曲线来自 ngspice
    make mosfet REAL=1    对真的硅片：IHP 公开的测量数据，宽 10、长 10 um

只从别人的曲线上取三个数：沟道的掺杂（看衬底偏压怎样移动阈值）、平带电压（对上一个阈值）、
迁移率（对上低漏压时的斜率）。其余全是预测。
"""
from __future__ import annotations

import sys
from math import log, sqrt

from mos import Mos, current
from ng import V, WIDTH, curves
from show import answer, at, columns, crossing, line, table
from silicon import EG, EPS_OX, EPS_SI, Q, ni, vt

BODY = [0, 0.3, 0.6, 0.9, 1.2, 1.8]
GATES = [0.9, 1.2, 1.5, 1.8]
ASKS = [f"nfet_01v8 L=20 Vd=0.05 Vsb={s}" for s in BODY] + ["nfet_01v8 L=20 Vd=1.8"]
ASKS += [f"nfet_01v8 L=20 Vg={g}" for g in GATES]


def doping_from_body(vsb: list[float], vth: list[float], tox: float, temp: float):
    """源极比衬底每高一点，耗尽层就深一点，阈值跟着升：Vth = 常数 + gamma x sqrt(2 phif + Vsb)。

    画成直线，斜率 gamma = sqrt(2 x q x eps x 掺杂) / Cox。phif 自己也和掺杂有关，来回代几次就好。
    """
    na = 1e17
    for _ in range(30):
        two_phi = 2 * vt(temp) * log(na / ni(temp))
        gamma = line([sqrt(two_phi + s) for s in vsb], vth)[1]
        na = (gamma * EPS_OX / tox) ** 2 / (2 * EPS_SI * Q)
    return na, gamma


def fit(volts: list[float], by_body: dict, tox: float, temp: float, ratio: float) -> dict:
    """ratio：宽 / 长。by_body：{源衬电压: 漏压 0.05 V 时的电流曲线}。返回三个数和装好它们的电容。"""
    crit = 1e-7 * ratio                       # 阈值的约定：电流达到 100 nA x 宽 / 长
    vsb, low = sorted(by_body), by_body[0]
    vth = [crossing(volts, by_body[s], crit) for s in vsb]
    na, gamma = doping_from_body(vsb, vth, tox, temp)
    steep = max((b - a) / (d - c) for a, b, c, d in zip(low, low[1:], volts, volts[1:]))
    mu = 300.0
    for _ in range(4):                        # 迁移率和平带电压互相牵连，轮流定
        lo, hi = -2.0, 0.5
        for _ in range(30):                   # 二分：平带电压越高，同样的栅压电流越小
            vfb = (lo + hi) / 2
            m = Mos(tox, na, vfb=vfb, temp=temp)
            lo, hi = (vfb, hi) if mu * ratio * current(m, vth[0], 0.05) > crit else (lo, vfb)
        rise = [current(m, vth[0] + 0.1 * k + 0.02, 0.05) - current(m, vth[0] + 0.1 * k, 0.05)
                for k in range(1, 6)]
        mu = steep / (max(rise) / 0.02) / ratio
    return dict(na=na, gamma=gamma, vfb=vfb, mu=mu, mos=m, vsb=vsb, vth=vth)


def load(real: bool) -> dict:
    """要对的那只管子：曲线、氧化层厚度、温度、宽 / 长、电源电压。"""
    if real:
        d, b = columns("ihp_nmos.csv"), columns("ihp_body.csv")
        return dict(volts=d["Vg"], low=d["L10 Vd0.05"], high=d["L10 Vd1.2"], name="量到的",
                    body={s: b[f"Vsb{s:g}"] for s in (0, 0.3, 0.6, 0.9, 1.2)},
                    tox=2.65e-7, temp=300.15, ratio=1.0, top=1.2)
    got, k = curves(ASKS), len(BODY)
    return dict(volts=V, low=got[0], high=got[k], name="ngspice", body=dict(zip(BODY, got)),
                drain=got[k + 1:],
                tox=4.148e-7, temp=298.15, ratio=WIDTH["nfet_01v8"] / 20, top=1.8)


def main() -> None:
    t = load("--real" in sys.argv)
    volts, name, top = t["volts"], t["name"], t["top"]
    f = fit(volts, t["body"], t["tox"], t["temp"], t["ratio"])
    m, k = f["mos"], f["mu"] * t["ratio"]
    if "--json" in sys.argv:
        fine = [v / 50 for v in range(round(top * 50) + 1)]
        drain = [dict(vg=g, ngspice=c,
                      mine=[k * current(m, g, v, steps=32) if v else 0.0 for v in V[::5]])
                 for g, c in zip(GATES, t.get("drain", []))]
        answer(dict(na=f["na"], mu=f["mu"], vfb=f["vfb"], volts=volts, low=t["low"], high=t["high"],
                    fine=fine, mine_low=[k * current(m, v, 0.05) for v in fine],
                    mine_high=[k * current(m, v, top) for v in fine], drain=drain, vd=V))
        return
    ideal = -(EG / 2 + vt(t["temp"]) * log(f["na"] / ni(t["temp"])))
    print("一、源极比衬底高多少，阈值升到多少")
    print("   " + "　".join(f"{s:g} V → {v:.3f}" for s, v in zip(f["vsb"], f["vth"])))
    print(f"   gamma = {f['gamma']:.3f} V^0.5，沟道的掺杂 {f['na']:.2e} /cm3")
    print(f"二、再取两个数：平带电压 {f['vfb']:.3f} V（理想的 N 型多晶硅栅是 {ideal:.3f}），"
          f"迁移率 {f['mu']:.0f} cm2/Vs")
    print("三、下面全是预测")
    rows = []
    for v in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.4, 1.6, 1.8):
        if v <= top:
            row = [f"{v:.1f}"]
            for vd, truth in ((0.05, t["low"]), (top, t["high"])):
                mine, right = k * current(m, v, vd), at(volts, truth, v)
                row += [f"{mine:.2e}", f"{right:.2e}", f"{mine / right:.2f}"]
            rows.append(row)
    table(["栅压 V", "漏压 0.05 V：预测", name, "比值", f"漏压 {top:g} V：预测", name, "比值"], rows)
    a, b = (crossing(volts, t["low"], 1e-7 * t["ratio"] / x) for x in (100, 10))
    mine = (b - a) * log(10) / log(current(m, b, 0.05) / current(m, a, 0.05))
    print(f"   低于阈值时，每小十倍要降：预测 {mine * 1e3:.1f} mV，{name} {(b - a) * 1e3:.1f} mV")


if __name__ == "__main__":
    main()
