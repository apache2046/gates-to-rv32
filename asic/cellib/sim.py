#!/usr/bin/env python3
"""用 ngspice 量一个单元：延迟、边沿、能量、漏电、输入电容。别的脚本 import 它；单独运行时量一个点，和库里对照。

    python3 sim.py a21oi_1 A1               输入边沿 53 ps、负载 9.1 fF，三种精细程度的网表各量一次（make point C=a21oi_1 PIN=A1）
    python3 sim.py a21oi_1 B1 --slew 0.1 --load 0.02 --how layout

网表有三种精细程度（how）：
    bare      只有晶体管的宽和长，来自 data/cells.txt
    layout    再加上从版图量出来的：每只管子的源极、漏极有多大（它们自己就是电容），栅极离隔离槽多远。来自 data/shapes.json
    pex       代工厂用提取工具得到的完整网表，连线的电阻、电容都在。只有装过的十三个单元和 data/pex 里的有

测量的约定取自 .lib：延迟从 50% 到 50%，边沿从 20% 到 80%，输入是直线斜坡。模型和 ngspice 的装法见“晶体管级仿真”一章。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "spice"))
import cells as foundry  # noqa: E402       asic/spice/cells.py：把提取网表改写成 ngspice 能读的样子
import spicelib  # noqa: E402

import net  # noqa: E402
from lib import B, delay, load  # noqa: E402

# 那两个脚本本来在 asic/spice 里运行、往那里写文件；这里换成本目录，本目录也有一份 .spiceinit
foundry.HERE = spicelib.HERE = HERE
spicelib.B = B
B.mkdir(exist_ok=True)

MODEL = {"N": "sky130_fd_pr__nfet_01v8", "n": "sky130_fd_pr__nfet_01v8", "P": "sky130_fd_pr__pfet_01v8_hvt", "p": "sky130_fd_pr__pfet_01v8_hvt"}
OLD, OWN = foundry.RAW, HERE / "data/pex"
COND = {"tt": (1.8, 25), "ss": (1.6, 100), "ff": (1.95, -40)}


def shapes() -> dict:
    return json.loads((HERE / "data/shapes.json").read_text(encoding="utf-8"))


def pex_home(name: str) -> Path | None:
    base = name.rsplit("_", 1)[0]
    return next((d for d in (OWN, OLD) if (d / base / f"sky130_fd_sc_hd__{name}.pex.spice").exists()), None)


def pieces(sh: dict) -> list[dict]:
    """源极、漏极一块一块的：属于哪根线，面积和周长（µm², µm），挨着哪几只管子。"""
    from extract import clump, touch
    out = []
    for kind in "PN":
        for one in clump([tuple(r[2:]) for r in sh["sd"] if r[0] == kind]):
            i = next(r[1] for r in sh["sd"] if tuple(r[2:]) == one[0])
            area = sum((c - a) * (d - b) for a, b, c, d in one)
            edge = sum(2 * (c - a + d - b) for a, b, c, d in one)       # 周长：每个长方形的四条边，减去两两相接的部分的两倍
            for k, p in enumerate(one):
                for q in one[k + 1:]:
                    if touch(p, q):
                        edge -= 2 * max(min(p[2], q[2]) - max(p[0], q[0]), min(p[3], q[3]) - max(p[1], q[1]))
            near = [k for k, f in enumerate(sh["fets"]) if f[0] == kind and any(touch(r, f[5:9]) for r in one)]
            out.append({"net": i, "area": area * 25e-6, "edge": edge * 5e-3, "near": near, "x": (min(r[0] for r in one), max(r[2] for r in one)), "kind": kind})
    return out


def stress(sh: dict, k: int, ps: list[dict]) -> tuple[float, float]:
    """栅极到左、右两边隔离槽的距离：顺着连在一起的有源区一直走到头。"""
    x0, _, x1, _ = sh["fets"][k][5:9]
    out = []
    for side in (0, 1):
        at, now = (x0, x1)[side], k
        while True:
            p = next((p for p in ps if now in p["near"] and p["x"][1 - side] == at), None)
            if p is None:
                break
            at = p["x"][side]
            nxt = next((j for j in p["near"] if sh["fets"][j][(7, 5)[side]] == at), None)
            if nxt is None:
                break
            now, at = nxt, sh["fets"][nxt][(5, 7)[side]]
        out.append(max(0.15, abs(at - (x0, x1)[side]) * 0.005))
    return out[0], out[1]


def subckt(name: str, how: str) -> tuple[str, list[str]]:
    """（网表原文, 引脚次序）。"""
    if how == "pex":
        home = pex_home(name)
        if home is None:
            sys.exit(f"没有 {name} 的提取网表；可以用 layout 或 bare")
        foundry.RAW = home
        text = foundry.cell(name)
        foundry.RAW = OLD
        return text, re.search(rf"^\.subckt sky130_fd_sc_hd__{name}\s+(.*)$", text, re.M)[1].split()
    c = net.read()[name]
    out = []
    if how == "bare":
        for i, f in enumerate(c["fets"]):
            out.append(f"X{i} {f.d} {f.g} {f.s} {'VNB' if f.k in 'Nn' else 'VPB'} {MODEL[f.k]} l={f.l:g} w={f.w:g}")
    else:
        all_ = shapes()
        if name not in all_:
            sys.exit(f"data/shapes.json 里没有 {name}；有的是：{' '.join(all_)}")
        sh = all_[name]
        ps, nn = pieces(sh), sh["nets"]
        for i, f in enumerate(sh["fets"]):
            side = {p["net"]: p for p in ps if i in p["near"]}
            (ad, pd), (as_, ps_) = ((side[x]["area"] / len(side[x]["near"]), side[x]["edge"] / len(side[x]["near"])) for x in (f[3], f[4]))
            sa, sb = stress(sh, i, ps)
            out.append(f"X{i} {nn[f[3]]} {nn[f[2]]} {nn[f[4]]} {'VNB' if f[0] == 'N' else 'VPB'} {MODEL[f[0]]} l={f[9] if len(f) > 9 else 0.15:g} w={f[1]:g}"
                       f" ad={ad:.4g} pd={pd:.4g} as={as_:.4g} ps={ps_:.4g} sa={sa:.3g} sb={sb:.3g}")
    pins = ["VNB", "VPB", *c["pins"]]
    return f".subckt sky130_fd_sc_hd__{name} {' '.join(pins)}\n" + "\n".join(out) + "\n.ends\n", pins


def deck(name: str, how: str, wires: dict, *lines: str, control: list[str], corner: str = "tt", title: str = "") -> str:
    """wires：引脚 → 接到哪个节点；没有写的电源脚自动接好。"""
    vdd, temp = COND[corner]
    text, pins = subckt(name, how)
    std = {"VNB": "0", "VPB": "vdd", "VPWR": "vdd", "VGND": "0"}
    return "\n".join([f"* {title or name}", f'.include "../../.tools/pdk/sky130_spice/models_{corner}.spice"', text, f".temp {temp}", f"vdd vdd 0 {vdd}",
                      f"x1 {' '.join(wires.get(p, std.get(p, p)) for p in pins)} sky130_fd_sc_hd__{name}", *lines, ".control", *control, ".endc", ".end", ""])


def run(text: str, name: str, may_miss: bool = False) -> spicelib.Result:
    """运行 ngspice，网表留在 build/<名字>.sp，可以打开看，也可以自己再跑一遍：ngspice -b build/<名字>.sp"""
    keep, spicelib.netlists = spicelib.netlists, lambda: ""     # 这里的网表自带单元，不用生成那十三个
    try:
        return spicelib.run(text, name, may_miss=may_miss)
    finally:
        spicelib.netlists = keep


def side_values(name: str, pin: str, out: str) -> list[dict]:
    """其余输入取哪些值时，pin 的变化能传到 out。"""
    c = net.read()[name]
    driven = {x for f in c["fets"] for x in (f.d, f.s)}
    rest = [p for p in c["pins"] if p not in net.RAILS and p not in driven and p != pin]
    good = []
    for k in range(1 << len(rest)):
        fix = {p: k >> i & 1 for i, p in enumerate(rest)}
        s = net.Switch(c)
        a, b = s.settle({**fix, pin: 0})[out], s.settle({**fix, pin: 1})[out]
        if a != b:
            good.append({**fix, "inverting": a == 1})
    return good


def arc(name: str, pin: str, out: str, side: dict, points: list[tuple[float, float]], how: str = "layout", corner: str = "tt") -> list[dict]:
    """points：(输入边沿 ns, 负载 pF)。每个点返回 rise fall trise tfall（ns）和一次上升、一次下降时电源给出的能量 erise efall（fJ）。"""
    vdd, _ = COND[corner]
    lo, mid, hi = 0.2 * vdd, 0.5 * vdd, 0.8 * vdd
    inv = side["inverting"]
    first, second = ("fall", "rise") if inv else ("rise", "fall")             # 输入先升后降，输出先怎样、后怎样
    ctl = []
    for s, c in points:
        ramp = s / 0.6
        half = 2 * ramp + (45 if corner != "ss" else 110) * c + 1.0
        step = max(0.002, min(ramp / 60, 0.001 + 0.05 * c))
        t0, t1, t2 = 0.05, 0.05 + half, 0.05 + 2 * half
        ctl += [f"alter @vin[pulse] = [ 0 {vdd} {t0}n {ramp}n {ramp}n {half - ramp}n {4 * half}n ]", f"alter cl = {c}p", f"tran {step}n {t2}n",
                f"meas tran d1 trig v(a) val={mid} rise=1 targ v(y) val={mid} {first}=1", f"meas tran d2 trig v(a) val={mid} fall=1 targ v(y) val={mid} {second}=1",
                f"meas tran tf trig v(y) val={hi} fall=1 targ v(y) val={lo} fall=1", f"meas tran tr trig v(y) val={lo} rise=1 targ v(y) val={hi} rise=1",
                f"meas tran q1 integ i(vdd) from=0 to={t1}n", f"meas tran q2 integ i(vdd) from={t1}n to={t2}n", 'echo "ROW $&d1 $&d2 $&tf $&tr $&q1 $&q2"', "destroy all"]
    wires = {pin: "a", out: "y", **{p: "vdd" if v else "0" for p, v in side.items() if p != "inverting"}}
    text = deck(name, how, wires, f"vin a 0 pulse(0 {vdd} 1n 0.1n 0.1n 1n 4n)", "cl y 0 1f", control=ctl, corner=corner, title=f"{name} {pin} → {out}")
    rows = run(text, f"{name}_{pin}_{how}_{corner}").rows("ROW")
    if len(rows) != len(points):
        sys.exit(f"{name}：应当量到 {len(points)} 组，实际 {len(rows)} 组")
    res = []
    for d1, d2, tf, tr, q1, q2 in rows:
        one = {first: d1 * 1e9, second: d2 * 1e9, "tfall": tf * 1e9, "trise": tr * 1e9}
        res.append({**one, "e" + first: -q1 * vdd * 1e15, "e" + second: -q2 * vdd * 1e15})
    return res


def leakage(name: str, states: list[dict], how: str = "layout", corner: str = "tt") -> list[float]:
    """每种输入状态下的漏电（nW）。gmin 调到很小，不然量到的是仿真器自己的那一份。"""
    vdd, _ = COND[corner]
    pins = [p for p in states[0]]
    ctl = ["option gmin=1e-18 abstol=1e-18 reltol=1e-5"]
    for s in states:
        ctl += [f"alter v{p.lower()} = {vdd if v else 0}" for p, v in s.items()] + ["op", "let p = -i(vdd)", 'echo "ROW $&p"', "destroy all"]
    outs = [p for p in net.read()[name]["pins"] if p not in net.RAILS and p not in pins]
    text = deck(name, how, {**{p: f"n_{p.lower()}" for p in pins}, **{o: o.lower() for o in outs}}, *[f"v{p.lower()} n_{p.lower()} 0 0" for p in pins], *[f"co{o.lower()} {o.lower()} 0 1f" for o in outs], control=ctl, corner=corner)
    return [r[0] * vdd * 1e9 for r in run(text, f"{name}_leak_{how}_{corner}").rows("ROW")]


def capacitance(name: str, pin: str, side: dict, how: str = "layout", ramp: float = 0.1) -> dict:
    """把输入从 0 拉到 1.8 V、再拉回来，看灌进去多少电荷：按整个摆幅算，和按前一半摆幅算（fF）。"""
    outs = [p for p in net.read()[name]["pins"] if p not in net.RAILS and p != pin and p not in side]
    wires = {pin: "a", **{o: f"y{i}" for i, o in enumerate(outs)}, **{p: "vdd" if v else "0" for p, v in side.items() if p != "inverting"}}
    ctl = [f"tran 0.5p {6 * ramp + 2}n", f"meas tran t1 when v(a)=0.9 rise=1", f"meas tran t2 when v(a)=0.9 fall=1",
           f"meas tran qr integ i(vin) from=0 to={0.05 + ramp + 0.95}n", f"meas tran qf integ i(vin) from={0.05 + ramp + 0.95}n to={6 * ramp + 2}n",
           "meas tran hr integ i(vin) from=0 to=t1", 'echo "ROW $&qr $&qf $&hr"']
    text = deck(name, how, wires, f"vin a 0 pulse(0 1.8 0.05n {ramp}n {ramp}n 1n 20n)", *[f"cl{i} y{i} 0 3f" for i in range(len(outs))], control=ctl)
    qr, qf, hr = run(text, f"{name}_{pin}_cap_{how}").rows("ROW")[0]
    return {"rise": -qr / 1.8 * 1e15, "fall": qf / 1.8 * 1e15, "half": -hr / 0.9 * 1e15}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cell")
    ap.add_argument("pin")
    ap.add_argument("--slew", type=float, default=0.0531329)
    ap.add_argument("--load", type=float, default=0.00912787)
    ap.add_argument("--how", default="")
    a = ap.parse_args(argv)
    lib = load()[a.cell]
    out = next(p for p, q in lib["pins"].items() if q["dir"] == "output")
    sides = side_values(a.cell, a.pin, out)
    ref = delay(lib, a.pin, out, a.slew, a.load)
    ways = [a.how] if a.how else ["bare", "layout"] + (["pex"] if pex_home(a.cell) else [])
    print(f"{a.cell}  {a.pin} → {out}，输入边沿 {1000 * a.slew:.0f} ps，负载 {1000 * a.load:.1f} fF（ps）")
    print("  网表      其余输入            上升          下降          上升的边沿    下降的边沿")
    for how in ways:
        for s in sides:
            r = arc(a.cell, a.pin, out, s, [(a.slew, a.load)], how)[0]
            fix = " ".join(f"{p}={v}" for p, v in s.items() if p != "inverting")
            print(f"  {how:<8}  {fix:<16}" + "".join(f"{1000 * r[k]:7.1f}（{100 * (r[k] / ref[k] - 1):+3.0f}%）" for k in ("rise", "fall", "trise", "tfall")))
    print("  库里                      " + "".join(f"{1000 * ref[k]:7.1f}       " for k in ("rise", "fall", "trise", "tfall")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
