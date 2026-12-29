"""仿真器打印一个数，模型文件写着另一个：两种电阻的温度，一步一步查。要 ngspice 和器件的模型（python3 tools/setup.py --spice）。

    python3 temper.py file          两种电阻从 0 到 125 °C：照文件里的系数笔算、厂家的文件原样仿真、补过以后仿真
    python3 temper.py small         不用工艺库，四个 1000 Ω 的电阻：温度系数写在哪里才算数
    python3 temper.py steps         P 阱电阻的电导为什么只能一格一格地变
    python3 temper.py silicon       P 阱电阻：硅片上量到多少（data/well_resistors.csv）

厂家的文件一个字都不改。补过的一份是 .tools/pdk/sky130_spice/resistors_fixed.spice，由 tools/setup_spice.py 生成，改了哪两处写在那里的 FIXES。
"""
from __future__ import annotations

import csv
import re
import subprocess
import sys

from kit import B, CONT, DATA, HERE, SPICE, have, ngspice, table
from zoo import P, run

T = (0, 25, 50, 100, 125)
POLY, WELL = P + "res_xhigh_po w=1.41 l=14.1", P + "res_iso_pw w=2.65 l="


def written() -> dict:
    """厂家的文件里写着的系数：{名字: (tc1, tc2, 参考温度)}。只读原文，不经过仿真器。"""
    text = (SPICE / "models" / CONT / "models_resistors.spice").read_text()
    a, b, c = re.search(r"\.model resbody r tc1 = \{(\S+?)\*sw_sky130_fd_pr__res_xhigh_po_rs\} tc2 = (\S+) tnom = (\S+)", text).groups()
    fixed, per_ohm = re.match(r"(-?[\d.]+e-?\d+)(-[\d.]+e-?\d+)$", a).groups()
    par = dict(re.findall(r"(?m)^\+ (tref|vvt|ut) = (\S+)", text))
    return {"poly": (float(fixed) + float(per_ohm) * 2000, float(b), float(c)), "well": (float(par["vvt"]), float(par["ut"]), float(par["tref"]))}


def factor(tc: tuple, t: float) -> float:
    """和 25 °C 时相比是几倍"""
    f = lambda x: 1 + tc[0] * (x - tc[2]) + tc[1] * (x - tc[2]) ** 2      # noqa: E731
    return f(t) / f(25)


def ohms(parts: list[str], corner: str, temps=T) -> list[list[float]]:
    """每个电阻通 1 µA，读电压。每个温度一行。"""
    n, lines, ctl = len(parts), [], []
    for k, x in enumerate(parts):
        lines += [f"i{k} 0 n{k} 1u", f"x{k} n{k} 0 0 {x}"]
    for t in temps:
        ctl += [f"option temp={t}", "op"] + [f'echo "R $&v(n{k})"' for k in range(n)]
    got = [float(m[1]) * 1e6 for m in re.finditer(r"^R (\S+)", run("temper", lines, ctl, corner), re.M)]
    return [got[k * n:k * n + n] for k in range(len(temps))]


def cmd_file() -> None:
    tc, kit, good = written(), ohms([POLY, WELL + "26.5"], "kit"), ohms([POLY, WELL + "26.5"], "tt")
    at25 = T.index(25)
    for name, key, j in (("res_xhigh_po，2000 Ω 的多晶硅", "poly", 0), ("res_iso_pw，隔离的 P 阱", "well", 1)):
        print(f"{name}：文件里写着 tc1 = {tc[key][0]:.3e}，tc2 = {tc[key][1]:.3e}，参考温度 {tc[key][2]:g} °C")
        rows = [[f"{t}", f"{100 * (factor(tc[key], t) - 1):+.1f}%", f"{a[j]:.0f}", f"{100 * (a[j] / kit[at25][j] - 1):+.1f}%", f"{b[j]:.0f}", f"{100 * (b[j] / good[at25][j] - 1):+.1f}%"] for t, a, b in zip(T, kit, good)]
        print(table(["°C", "照文件笔算", "原样仿真 Ω", "比 25 °C", "补过以后 Ω", "比 25 °C"], rows))


def cmd_small() -> None:
    """四个电阻都想要“25 °C 时 1000 Ω，tc1 = −2.47e-3，tc2 = 2.7e-6”。"""
    if not have("ngspice"):
        sys.exit("这个实验要 ngspice：python3 tools/setup.py --spice")
    warm = "(1-2.47e-3*(temper-25)+2.7e-6*(temper-25)*(temper-25))"
    ways = [("阻值是一个数，系数在 .model 里", "r0 n0 0 m 1000"), ("阻值是带 v() 的式子，系数在 .model 里", "r1 n1 0 m r={1000*(1+0*v(n1))}"),
            ("带 v() 的式子，系数写在元件这一行", "r2 n2 0 r={1000*(1+0*v(n2))} tc1=-2.47e-3 tc2=2.7e-6"), ("带 v() 的式子，自己乘上温度那一项", f"r3 n3 0 r={{1000*(1+0*v(n3))*{warm}}}")]
    text = ["* small", *(f"i{k} 0 n{k} 1m" for k in range(4)), *(w[1] for w in ways), ".model m r tc1=-2.47e-3 tc2=2.7e-6 tnom=25", ".control"]
    for t in (25, 125):
        text += [f"option temp={t}", "op"] + [f'echo "R $&v(n{k})"' for k in range(4)]
    B.mkdir(exist_ok=True)
    (B / "small.sp").write_text("\n".join([*text, ".endc", ".end", ""]))
    p = subprocess.run([ngspice(), "-b", "build/small.sp"], cwd=HERE, capture_output=True, text=True, timeout=60)
    got = [float(m[1]) * 1000 for m in re.finditer(r"^R (\S+)", p.stdout, re.M)]
    if len(got) != 8:
        sys.exit("ngspice 出错：\n" + p.stdout[-600:] + p.stderr[-600:])
    print("要的是：25 °C 时 1000 Ω，125 °C 时 1000 × (1 − 0.247 + 0.027) = 780 Ω")
    print(table(["怎么写", "25 °C Ω", "125 °C Ω"], [[w[0], f"{got[k]:.1f}", f"{got[k + 4]:.1f}"] for k, w in enumerate(ways)]))


def cmd_steps() -> None:
    """寄生二极管的串联电阻太小，电导有 4e10 S；双精度的数只有 53 位，加上它再减掉它，剩下的只能是 2^-53 × 4e10 的整数倍。"""
    dio = (SPICE / "models" / CONT / "models_diodes.spice").read_text()
    dio = dio[dio.index(".subckt  sky130_fd_pr__model__parasitic__diode_pw2dn "):]
    a, b = re.search(r"\+ rs = \{(\d+)\*(1e-12)\}", dio).groups()
    rs, area = float(a) * float(b), (26.5 + 0.52) * 2.65 / 2
    step = 2 ** -53 * area / rs
    print(f"二极管：rs = {a}*{b}，面积 {area:.1f}，串联电阻 {rs / area:.1e} Ω，电导 {area / rs:.2e} S；双精度在这里的一格是 {step:.2e} S")
    good, kit = ohms([WELL + "26.5"], "tt"), ohms([WELL + "26.5"], "kit")
    print(table(["°C", "电导该是几格", "原样仿真 Ω", "是几格"], [[f"{t}", f"{1 / g[0] / step:.2f}", f"{k[0]:.0f}", f"{1 / k[0] / step:.2f}"] for t, g, k in zip(T, good, kit)]))


def cmd_silicon() -> None:
    ref: dict = {}
    for r in csv.DictReader(open(DATA / "well_resistors.csv")):
        ref.setdefault(float(r["l_um"]), []).append((float(r["volt"]), float(r["amp"])))
    lens = sorted(ref)[:3]                                               # 再长的两条，厂家的文件原样仿真会算不完
    kit, good = (ohms([f"{WELL}{x:g}" for x in lens], c, (25,))[0] for c in ("kit", "tt"))
    rows = []
    for x, a, b in zip(lens, kit, good):
        real = sum(v * v for v, _ in ref[x]) / sum(v * i for v, i in ref[x])                 # 过原点的直线
        rows.append([f"{x:g}", f"{real:.0f}", f"{a:.0f}", f"{100 * (a / real - 1):+.0f}%", f"{b:.0f}", f"{100 * (b / real - 1):+.0f}%"])
    print("宽 2.65 µm 的 P 阱电阻，每种长度量了一个；仿真是 25 °C")
    print(table(["长 µm", "硅片 Ω", "原样仿真 Ω", "差", "补过以后 Ω", "差"], rows))


if __name__ == "__main__":
    a = sys.argv[1:] or ["file"]
    cmds = {"file": cmd_file, "small": cmd_small, "steps": cmd_steps, "silicon": cmd_silicon}
    if a[0] not in cmds:
        sys.exit(__doc__)
    cmds[a[0]]()
