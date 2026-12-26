#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印量到的数，再说合不合格；全部合格最后一行是 PASS。
"""
from __future__ import annotations

import re
import sys

import pll
import por
import shift
from anlib import HERE, at, deck, parallel, run

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= good
    print(("  ok    " if good else "  不对  ") + text)


def numbers(name: str, folder: str, want: tuple[str, ...]) -> list[float]:
    """读“名字 = 数”那几行。"""
    text = (HERE / folder / f"{name}.txt").read_text(encoding="utf-8")
    got = {k.lower(): float(v) for k, v in re.findall(r"^\s*(\w+)\s*=\s*([\d.]+)", text, re.M)}
    if any(k.lower() not in got for k in want):
        sys.exit(f"{folder}/{name}.txt 里要有这几行：" + "、".join(f"{k} = …" for k in want))
    return [got[k.lower()] for k in want]


def ratio(folder: str) -> None:
    r1, r2 = numbers("ratio", folder, ("r1", "r2"))
    r = run(deck('.include "bandgap.spice"', "Vdd vdd 0 3.3", f"x1 ref vdd bandgap r1={r1} r2={r2} n=24", control=["dc temp -40 125 5", "wrdata build/ex_ratio.txt v(ref) i(vdd)"]), "ex_ratio")
    t, ref, i = r.data("ex_ratio.txt")
    amp, spread = -1e6 * at(t, i, 25), 1000 * (max(ref) - min(ref))
    verdict(24 <= amp <= 27, f"25 °C 时一共用 {amp:.1f} µA，要在 24 – 27 µA（和 8 只的时候差不多）")
    verdict(spread <= 6, f"-40 – 125 °C 之间 ref 变 {spread:.1f} mV，最多 6 mV；25 °C 时是 {at(t, ref, 25):.4f} V")


def start(folder: str) -> None:
    def one(c):
        ramp, corner, temp = c
        n = f"ex_start_{ramp:g}_{corner}_{temp}"
        r = run(deck(f'.include "{folder}/start.spice"', f"Vdd vdd 0 PWL(0 0 {ramp} 3.3)", "x1 ref vdd bandgap", corner=corner, temp=temp, control=[f"tran {ramp / 100} {5 * ramp + 300e-6} uic", f"wrdata build/{n}.txt v(ref) i(vdd)"]), n)
        _, ref, i = r.data(f"{n}.txt")
        return ref[-1], -1e6 * i[-1]
    cases = [(100e-6, "tt", 25), (10e-6, "tt", 25), (1e-3, "ss", -40), (10e-6, "ss", -40), (1e-3, "ff", 125)]
    for (ramp, corner, temp), (ref, amp) in zip(cases, parallel(one, cases)):
        verdict(abs(ref - 1.23) < 0.012 and amp < 36, f"{corner}，{temp:>3} °C，{1e6 * ramp:>4.0f} µs 上电：ref = {ref:.3f} V（要 1.218 – 1.242），电源电流 {amp:.0f} µA（最多 36）")


def reset(folder: str) -> None:
    dut, top = f"{folder}/por.spice", 2.5

    def ramp(c):
        t_up, vmax, temp = c
        return por.simulate([(0, 0), (t_up, vmax), (1.1 * t_up + 300e-6, vmax)], dut, f"ex_por_{t_up:g}_{temp}", temp=temp)
    cases = [(100e-6, top, 25), (1e-3, top, 25), (10e-3, top, 25), (10e-3, 2.375, -40), (10e-6, top, 25)]
    waves = parallel(ramp, cases)
    for (t_up, vmax, temp), (t, v, q) in zip(cases[:3], waves):
        rel = por.release(t, v, q)
        gone, quiet = rel is not None and rel[0] < t[-1] - 1e-6, all(b < a / 2 for a, b in zip(v, q) if 1.3 <= a < 1.8)
        verdict(gone and quiet and rel[1] >= 1.85, f"{1000 * t_up:5.1f} ms 升到 2.5 V：" + ("一直没有撤销复位" if rel and not gone else f"电源 {rel[1]:.2f} V 时撤销复位，要在 1.85 V 以上" if rel else "从头到尾没有复位过"))
    t, v, q = waves[3]
    rel = por.release(t, v, q)
    verdict(rel is not None and rel[0] < t[-1] - 1e-6, "-40 °C，电源只有 2.375 V（低 5%）：" + ("撤销了复位" if rel and rel[0] < t[-1] - 1e-6 else "应当撤销复位，却没有"))
    t, v, q = waves[4]
    rel = por.release(t, v, q)
    late = 1e6 * (rel[0] - 10e-6) if rel else 0.0
    verdict(25 <= late < 250, f"电源 10 µs 就升好了：又等了 {late:.0f} µs，至少要 25 µs" if late < 250 else "电源 10 µs 就升好了，复位却一直没有撤销")
    a = 200e-6
    t, v, q = por.simulate([(0, 0), (20e-6, top), (a, top), (a + 1e-6, 1.4), (a + 4e-6, 1.4), (a + 5e-6, top), (a + 105e-6, top)], dut, "ex_por_dip")
    verdict(at(t, q, a - 5e-6) > 1.2 and at(t, q, a + 6e-6) < 1.0, "电源掉到 1.4 V、3 µs：" + ("重新复位了" if at(t, q, a + 6e-6) < 1.0 else "没有重新复位"))


def loop_filter(folder: str) -> None:
    r, c1, c2 = numbers("filter", folder, ("R", "C1", "C2"))
    verdict(c1 + c2 <= 80, f"两只电容合计 {c1 + c2:g} pF，最多 80 pF（芯片上每 pF 大约占 500 µm²）")
    q = pll.report(pll.simulate(r, c1 * 1e-12, c2 * 1e-12, 60e-6)[0])
    verdict(q["lock"] is not None and q["lock"] <= 10e-6, (f"{1e6 * q['lock']:.1f} µs 锁定" if q["lock"] is not None else "60 µs 了还没有锁定") + "，最多 10 µs")
    verdict(q["peak"] <= 280e6, f"最高冲到 {q['peak'] / 1e6:.0f} MHz，最多 280 MHz（再快，分频器就数不过来了）")


def down(folder: str) -> None:
    wn, wp, lp = numbers("down", folder, ("wn", "wp", "lp"))
    verdict(wn >= 0.42 and wp >= 0.42 and lp >= 0.5, f"wn = {wn:g}，wp = {wp:g}，lp = {lp:g}（工艺允许的最小值：宽 0.42，长 0.5）")
    cases = (("1.2 V，tt，25 °C  ", (1.2,)), ("1.08 V，ss，-40 °C", (1.08, "ss", -40)), ("1.08 V，fs，-40 °C", (1.08, "fs", -40)))
    for (name, c), (_, up, dn, amp) in zip(cases, parallel(lambda c: shift.switch(*c[1], wn=wn, wp=wp, lp=lp), cases)):
        verdict(up is not None and dn is not None and max(up, dn) <= 4e-9, f"{name}：" + (f"上升晚 {1e9 * up:.2f} ns，下降晚 {1e9 * dn:.2f} ns，都要在 4 ns 以内" if up and dn else f"翻不过去，3.3 V 电源一直流 {1e6 * amp:.0f} µA"))


if __name__ == "__main__":
    name, folder = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ex"
    if not list((HERE / folder).glob(name + ".*")):
        sys.exit(f"没有找到 {folder}/{name}.*")
    {"ratio": ratio, "start": start, "por": reset, "filter": loop_filter, "down": down}[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    sys.exit(0 if ok else 1)
