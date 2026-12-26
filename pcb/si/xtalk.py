"""串扰：一根线在动，旁边那根本来不动的线上看见多少。

两根线拆成两种走法：偶模（一起升）和奇模（一升一降），各自是一根普通的线，用 line.py 跑，再叠起来。

    python3 xtalk.py                 同样两根线，只把铜平面推远：0.10 – 1.5 mm
    python3 xtalk.py --gap           平面不动，把两根线拉开；再在中间塞一根接地的线
"""
import math
import sys

import field
import line
from show import answer, plant, table

W, T, ER, H = 0.35, 0.035, 4.4, 0.21              # 50 Ω 的外层走线
MM, TR = 50.0, 0.32e-9                            # 并排走 50 mm，边沿 0.32 ns


def noise(modes, mm=MM, tr=TR):
    """两根线两头都接了 Z0 的电阻，一根送 1 V 的边沿，另一根的近端和远端各看见多少（占信号的几分之几）。"""
    match, waves = math.sqrt(modes[0][0] * modes[1][0]), []
    for z0, ps in modes:
        a, b = line.line(z0, mm * ps * 1e-12)
        nodes = {"近": [a, line.Source(line.ramp(2.0, tr), match)], "远": [b, line.Source(0.0, match)]}
        waves.append(line.run(nodes, 1.5e-9 + tr)[1])
    even, odd = waves
    near = [(e - o) / 2 for e, o in zip(even["近"], odd["近"])]         # 安静的那根 =（偶 − 奇）/ 2
    far = [(e - o) / 2 for e, o in zip(even["远"], odd["远"])]
    return near, far


def guarded(w, gap, h, t, er):
    """两根线中间塞一根一样宽、处处接地的线，再算一次偶模和奇模。"""
    walls = [field.trace(x, w, t) for x in (0.0, w + gap, (w + gap) / 2)]
    modes = [field.charges(walls, [1.0, 0.0, 0.0], h, e)[:2] for e in (er, 1.0)]
    out = []
    for sign in (1, -1):
        c, air = (own + sign * other for own, other in modes)
        out.append((1 / (field.C0 * math.sqrt(c * air)), math.sqrt(c / air) / field.C0 * 1e9))
    return out


def peak(wave):
    return max(wave, key=abs)


def main():
    plant(field, line, sys.modules[__name__])
    if "--gap" in sys.argv:
        cases = [(f"边到边 {g:.2f} mm", field.two(W, g, H, T, ER)) for g in (0.35, 0.70, 1.05, 2.10)]
        cases.append(("1.05 mm，中间接地线", guarded(W, 1.05, H, T, ER)))
        head = f"平面在下面 {H} mm，线宽 {W} mm"
    else:
        cases = [(f"平面离 {h:.2f} mm", field.two(W, 0.70, h, T, ER)) for h in (0.10, 0.21, 0.40, 0.80, 1.50)]
        head = f"线宽 {W} mm，边到边 0.70 mm（中心距是线宽的三倍），只有平面在动"
    out = [(name, modes, *noise(modes)) for name, modes in cases]
    show = [(name, f"{m[0][0]:.1f}", f"{m[1][0]:.1f}", f"{100 * peak(n):.1f} %", f"{100 * peak(f):.1f} %")
            for name, m, n, f in out]
    if answer({name: {"near": n[::5], "far": f[::5], "row": r[3:]} for (name, _, n, f), r in zip(out, show)}):
        return
    print(f"{head}；并排走 {MM:g} mm，边沿 {TR * 1e9:g} ns")
    table(("", "偶模 Ω", "奇模 Ω", "近端串扰", "远端串扰"), show)


if __name__ == "__main__":
    main()
