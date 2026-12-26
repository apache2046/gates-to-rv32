#!/usr/bin/env python3
"""地弹：很多个输出一起翻转，芯片自己的“地”和“电源”会被键合线的电感顶偏多少。

    python3 -B bounce.py fit         让驱动管的模型去凑 IHP 公布的边沿（data/io30.csv），写出 build/driver.json
    python3 -B bounce.py ground      16 个输出一起翻转，地线有四种接法
    python3 -B bounce.py count       同时翻转的个数从 1 到 32
    python3 -B bounce.py remedy      几种补救办法，哪种管用
    python3 -B bounce.py guess       第一次凭感觉估的驱动管，得到的结果有多夸张
    python3 -B bounce.py wave        一次翻转的波形，存成 build/wave.txt

电路：板上的电源和地是理想的，芯片和板之间全是线（电感、电阻由 coil.py 按打线图算）。N 个一样的输出并成一个 N 倍宽的；
另外留一个不动的低电平输出和一个不动的高电平输出，看它们被带偏多少。每个输出接 15 pF，芯片里 3.3 V 和地之间有 50 pF（取）。
内核电源不在这张图里：引脚的边沿走的是 +3.3 V 和地。第 29 脚的 +1V2_PLL 隔着 100 Ω，哪里都不算电源。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import coil
import shapes
from shapes import HERE, B

VIL, VIH = 0.8, 2.0                                  # 收信号的芯片：低于 0.8 V 才算 0，高于 2.0 V 才算 1 [LAT-DS]
NUM = r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?"
MODEL = [".model nout nmos (level=1 vto=0.7 kp=1 lambda=0.03)", ".model pout pmos (level=1 vto=-0.7 kp=1 lambda=0.03)"]


def ngspice() -> str | None:
    return shutil.which("ngspice") or next((p for p in ("/opt/homebrew/bin/ngspice", "/usr/local/bin/ngspice") if Path(p).exists()), None)


def spice(lines: list[str], name: str) -> dict[str, float]:
    """运行一份网表，返回 .meas 量到的数。"""
    exe = ngspice() or sys.exit("没有找到 ngspice：macOS 运行 brew install ngspice，Ubuntu 运行 sudo apt install ngspice")
    B.mkdir(exist_ok=True)
    (B / f"{name}.sp").write_text("\n".join(lines) + "\n", encoding="utf-8")
    p = subprocess.run([exe, "-b", f"{name}.sp"], cwd=B, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode("utf-8", "replace")
    m = {k: float(v) for k, v in re.findall(rf"^(\w+)\s+=\s+({NUM})", out, re.M)}
    if p.returncode or not m:
        sys.exit(f"ngspice 出错（build/{name}.sp）：\n" + "\n".join(out.splitlines()[-12:]))
    return m


# ───────────────────────── 驱动管：凑 IHP 的表 ─────────────────────────
def table(corner: str):
    t = [r for r in shapes.data("io30.csv") if r["corner"] == corner]
    pick = lambda e: [float(r["ns"]) for r in t if r["edge"] == e]                                            # noqa: E731
    return float(t[0]["vdd"]), [float(r["pf"]) for r in t if r["edge"] == "rise"], pick("rise"), pick("fall")


def edges(wn, wp, tn, tp, vdd, loads):
    """两只管子推几种负载，10% – 90% 的边沿要多久（ns）。没有封装，电源理想。"""
    t = ["* 驱动管", *MODEL, f"vdd vdd 0 {vdd}", f"vg g 0 pwl(0 0 1n 0 {1 + tn}n {vdd} 41n {vdd} {41 + tp}n 0)"]
    m = []
    for k, c in enumerate(loads):
        t += [f"mn{k} o{k} g 0 0 nout w={wn:.6g} l=1", f"mp{k} o{k} g vdd vdd pout w={wp:.6g} l=1", f"c{k} o{k} 0 {c + 2:g}p"]          # 焊盘自己有 2 pF（取）
        m += [f"meas tran f{k} trig v(o{k}) val={.9 * vdd:g} fall=1 targ v(o{k}) val={.1 * vdd:g} fall=1", f"meas tran r{k} trig v(o{k}) val={.1 * vdd:g} rise=1 targ v(o{k}) val={.9 * vdd:g} rise=1"]
    v = spice([*t, ".tran 10p 80n", ".control", "run", *m, ".endc", ".end"], "fit")
    return [1e9 * v[f"r{k}"] for k in range(len(loads))], [1e9 * v[f"f{k}"] for k in range(len(loads))]


def fit(corner: str):
    """四个未知数：N 管、P 管的宽度，栅极电压升、降各用多久。每次改一个，变好就留下，步子越来越小。2 pF 那一格不管：板上没有那么轻的负载。"""
    vdd, loads, rise, fall = table(corner)
    off = lambda a, b: sum((x / y - 1) ** 2 for x, y in zip(a[1:], b[1:]))                                    # noqa: E731
    x, step = [0.0108, 0.0097, 1.0, 1.0], [1.3, 1.3, 1.4, 1.4]

    def cost(p):
        r, f = edges(*p, vdd, loads)
        return off(f, fall), off(r, rise)                                                                     # N 管只管下降沿，P 管只管上升沿
    best = cost(x)
    for _ in range(9):
        for i in range(4):
            for s in (step[i], 1 / step[i]):
                y = x[:]
                y[i] *= s
                c = cost(y)
                if c[i % 2] < best[i % 2]:
                    x, best = y, c
                    break
        step = [1 + (s - 1) * 0.7 for s in step]
    r, f = edges(*x, vdd, loads)
    amp = [w / 2 * (vdd - 0.7) ** 2 * (1 + 0.03 * vdd) for w in x[:2]]
    return dict(vdd=vdd, wn=x[0], wp=x[1], tn=x[2], tp=x[3], amp=amp), loads, (rise, r), (fall, f)


def driver(corner: str) -> dict:
    f = B / "driver.json"
    if not f.exists():
        B.mkdir(exist_ok=True)
        f.write_text(json.dumps({c: fit(c)[0] for c in ("typ", "fast")}, indent=1), encoding="utf-8")
    return json.loads(f.read_text(encoding="utf-8"))[corner]


# ───────────────────────── 地弹 ─────────────────────────
def wiring() -> dict[str, tuple[float, float]]:
    """按打线图算出来的几组线：（电感 nH，电阻 Ω）。"""
    g = coil.groups()
    val = lambda ws: (coil.together([coil.wire_path(w) for w in ws]), coil.ohms([coil.wire_path(w) for w in ws]))                     # noqa: E731
    long = g["最长的信号线"][0]
    near = sorted(g["信号"], key=lambda w: abs(w.x - long.x) + abs(w.y - long.y))[:3]                           # 三根挨着的长线
    some = g["信号"][::5]
    return {"一根": val([long]), "三根": val(near), "底部": val(g["引脚的地，打到底下"]), "电源": val(g["引脚电源 +3.3 V"]),
            "信号": (sum(val([w])[0] for w in some) / len(some), sum(val([w])[1] for w in some) / len(some)), "没有": (1e-4, 1e-4)}


def bounce(name: str, corner: str = "fast", n: int = 16, gnd: str = "底部", vdd: str = "电源", scale: float = 1.0, more: float = 1.0, slow: float = 1.0, weak: float = 1.0, rail: float = 50, load: float = 15,
           own: dict | None = None, wave: bool = False) -> dict[str, float]:
    """scale：3.3 V 那几根线的电感再乘多少；more：全部电感一起乘多少；slow：栅极慢几倍；weak：驱动管窄成几分之几。"""
    d, w = own or driver(corner), wiring()
    (lg, rg), (lv, rv), (ls, rs) = w[gnd], w[vdd], w["信号"]
    lg, lv, ls, rv = lg * more, lv * more * scale, ls * more, rv * scale
    v, wn, wp = d["vdd"], d["wn"] * weak, d["wp"] * weak
    coil_ = lambda nm, a, b, nh: f"l{nm} {a} {b} {nh:.5g}n" if nh > 1e-3 else f"rl{nm} {a} {b} 1e-4"      # noqa: E731  没有电感就只放一个小电阻：电感写成接近 0 的数，仿真器会自己振起来
    ctl = ["run", "meas tran up max v(vss) from=1n to=20n", "meas tran low max v(qlb) from=1n to=20n", "meas tran dn min v(vdd) from=21n to=40n", "meas tran high min v(qhb) from=21n to=40n",
           f"meas tran fall when v(ob)={v / 2} fall=1", f"meas tran rise when v(ob)={v / 2} rise=1"] + (["set wr_singlescale", "option numdgt=5", f"wrdata {name}.txt v(ob) v(vss) v(qlb) v(vdd)"] if wave else [])
    m = spice([f"* {name}", *MODEL, f"vb vb 0 {v}", coil_("v", "vb", "v1", lv), f"rv v1 vdd {rv:.5g}", coil_("g", "vss", "g1", lg), f"rg g1 0 {rg:.5g}", "rd vdd vd 0.5", f"cd vd vss {rail}p",
               "* 栅极的波形是在芯片里做出来的，所以跟着芯片自己的电源和地走", f"vr r 0 pwl(0 0 1n 0 {1 + d['tn'] * slow:.5g}n 1 21n 1 {21 + d['tp'] * slow:.5g}n 0)", "bg g vss v=v(r)*(v(vdd)-v(vss))",
               f"mn o g vss vss nout w={wn:.6g} l=1 m={n}", f"mp o g vdd vdd pout w={wp:.6g} l=1 m={n}", f"cp o vss {2 * n}p", f"ls o o1 {ls / n:.5g}n", f"rs o1 ob {rs / n:.5g}", f"cl ob 0 {n * load:g}p",
               "* 不动的一低一高", f"mql ql vdd vss vss nout w={wn:.6g} l=1", "cql ql vss 2p", f"lql ql ql1 {ls:.5g}n", f"rql ql1 qlb {rs:.5g}", f"clql qlb 0 {load:g}p",
               f"mqh qh vss vdd vdd pout w={wp:.6g} l=1", "cqh qh vss 2p", f"lqh qh qh1 {ls:.5g}n", f"rqh qh1 qhb {rs:.5g}", f"clqh qhb 0 {load:g}p",
               ".options reltol=1e-4", ".tran 10p 41n", ".control", *ctl, ".endc", ".end"], name)
    return dict(up=m["up"], low=m["low"], sag=v - m["dn"], high=m["high"], late=1e9 * m["fall"] - 1, ok=m["low"] < VIL and m["high"] > VIH)


def line(what: str, r: dict) -> str:
    return (f"{what:　<7}　芯片的地 +{r['up']:.2f} V　不动的低电平 {r['low']:.2f} V {'ok' if r['low'] < VIL else '超过 0.8'}　　芯片的 3.3 V 降 {r['sag']:.2f} V　不动的高电平 {r['high']:.2f} V {'ok' if r['high'] > VIH else '低于 2.0'}")


GROUND = (("一根长线", "一根"), ("三根挨着的长线", "三根"), ("打到底部焊盘", "底部"), ("没有电感", "没有"))
GUESS = dict(vdd=3.3, wn=0.01615, wp=0.01615, tn=0.3, tp=0.3)        # 第一次凭感觉：3.3 V 下 60 mA，栅极 0.3 ns 走完


def main(argv: list[str]) -> int:
    what = (argv or [""])[0]
    js = "--json" in argv
    if what == "fit":
        res = {}
        for c in ("typ", "fast"):
            d, loads, *both = fit(c)
            res[c] = d
            print(f"{c}　{d['vdd']} V　短路电流 N 管 {1000 * d['amp'][0]:.0f} mA，P 管 {1000 * d['amp'][1]:.0f} mA")
            print("  负载 pF 　　" + "".join(f"{v:7.0f}" for v in loads))
            for nm, (a, b) in zip(("上升 ns", "下降 ns"), both):
                print(f"  {nm}　表 　" + "".join(f"{v:7.2f}" for v in a) + f"\n  　　　　模型 " + "".join(f"{v:7.2f}" for v in b) + "　差 " + " ".join(f"{100 * (y / x - 1):+.0f}%" for x, y in zip(a, b)))
        B.mkdir(exist_ok=True)
        (B / "driver.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    elif what == "ground":
        out = {nm: bounce(f"g_{k}", gnd=g, vdd="没有" if g == "没有" else "电源") for k, (nm, g) in enumerate(GROUND)}
        more = bounce("g_more", gnd="一根", more=1.25)
        if js:
            print(json.dumps({"wires": wiring(), "rows": out, "more": more}, ensure_ascii=False))
            return 0
        print("16 个 30 mA 的输出同时翻转，每个 15 pF，最快的工艺角（3.6 V，零下 40 度）")
        for nm, r in out.items():
            print("  " + line(nm, r))
        near = "正好压在 0.8 的线上" if abs(more["low"] - VIL) < 0.02 else "还在 0.8 以内" if more["low"] < VIL else "超过了 0.8"
        print(f"电感全部加大 25% 再算“一根长线”：不动的低电平 {more['low']:.2f} V，{near}")
    elif what == "count":
        out = [(n, bounce(f"n{n}", "typ", n, "一根", "没有")) for n in (1, 2, 4, 8, 16, 32)]
        if js:
            print(json.dumps(out))
            return 0
        print("地只有一根长线，典型的工艺角，3.3 V 当作理想的")
        for n, r in out:
            print(f"  {n:2d} 个　芯片的地 {1000 * r['up']:4.0f} mV　　要是成正比，应当 {1000 * n * out[0][1]['up']:5.0f} mV　　输出晚了 {r['late'] - out[0][1]['late']:.2f} ns")
    elif what == "remedy":
        cases = (("现在这样", {}), ("3.3 V 的线从三根加到六根", dict(scale=0.5)), ("栅极慢一倍", dict(slow=2)), ("换成 16 mA 的引脚", dict(weak=16 / 30)), ("芯片里的电容从 50 加到 200 pF", dict(rail=200)), ("芯片里的电容从 50 加到 1500 pF", dict(rail=1500)), ("只让 8 个一起翻", dict(n=8)))
        out = {nm: bounce(f"r{k}", **kw) for k, (nm, kw) in enumerate(cases)}
        if js:
            print(json.dumps(out, ensure_ascii=False))
            return 0
        for nm, r in out.items():
            print(f"  芯片的 3.3 V 降 {r['sag']:.2f} V　输出晚 {r['late']:.2f} ns　{nm}")
    elif what == "guess":
        a, b = bounce("guess", gnd="一根", own=GUESS), bounce("g_0", gnd="一根")
        print(f"凭感觉（60 mA，栅极 0.3 ns）：不动的低电平 {a['low']:.2f} V　　照 IHP 的表凑出来的管子：{b['low']:.2f} V")
    elif what == "wave":
        bounce("wave", gnd="一根", wave=True)
        if js:                                                      # 隔几个点取一个，页面上够用了
            rows = [[float(v) for v in t.split()] for t in (B / "wave.txt").read_text().splitlines() if t.strip()]
            keep, last = [], -1.0
            for r in rows:
                if 1e9 * r[0] - last >= 0.05 and 1e9 * r[0] <= 9:
                    keep.append([round(1e9 * r[0], 3), *(round(v, 4) for v in r[1:])])
                    last = 1e9 * r[0]
            print(json.dumps(keep))
            return 0
        print("build/wave.txt：时间，输出，芯片的地，不动的低电平，芯片的 3.3 V")
    else:
        sys.exit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
