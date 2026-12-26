#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-名字 用的就是它。

每一项先打印你的数，再说合不合格；全部合格，最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import re
import sys
from decimal import Decimal, getcontext
from math import exp, log10, sqrt
from pathlib import Path

import diode
from iv import ideal
from mos import Mos, current
from show import columns, crossing, table
from silicon import EPS_OX, EPS_SI, Q
from textbook import depletion, threshold

HERE = Path(__file__).resolve().parent
TOX, NA, VFB = 4.148e-7, 4.4e17, -0.892
ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= good
    print(("  ok    " if good else "  不对  ") + text)


def answers(name: str, folder: str, keys: list[str]) -> dict[str, float]:
    """从“名字 = 数  说明”这样的文本里取数。没有填的算 nan。"""
    text = (HERE / folder / f"{name}.txt").read_text(encoding="utf-8")
    got = dict(re.findall(r"^(\w+)\s*=\s*([-+.\deE]+)", text, re.M))
    empty = [k for k in keys if k not in got]
    if empty:
        verdict(False, "还没有填：" + "、".join(empty))
    return {k: float(got.get(k, "nan")) for k in keys}


def load(name: str, folder: str):
    """把练习的 .py 当模块读进来。"""
    spec = importlib.util.spec_from_file_location(name, HERE / folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ledger(folder: str) -> None:
    j, t = depletion(1e16, 1e18, -1.8, soft=False), threshold(TOX, NA, VFB)
    area, more = 0.65e-4 * 0.15e-4, threshold(TOX, 1e18, VFB)
    keep = current(Mos(TOX, 1e18, VFB), 1.8, 1.8) / current(Mos(TOX, NA, VFB), 1.8, 1.8)
    want = dict(width_nm=j["w"] * 1e7, field_kV=j["emax"] / 1e3, atoms=area * t["wd"] * NA,
                electrons=EPS_OX / TOX * (1.8 - 0.72) * area / Q,
                vth_up_mV=(more["vth"] - t["vth"]) * 1e3, left=keep)
    got = answers("ledger", folder, list(want))
    for k, v in want.items():
        if got[k] == got[k]:
            limit = 0.15 if k == "left" else 0.03
            verdict(abs(got[k] / v - 1) <= limit, f"{k} = {got[k]:g}")
    if got["left"] == got["left"]:
        print(f"        电流剩下几成，仿真器算出来是 {keep:.3f}")


def thermo(folder: str) -> None:
    d = columns("unknown.csv")
    low, high = d["Vd0.05"], d["Vd1.2"]
    vt, vt_high = crossing(d["Vg"], low, 1e-7), crossing(d["Vg"], high, 1e-7)
    ten = (crossing(d["Vg"], low, 1e-8) - crossing(d["Vg"], low, 1e-9)) * 1e3
    got = answers("thermo", folder, ["vt_low", "vt_high", "swing", "celsius"])
    for k, v, limit in (("vt_low", vt, 0.004), ("vt_high", vt_high, 0.004), ("swing", ten, 2)):
        if got[k] == got[k]:
            verdict(abs(got[k] - v) <= limit, f"{k} = {got[k]:g}")
    if got["celsius"] == got["celsius"]:
        verdict(abs(got["celsius"] - 125) <= 12, f"celsius = {got['celsius']:g}")


def flux(folder: str) -> None:
    bern = load("flux", folder).bern
    getcontext().prec = 60
    worst, where = 0.0, 0.0
    for size in (0.0, 1e-17, 1e-12, 1e-9, 1e-6, 1e-3, 0.03, 0.5, 5.0, 40.0, 300.0, 800.0):
        for u in {size, -size}:
            true = float(Decimal(u) / (Decimal(u).exp() - 1)) if u else 1.0
            try:
                miss = abs(bern(u) - true) / (true if true > 1e-30 else 1.0)
            except ArithmeticError as e:
                miss = float("inf")
                print(f"        u = {u:g}：{type(e).__name__}")
            if miss > worst:
                worst, where = miss, u
    verdict(worst < 1e-9, f"和 60 位精度算出来的比，最多差 {worst:.1e}（u = {where:g}）")
    diode.bern = bern
    try:
        d = diode.junction(1e17, 1e18)
        for v in (0.1, 0.3, 0.6, -1.0):
            if v < 0:
                d = diode.junction(1e17, 1e18)
            d.solve(v)
            j = d.current()
            verdict(abs(j / ideal(v) - 1) < 0.01, f"{v:+.1f} V：电流是理想公式的 {j / ideal(v):.3f} 倍")
    except (ArithmeticError, RuntimeError) as e:
        verdict(False, f"仿真器停下了：{e}")


def cv(folder: str) -> None:
    profile = load("cv", folder).profile
    area = 37500e-8

    def made_up(doping) -> tuple[list[float], list[float]]:
        """掺杂已知的结：边缘每往里挪 1 纳米，电压加 q N w dw / eps，电容变成 eps x 面积 / w。"""
        w, v, volts, farads = 8e-6, 0.0, [], []
        while w < 2.2e-5:
            volts.append(-v)
            farads.append(EPS_SI * area / w)
            for _ in range(20):
                v += Q * doping(w) * w * 1e-8 / EPS_SI
                w += 1e-8
        return volts, farads
    for name, doping in (("处处 1.5e17", lambda x: 1.5e17),
                         ("越深越浓", lambda x: 1e17 * (1 + x / 1e-5))):
        out = profile(*made_up(doping), area)
        miss = max((abs(n / doping(x) - 1) for x, n in out), default=9.0)
        verdict(miss < 0.05 and len(out) > 5, f"假的结（{name}）：掺杂最多算错 {miss:.1%}")
    d = columns("ihp_junction.csv")
    pairs = [(v, c) for v, c in zip(d["V"], d["C"]) if v <= 0]
    out = sorted(profile([v for v, _ in pairs], [c for _, c in pairs], area))
    table(["真的结，深度 nm", "掺杂 /cm3"], [[f"{x * 1e7:.0f}", f"{n:.2e}"] for x, n in out[::4]],
          "        ")
    for depth, want in ((1.2e-5, 1.48e17), (1.6e-5, 1.95e17), (1.9e-5, 2.63e17)):
        x, n = min(out, key=lambda p: abs(p[0] - depth), default=(0.0, 0.0))
        verdict(abs(x - depth) < 5e-7 and abs(n / want - 1) < 0.08,
                f"{depth * 1e7:.0f} nm 附近：{x * 1e7:.0f} nm 处掺了 {n:.2e}")


def channel(folder: str) -> None:
    a = answers("channel", folder, ["surface", "deep", "depth_nm"])
    if not ok:
        return
    top, deep, depth = a["surface"], a["deep"], a["depth_nm"] * 1e-7
    verdict(1e15 <= min(top, deep) and max(top, deep) <= 5e18, f"掺杂 {top:.1e} 和 {deep:.1e}")

    def doping(x: float) -> float:            # 扩散让台阶变缓：过渡段大约 10 纳米
        u = (x - depth) / 4e-7
        return top * (deep / top) ** (1 / (1 + exp(-max(-60.0, min(60.0, u)))))
    m, lo, hi = Mos(TOX, doping, vfb=-1.0), -1.0, 3.0
    for _ in range(40):                       # 阈值：每平方厘米攒到 2 nC 的电子
        vth = (lo + hi) / 2
        lo, hi = (lo, vth) if m.solve(vth).sheet() > 2e-9 else (vth, hi)
    verdict(0.28 <= vth <= 0.35, f"阈值 {vth:.3f} V")
    m.solve(vth - 0.1)
    wide = EPS_SI * (1 / m.cap(False) - 1 / m.cox)              # 两只电容串联，拆出硅的那一只
    reach = sqrt(EPS_SI * TOX * wide / EPS_OX)
    verdict(wide <= 3.6e-6, f"耗尽层 {wide * 1e7:.1f} nm；漏极的影响每 {reach * 1e7:.1f} nm 少到 1/e")
    ten = 100 / log10(m.solve(vth - 0.1).sheet() / m.solve(vth - 0.2).sheet())
    print(f"        顺便量了：每小十倍要降 {ten:.1f} mV")


def main(argv: list[str]) -> int:
    jobs = dict(ledger=ledger, thermo=thermo, flux=flux, cv=cv, channel=channel)
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    jobs[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
