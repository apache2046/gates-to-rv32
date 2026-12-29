"""工艺库里的器件，一种一种地量。要 ngspice 和器件的模型（python3 tools/setup.py --spice）。

    python3 zoo.py fets             各种晶体管：阈值、开的时候多大电流、关的时候漏多少；和手册的测试表比
    python3 zoo.py width            手册里 5 V 管子的电流对不上，换几种宽度试
    python3 zoo.py corners          五个工艺角里，标准的 N 管和 P 管各变多少
    python3 zoo.py leak             关着的时候漏多少：两套模型和手册各说各的
    python3 zoo.py res              各种电阻：每方块多少，热了变多少
    python3 zoo.py caps             平板电容和晶体管电容：每平方微米多少，电压变了变不变
    python3 zoo.py bipolar          双极晶体管放大几倍
    python3 zoo.py match            同样的两个管子差多少：面积乘 4，差减半
    python3 zoo.py csv              把 fets 的结果和曲线写进 build/，练习和画图用
"""
from __future__ import annotations

import csv
import json
import math
import re
import statistics
import subprocess
import sys

from kit import B, CONT, DATA, FULL, HERE, SPICE, have, ngspice, table

P = "sky130_fd_pr__"
FETS = [   # 名字，W，L，最高电压，用在哪里
    ("nfet_01v8", 7, 0.15, 1.8, "标准"), ("nfet_01v8_lvt", 7, 0.15, 1.8, "低阈值"),
    ("pfet_01v8", 7, 0.15, 1.8, "标准"), ("pfet_01v8_hvt", 7, 0.15, 1.8, "高阈值"), ("pfet_01v8_lvt", 7, 0.35, 1.8, "低阈值"),
    ("nfet_g5v0d10v5", 7, 0.5, 5.0, "厚栅氧"), ("pfet_g5v0d10v5", 7, 0.5, 5.0, "厚栅氧"),
    ("nfet_03v3_nvt", 10, 0.5, 3.3, "原生"), ("nfet_05v0_nvt", 10, 0.9, 5.0, "原生"),
]


def run(name: str, lines: list[str], control: list[str], corner: str = "tt", temp: float = 25) -> str:
    """拼一份网表，运行 ngspice，返回打印的文字。网表留在 build/ 里。"""
    if not have("ngspice"):
        sys.exit("这个实验要 ngspice 和器件的模型：python3 tools/setup.py --spice")
    B.mkdir(exist_ok=True)
    first = corner.startswith("first")                                   # 工厂最早给的那一套模型，按尺寸分格。first 打开失配开关，first_ff 是它的 ff 角
    if not (SPICE / "resistors_fixed.spice").exists():
        sys.exit("装的是旧版。在课程根目录再运行一次，不用重新下载：python3 tools/setup.py --spice")
    top = (SPICE / (f"models_{corner[6:] or 'tt'}.spice" if first else f"analog_{'tt' if corner in ('kit', 'full') else corner}.spice")).read_text(encoding="utf-8")     # 参数和模型的清单；它没有列全部的晶体管，缺的补上
    if corner == "kit":                                                  # 电阻用厂家的文件，一个字不改；别的角用补过两处的那一份（tools/setup_spice.py）
        top = top.replace('"resistors_fixed.spice"', f'"models/{CONT}/models_resistors.spice"')
    top = top.replace("mc_mm_switch=0", "mc_mm_switch=1") if corner == "first" else top
    more = "" if first else "".join(f'.include "models/{CONT}/models_fet/{P}{n}.spice"\n' for n in dict.fromkeys(f[0] for f in FETS) if f"{P}{n}.spice" not in top)
    models = re.sub(r'\.include "', '.include "../../.tools/pdk/sky130_spice/', (top + "\n" + more).split("\n", 1)[1])
    if corner == "full":                                                 # 全套工艺库自己的入口，最早的那套模型全在里面；每次要读一两秒
        models = f'.lib "{FULL}/libs.tech/ngspice/sky130.lib.spice" tt'
    text = "\n".join([f"* {name}", models, f".temp {temp:g}", *lines, ".control", *control, ".endc", ".end", ""])
    (B / f"{name}.sp").write_text(text)
    p = subprocess.run([ngspice(), "-b", f"build/{name}.sp"], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    out = p.stdout.decode("utf-8", "replace")
    bad = [t for t in out.splitlines() if re.search(r"^Error|fatal|unknown (subckt|model)|could not find|aborted|Timestep too small", t, re.I)]
    if p.returncode or bad:
        sys.exit(f"ngspice 出错（build/{name}.sp）：\n" + "\n".join(bad[:6] or out.splitlines()[-8:]))
    return out


def columns(name: str) -> list[list[float]]:
    rows = [[float(x) for x in t.split()] for t in (B / name).read_text().splitlines() if t.strip()]
    c = list(zip(*rows))
    return [list(c[0])] + [list(x) for x in c[1::2]]


def cross(xs, ys, y) -> float:
    """曲线第一次到 y 的地方。"""
    for k in range(1, len(xs)):
        if ys[k - 1] < y <= ys[k]:
            return xs[k - 1] + (xs[k] - xs[k - 1]) * (y - ys[k - 1]) / (ys[k] - ys[k - 1])
    return math.nan


# ───────────────────────── 晶体管 ─────────────────────────
def curves(corner: str = "tt", temp: float = 25, fets=FETS) -> dict:
    """每一种管子两条 Id–Vg：漏极 0.1 V 的，漏极接最高电压的。P 管的电压、电流都取绝对值。"""
    out = {}
    for volt in sorted({f[3] for f in fets}):
        group = [f for f in fets if f[3] == volt]
        lines, ctl = ["vg g 0 0", "vd d 0 0"], ["option gmin=1e-15 abstol=1e-16"]
        for k, (n, w, length, _, _) in enumerate(group):
            s = -1 if n[0] == "p" else 1
            lines += [f"eg{k} g{k} 0 g 0 {s}", f"ed{k} e{k} 0 d 0 {s}", f"vm{k} e{k} d{k} 0", f"x{k} d{k} g{k} 0 0 {P}{n} w={w} l={length}"]
        for tag, vd in (("lin", 0.1), ("sat", volt)):
            ctl += [f"alter vd = {vd}", f"dc vg -0.5 {volt + 0.005} 0.01", f"wrdata build/fet_{tag}.txt " + " ".join(f"i(vm{k})" for k in range(len(group)))]
        run("fets", lines, ctl, corner, temp)
        lin, sat = columns("fet_lin.txt"), columns("fet_sat.txt")
        for k, f in enumerate(group):
            out[f[0]] = {"vg": lin[0], "lin": [abs(v) for v in lin[k + 1]], "sat": [abs(v) for v in sat[k + 1]]}
    return out


def threshold(vg: list, i: list) -> float:
    """最陡的地方作切线，切线和横轴的交点再减去半个漏极电压：手册的测试表也是这么定的。"""
    k = max(range(1, len(vg) - 1), key=lambda k: i[k + 1] - i[k - 1])
    slope = (i[k + 1] - i[k - 1]) / (vg[k + 1] - vg[k - 1])
    return vg[k] - i[k] / slope - 0.05


def numbers(c: dict, volt: float) -> tuple[float, float, float]:
    """（阈值 V，开的电流 A，关的电流 A）"""
    at = lambda v: c["sat"][min(range(len(c["vg"])), key=lambda k: abs(c["vg"][k] - v))]      # noqa: E731
    return threshold(c["vg"], c["lin"]), at(volt), at(0.0)


def amp(v: float) -> str:
    for unit, k in (("mA", 1e-3), ("µA", 1e-6), ("nA", 1e-9), ("pA", 1e-12)):
        if v >= k:
            return f"{v / k:.3g} {unit}"
    return f"{v / 1e-15:.3g} fA"


def etest() -> dict:
    return {(r["device"], float(r["w"]), float(r["l"])): r for r in csv.DictReader(open(DATA / "etest.csv"))}


def cmd_fets() -> None:
    cs, ref, rows = curves(), etest(), []
    for n, w, length, volt, zh in FETS:
        vt, ion, off = numbers(cs[n], volt)
        e = ref.get((n, w, length), {})
        rows.append([n, zh, f"{w:g}/{length:g}", f"{volt:g}", f"{vt:.3f}", e.get("vt") or "没有", f"{ion * 1e3:.3f}", e.get("ion_mA") or "没有", f"{ion * 1e6 / w:.0f}", amp(off / w)])
    print("25 °C，典型的角。开：栅极、漏极都接最高电压。关：栅极 0 V。后两列按每 µm 宽算")
    print(table(["器件", "", "W/L", "电压", "阈值 V", "手册", "开 mA", "手册", "开 µA/µm", "关 A/µm"], rows, 2))


def cmd_width() -> None:
    """手册里两种 5 V 管子的电流，和仿真差两倍多。是不是它量的时候用了更宽的管子？换几种宽度，仿真和硅片都看。"""
    from silicon import currents
    ref, real, rows = etest(), currents(), []
    for n in ("nfet_g5v0d10v5", "pfet_g5v0d10v5"):
        for w in (5, 7, 20):
            vt, ion, _ = numbers(curves("tt", 25, [(n, w, 0.5, 5.0, "")])[n], 5.0)
            got = [x * 1e3 for x in real[n, float(w)]]
            rows.append([n, f"{w}/0.5", f"{vt:.3f}", f"{ion * 1e3:.2f}", " – ".join(dict.fromkeys(f"{x:.2f}" for x in (min(got), max(got)))), str(len(got)), ref[n, 7.0, 0.5]["ion_mA"]])
    print("手册写的都是 W/L = 7/0.50")
    print(table(["器件", "W/L µm", "阈值 V", "仿真 mA", "硅片 mA", "几只", "手册 mA"], rows))


def cmd_corners() -> None:
    fets = [f for f in FETS if f[0] in ("nfet_01v8", "pfet_01v8_hvt")]
    rows = []
    for corner in ("tt", "ss", "ff", "sf", "fs"):
        cs, row = curves(corner, 25, fets), [corner]
        for f in fets:
            vt, ion, off = numbers(cs[f[0]], 1.8)
            row += [f"{vt:.3f}", f"{ion * 1e3:.2f}", amp(off / f[1])]
        rows.append(row)
    print("nfet_01v8 7/0.15 和 pfet_01v8_hvt 7/0.15，25 °C，1.8 V")
    print(table(["角", "N 阈值", "N 开 mA", "N 关 每 µm", "P 阈值", "P 开 mA", "P 关 每 µm"], rows))


def off(corner: str, name: str = "nfet_01v8", temp: float = 25, more: tuple = ()) -> float:
    """关着的管子，漏极 1.8 V，每 µm 宽漏多少安"""
    out = run("leak", [*more, "vd d 0 1.8", f"x1 d 0 0 0 {P}{name} w=7 l=0.15"], ["option gmin=1e-18 abstol=1e-18", "op", 'echo "OFF $&i(vd)"'], corner, temp)
    return abs(float(re.search(r"^OFF (\S+)", out, re.M)[1])) / 7


def cmd_leak() -> None:
    f = lambda v: f"{v * 1e15:.3g}"                                      # noqa: E731
    print("nfet_01v8 7/0.15 关着的时候，每 µm 宽漏多少 fA，25 °C，两套模型：")
    print(table(["角", "连续的", "最早的"], [[c, f(off(c)), f(off("first_" + c))] for c in ("ff", "tt", "ss")]))
    text = (SPICE / "models" / CONT / "parameters_fet_ff.spice").read_text()
    par = {k: float(re.search(rf"(?m)^\.param {k} = \{{0\.0\+corner_factor\*([-\d.e]+)", text)[1]) for k in ("sw_vth0_sky130_fd_pr__nfet_01v8", "sw_polycd")}
    print("连续的模型，从 tt 出发，每次只换成 ff 的一个参数：")
    for k, what, unit in (("sw_vth0_sky130_fd_pr__nfet_01v8", "阈值变", 1e-3), ("sw_polycd", "栅极的两头各变", 1e-9)):
        print(f"  {what} {par[k] / unit:+g} {'mV' if unit == 1e-3 else 'nm'}：{f(off('tt', more=(f'.param {k} = {par[k]}',)))} fA")
    ref = etest()
    a, b = (10 ** float(ref[n, 7.0, 0.15]["log10_ioff_A"]) / 7 for n in ("nfet_01v8", "nfet_01v8_lvt"))
    rows = [[f"连续的模型，{t} °C", *(f(v) for v in pair), f"{pair[1] / pair[0]:.3g}"] for t in (25, 100) for pair in [(off("tt", temp=t), off("tt", "nfet_01v8_lvt", t))]]
    if FULL:                                                             # 低阈值那一种，最早的模型只在全套工艺库里
        lvt = off("full", "nfet_01v8_lvt")
        rows.append(["最早的模型，25 °C", f(off("first_tt")), f(lvt), f"{lvt / off('first_tt'):.3g}"])
    print("低阈值的 N 管比标准的多漏多少倍：")
    print(table(["谁说的", "标准 fA", "低阈值 fA", "倍"], [*rows, ["手册的测试表", f(a), f(b), f"{b / a:.2g}"]]))


# ───────────────────────── 电阻 ─────────────────────────
RES = [("res_generic_po", 1.0, 10.0, "多晶硅，盖着硅化物"), ("res_high_po", 1.41, 14.1, "多晶硅，P+ 注入，300 Ω 那种"), ("res_xhigh_po", 1.41, 14.1, "多晶硅，轻注入，2000 Ω 那种"),
       ("res_generic_nd", 1.0, 10.0, "N+ 有源区"), ("res_generic_pd", 1.0, 10.0, "P+ 有源区"), ("res_iso_pw", 2.65, 26.5, "隔离的 P 阱"),
       ("res_generic_l1", 0.17, 1.7, "局部互连"), ("res_generic_m1", 0.14, 1.4, "第 1 层金属"), ("res_generic_m5", 1.6, 16.0, "第 5 层金属")]


def cmd_res() -> None:
    lines, ctl = [], []
    for k, (n, w, length, _) in enumerate(RES):
        metal = n[-2] in "lm" and n[-1].isdigit()
        tail = "" if metal or n == "res_generic_po" else " 0"
        lines += [f"i{k} 0 n{k} 1u", f"{'r' if metal else 'x'}{k} n{k} 0{tail} {P}{n} w={w} l={length}"]
    for t in (25, 125):
        ctl += [f"option temp={t}", "op"] + [f'echo "R {k} $&v(n{k})"' for k in range(len(RES))]
    got = {}
    for corner in ("tt", "kit"):
        out = [float(m[1]) * 1e6 for m in re.finditer(r"^R \d+ (\S+)", run("res", lines, ctl, corner), re.M)]
        got[corner] = list(zip(out[:len(RES)], out[len(RES):]))
    print("十个方块一条，通 1 µA。最后一列是厂家的文件一个字不改时 ngspice 打印的数")
    print(table(["器件", "是什么", "W µm", "25 °C Ω", "每方块 Ω", "125 °C 变多少", "原样变多少"],
                [[n, zh, f"{w:g}", f"{a:.4g}", f"{a / 10:.3g}", f"{100 * (b / a - 1):+.1f}%", f"{100 * (d / c - 1):+.1f}%"] for (n, w, _, zh), (a, b), (c, d) in zip(RES, got["tt"], got["kit"])], 2))


# ───────────────────────── 电容 ─────────────────────────
def cmd_caps() -> None:
    """通 1 MHz 的小信号，量流进去的电流：C = |I| ÷ (2πfV)。"""
    things = [("平板电容 cap_mim_m3_1", 'x{k} n{k} 0 sky130_fd_pr__cap_mim_m3_1 w=10 l=10'), ("平板电容 cap_mim_m3_2", 'x{k} n{k} 0 sky130_fd_pr__cap_mim_m3_2 w=10 l=10'),
              ("N 管的栅极，源漏接地", 'x{k} 0 n{k} 0 0 sky130_fd_pr__nfet_01v8 w=10 l=10'), ("5 V N 管的栅极", 'x{k} 0 n{k} 0 0 sky130_fd_pr__nfet_g5v0d10v5 w=10 l=10')]
    volts = [0.0, 0.5, 1.0, 1.8]
    lines, ctl = ["vb b 0 dc 0 ac 1"], []
    for k, (_, x) in enumerate(things):
        lines += [f"vm{k} b n{k} 0", x.format(k=k)]
    for v in volts:
        ctl += [f"alter vb dc = {v}", "ac lin 1 1meg 1meg"] + [f"let c{k} = abs(imag(i(vm{k})))/(2*pi*1e6)\n" + f'echo "C {k} $&c{k}"' for k in range(len(things))]
    got = [float(m[1]) for m in re.finditer(r"^C \d+ (\S+)", run("caps", lines, ctl), re.M)]
    n = len(things)
    print("10 × 10 µm，每平方微米多少 fF，加几种直流电压：")
    print(table(["器件", *(f"{v:g} V" for v in volts)], [[zh, *(f"{got[j * n + k] * 1e15 / 100:.2f}" for j in range(len(volts)))] for k, (zh, _) in enumerate(things)]))


# ───────────────────────── 双极晶体管 ─────────────────────────
def cmd_bipolar() -> None:
    lines = ["ie 0 pe 1u", "vpc pc 0 0", "vpb pb 0 0", "xp pc pb pe sky130_fd_pr__pnp_05v5_W3p40L3p40",
             "vb nb 0 0.65", "vc nc 0 1.8", "xn nc nb 0 0 sky130_fd_pr__npn_05v5_W1p00L2p00"]
    ctl = ["op", 'echo "PNP $&i(vpc) $&i(vpb) $&v(pe)"', 'echo "NPN $&i(vc) $&i(vb)"']
    out = run("bipolar", lines, ctl)
    pc, pb, veb = map(float, re.search(r"^PNP (\S+) (\S+) (\S+)", out, re.M).groups())
    nc, nb = map(float, re.search(r"^NPN (\S+) (\S+)", out, re.M).groups())
    print(f"PNP 3.4 × 3.4 µm，发射极 1 µA：集电极 {abs(pc) * 1e6:.3f} µA，基极 {abs(pb) * 1e6:.3f} µA，放大 {abs(pc / pb):.1f} 倍，发射结 {veb:.3f} V")
    print(f"NPN 1 × 2 µm，基极 0.65 V：集电极 {abs(nc) * 1e6:.3f} µA，基极 {abs(nb) * 1e6:.4f} µA，放大 {abs(nc / nb):.1f} 倍")


# ───────────────────────── 失配 ─────────────────────────
def cmd_match(n: str = "200") -> None:
    """带随机失配的模型：同一张网表里放 n 个一样的管子，每一个各抽一次签。工艺库里有两套模型，都量。"""
    n, rows = int(n), []
    text = (SPICE / "models" / CONT / "models_global.spice").read_text()
    a = float(re.search(r"sw_mm_vth0_sky130_fd_pr__nfet_01v8 = (\S+)", text)[1]) * 1000      # mV·µm
    for w, length in ((0.42, 0.15), (0.84, 0.3), (1.68, 0.6), (3.36, 1.2)):
        lines = []
        for k in range(n):                                               # 栅漏相连，通同样大的电流：栅极电压差多少，阈值就差多少
            lines += [f"i{k} 0 g{k} {1e-7 * w / length:.4g}", f"x{k} g{k} g{k} 0 0 {P}nfet_01v8 w={w} l={length}"]
        s = []
        for lib in ("first", "mm"):
            out = run("match_" + lib, lines, ["op"] + [f'echo "G $&v(g{k})"' for k in range(n)], lib)
            s.append(statistics.stdev(float(m[1]) for m in re.finditer(r"^G (\S+)", out, re.M)) * 1000)
        more = (0.008 * 8 / length + 0.992) * (0.035 * 7 / w + 0.965) * (0.001 * 56 / (w * length) + 0.999)      # 连续模型的文件里写着的修正
        rows.append([f"{w:g} × {length:g}", f"{w * length:.3f}", f"{s[0]:.1f}", f"{s[1]:.1f}", f"{a / math.sqrt(w * length):.1f}", f"{more:.2f}", f"{a / math.sqrt(w * length) * more:.1f}"])
    print(f"nfet_01v8，每种大小 {n} 个，通同样的电流（每个方块 0.1 µA），看栅极电压散开多少，σ，mV")
    print(table(["W × L µm", "面积 µm²", "最早的模型", "连续的模型", f"{a:g} ÷ √面积", "连续的再乘", "算出来"], rows))


def cmd_csv() -> None:
    cs, rows, plot = curves(), [], {}
    for n, w, length, volt, zh in FETS:
        vt, ion, off = numbers(cs[n], volt)
        rows.append([n, w, length, volt, f"{vt:.3f}", f"{ion / w * 1e6:.1f}", f"{off / w:.3e}"])
        plot[n] = {"w": w, "volt": volt, "zh": zh, "vg": [round(v, 2) for v in cs[n]["vg"][::2]], "sat": [float(f"{v / w:.3g}") for v in cs[n]["sat"][::2]]}
    with open(B / "fets.csv", "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerows([["device", "w", "l", "volt", "vt", "ion_uA_per_um", "ioff_A_per_um"], *rows])
    (B / "fets.json").write_text(json.dumps(plot, separators=(",", ":")))
    print(f"写好了 build/fets.csv（{len(rows)} 种）和 build/fets.json")


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {"fets": cmd_fets, "width": cmd_width, "corners": cmd_corners, "res": cmd_res, "leak": cmd_leak, "caps": cmd_caps, "bipolar": cmd_bipolar, "match": cmd_match, "csv": cmd_csv}
    if not a or a[0] not in cmds:
        sys.exit(__doc__)
    cmds[a[0]](*a[1:])
