#!/usr/bin/env python3
"""上电复位：电源升得快、升得慢、中途掉一下，复位该来的时候来不来。

    python3 por.py ramp      五种上电速度，看撤销复位时电源到了多少伏（make por；make por-rc 换成只有电阻电容的那种）
    python3 por.py dip       电源中途掉下去又回来，有没有重新复位（make por-dip，加 DUT=por_rc.spice 看另一种）
    python3 por.py temp      冷和热的时候，在多少伏撤销复位，过了那个电压又等多久（make por-temp）

要求：电源在 1.5 V 和 2.4 V 之间时 rst_n 必须是 0。2.4 V 以上带隙基准才准；1.5 V 以下比较器自己都没有电，rst_n 说了不算。
环境变量 DUT 换一份电路文件。加 --json 只输出数据，画图用。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from anlib import at, deck, parallel, run, slim

DUT = os.environ.get("DUT") or "por.spice"
VALID, ENOUGH = 1.5, 2.4                         # 伏


def simulate(points: list[tuple[float, float]], dut: str = DUT, name: str = "por", corner: str = "tt", temp: float = 25):
    """电源按 points（秒，伏）走，返回时间、电源、rst_n 三列。"""
    stop = points[-1][0]
    pwl = " ".join(f"{t:g} {v:g}" for t, v in points)
    sub = "por_rc" if Path(dut).stem == "por_rc" else "por"
    r = run(deck(f'.include "{dut}"', f"Vdd vdd 0 PWL({pwl})", f"x1 rst_n vdd {sub}", "CL rst_n 0 20f", corner=corner, temp=temp,
                 control=[f"tran {stop / 4000} {stop} 0 {stop / 1000} uic", f"wrdata build/{name}.txt v(vdd) v(rst_n)"]), name)
    return r.data(f"{name}.txt")


def release(t, v, q) -> tuple[float, float] | None:
    """rst_n 最后一次从 0 变成 1 的时刻，和当时的电源电压；从来没有是 0 过就返回 None。"""
    low = [k for k in range(len(t)) if v[k] > 0.3 and q[k] < v[k] / 2]
    return (t[low[-1]], v[low[-1]]) if low else None


def holds(v, q) -> bool:
    """1.5 V 和 2.4 V 之间 rst_n 一直是 0。"""
    return all(b < a / 2 for a, b in zip(v, q) if VALID <= a < ENOUGH)


RAMPS = (10e-6, 100e-6, 1e-3, 10e-3, 100e-3)


def ramp_run(ramp: float, dut: str = DUT, corner: str = "tt", temp: float = 25):
    return simulate([(0, 0), (ramp, 3.3), (ramp * 1.1 + 60e-6, 3.3)], dut, f"por_{Path(dut).stem}_{ramp:g}_{corner}_{temp}", corner, temp)


def ramp(js: bool) -> None:
    waves = parallel(ramp_run, RAMPS)
    if js:
        print(json.dumps([{"ramp": r, **dict(zip("tvq", slim(*w)))} for r, w in zip(RAMPS, waves)]))
        return
    ok = True
    for r, (t, v, q) in zip(RAMPS, waves):
        good, rel = holds(v, q), release(t, v, q)
        ok &= good
        print(f"  {1000 * r:6.2f} ms 升到 3.3 V：" + (f"通电 {1000 * rel[0]:7.3f} ms 时撤销复位，电源那时是 {rel[1]:.2f} V" if rel else "从头到尾没有复位过") + ("" if good else "   不对"))
    print(f"PASS  电源不到 {ENOUGH} V 的时候，每一次都还在复位" if ok else f"FAIL  电源还不到 {ENOUGH} V，已经不复位了")
    sys.exit(0 if ok else 1)


DIPS = ((2.8, 5e-6), (1.5, 1e-6), (1.5, 5e-6), (1.5, 50e-6), (0.5, 5e-6), (0.5, 50e-6))


def dip_run(low: float, width: float, dut: str = DUT):
    a = 100e-6
    return simulate([(0, 0), (20e-6, 3.3), (a, 3.3), (a + 0.5e-6, low), (a + 0.5e-6 + width, low), (a + 1e-6 + width, 3.3), (a + 101e-6 + width, 3.3)], dut, f"por_{Path(dut).stem}_dip_{low:g}_{width:g}")


def dip(js: bool) -> None:
    waves = parallel(lambda d: dip_run(*d), DIPS)
    if js:
        print(json.dumps([{"low": d[0], "width": d[1], **dict(zip("tvq", slim(*w)))} for d, w in zip(DIPS, waves)]))
        return
    ok = True
    for (low, width), (t, v, q) in zip(DIPS, waves):
        back = next(x for x, a in zip(t, v) if x > 100.5e-6 + width and a >= 3.0)          # 电源回到 3 V 的那一刻，rst_n 是不是 0
        again, want = at(t, q, back) < 1.0, low < ENOUGH
        ok &= again == want
        print(f"  掉到 {low} V，{1e6 * width:>3.0f} µs：" + ("重新复位了" if again else "没有重新复位") + ("" if again == want else "   不对"))
    print("PASS  掉得太低就重新复位，只掉一点点不理会" if ok else "FAIL  电源掉到了不能工作的地方，却没有重新复位")
    sys.exit(0 if ok else 1)


def wait(temp: float, level: float) -> float:
    """电源 10 µs 就升好，从它经过 level 伏算起，又等了多少秒才撤销复位。"""
    return release(*ramp_run(10e-6, temp=temp))[0] - 10e-6 * level / 3.3


def temp(js: bool) -> None:
    temps = (-40, 0, 25, 85, 125)
    jobs = [(t, c) for t in temps for c in ("ss", "tt", "ff")]
    got = {j: release(*w)[1] for j, w in zip(jobs, parallel(lambda j: ramp_run(10e-3, corner=j[1], temp=j[0]), jobs))}
    late = dict(zip(temps, parallel(lambda t: wait(t, got[t, "tt"]), temps)))
    if js:
        print(json.dumps([[t, c, v] for (t, c), v in got.items()]))
        return
    print("撤销复位时的电源电压，电源 10 ms 升到 3.3 V")
    print("  温度 °C      ss       tt       ff      过了门槛再等（tt）")
    for t in temps:
        print(f"  {t:>6}   " + " ".join(f"{got[t, c]:6.2f} V" for c in ("ss", "tt", "ff")) + f"{1e6 * late[t]:18.1f} µs")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "ramp"
    table = {"ramp": ramp, "dip": dip, "temp": temp}
    if what not in table:
        sys.exit(__doc__)
    table[what]("--json" in sys.argv)
