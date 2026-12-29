#!/usr/bin/env python3
"""make check：把这一章的结论各抽查一项，再确认几份故意弄坏的确实会被看出来。"""
from __future__ import annotations

import os
import subprocess
import sys

import bandgap
import esd
import ldo
import osc
import pll
import por
import restemp
import shift
import wake
from anlib import HERE, at, parallel

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def program(*args: str, **env: str) -> tuple[int, str]:
    """像读者一样运行一个脚本，返回退出码和最后一行。"""
    clean = {k: v for k, v in os.environ.items() if k not in ("DUT", "BANDGAP", "RESET")}
    p = subprocess.run([sys.executable, "-B", *args], cwd=HERE, env={**clean, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout.strip().splitlines()[-1]


def main() -> int:
    # 带隙基准：R2 选对了几乎不随温度变，选错了看得出来；坏的两份都起不来
    (t, ref, _, _), (t2, ref2, _, _) = parallel(bandgap.sweep, (312, 352))
    good, off = 1000 * bandgap.quality(t, ref)[0], 1000 * bandgap.quality(t2, ref2)[0]
    expect(good < 6 < 25 < off, f"带隙基准从 -40 到 125 °C：R2 = 312 µm 变 {good:.1f} mV，352 µm 变 {off:.1f} mV")
    for dut in ("bandgap.spice", "bugs/bandgap_nostart.spice", "bugs/bandgap_swapped.spice"):
        code, last = program("bandgap.py", "start", DUT=dut)
        expect((code == 0) == (dut == "bandgap.spice"), f"上电测试，{dut}：{last}")

    # 稳压器：时间里看到的振荡，和绕一圈量出来的相位裕度，说的是同一件事
    (small, large) = parallel(lambda c: ldo.judge(*ldo.step(c[1], c[2])), (ldo.CAPS[3], ldo.CAPS[0]))
    m = [x[2] for x in parallel(lambda c: ldo.loop(c[1], c[2]), (ldo.CAPS[3], ldo.CAPS[0]))]
    expect(small[1] > 0.1 and m[0] < 0 and large[1] < 1e-3 and m[1] > 20, f"稳压器：100 pF 时停不下来（晃 {1000 * small[1]:.0f} mV，相位裕度 {m[0]:.0f}°），1 µF 时安静（{m[1]:.0f}°）")

    # 复位
    for dut in ("por.spice", "por_rc.spice"):
        for what, name in (("ramp", "五种上电速度"), ("dip", "电源掉下去")):
            code, last = program("por.py", what, DUT=dut)
            expect((code == 0) == (dut == "por.spice"), f"{dut}，{name}：{last}")
    part = restemp.PARTS[1]
    (got, want) = restemp.ohms((*part, False)), restemp.formula(*part)
    expect(abs(got[4] / got[2] - want[4] / want[2]) < 1e-3, f"2000 Ω 那种电阻，125 °C 时比 25 °C 时{100 * (got[4] / got[2] - 1):+.1f}%，模型文件的公式也是 {100 * (want[4] / want[2] - 1):+.1f}%")
    cold, hot = parallel(lambda t: 1e6 * por.wait(t, por.release(*por.ramp_run(10e-3, temp=t))[1]), (-40, 125))
    expect(cold > 1.2 * hot, f"所以复位的等待越热越短：-40 °C 时 {cold:.1f} µs，125 °C 时 {hot:.1f} µs")
    a, b = parallel(wake.wake, (1, 2))
    expect(16 < sum(x != y for x, y in zip(a, b)) < 48, f"64 个环通电以后：两颗芯片有 {sum(x != y for x, y in zip(a, b))} 位不同")

    # 振荡器和锁相环
    f = osc.vco(0.9)[0]
    vs, fs = osc.saved()
    expect(abs(f / fs[vs.index(0.9)] - 1) < 0.02, f"振荡器在 0.90 V 时 {f / 1e6:.1f} MHz，和 vco_curve.csv 相差 2% 以内")
    h, w = 2e-9, 2 * osc.pi * osc.F0
    got, want = osc.tank(h, "trap")[0] / osc.F0 - 1, osc.turned(w, h) / (w * h) - 1
    expect(abs(got - want) < 20e-6, f"步长 2 ns 时，25 MHz 被量成差 {1e6 * got:.0f} ppm，公式说 {1e6 * want:.0f} ppm")
    q = [pll.report(pll.simulate(*x[1:], 60e-6)[0])["lock"] for x in pll.FILTERS]
    expect(q[1] * 1.5 < min(q[0], q[2]), "锁相环，电阻太小、合适、太大：" + "、".join(f"{1e6 * x:.0f}" for x in q) + " µs 锁定")
    slow = pll.report(pll.simulate(*pll.SLOW, 60e-6, dt=2e-9)[0])["lock"]
    expect(slow is None, "电容大 30 倍的环，只看 60 µs 会得出“没有锁定”")

    # 电平转换、静电
    ok, weak = parallel(lambda c: shift.switch(*c)[1:], ((1.8,), (1.08, "ss", -40)))
    expect(ok[0] is not None and weak[0] is None, f"电平转换：1.8 V 翻得过去；同样的尺寸，1.08 V、ss、-40 °C 翻不过去，一直流 {1e6 * weak[2]:.0f} µA")
    (bare, safe) = parallel(lambda k: max(esd.zap(esd.KINDS[k][1], 2000, f"check{k}")[1]), (0, 2))
    expect(bare > 1000 > 15 > safe, f"人体模型 2000 V：没有保护时引脚到 {bare:.0f} V，有保护时 {safe:.1f} V")

    # 合起来
    ways = ({}, {"BANDGAP": "bugs/bandgap_nostart.spice"}, {"RESET": "por_rc"})
    for env, (code, last) in zip(ways, parallel(lambda e: program("powerup.py", **e), ways)):
        expect(code == (1 if env else 0), f"全部接起来{'，' + '、'.join(env.values()) if env else ''}：{last}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
