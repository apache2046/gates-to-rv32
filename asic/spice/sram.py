#!/usr/bin/env python3
"""六管 SRAM 位元：它靠什么记住，读的时候为什么会晃，写的时候谁压过谁。

    python3 sram.py butterfly             蝶形曲线和静态噪声容限：保持、读（make sram）
    python3 sram.py butterfly --vdd 0.8   换电源电压
    python3 sram.py read                  读一次：位线多久才降下 100 mV（make sram-read）
    python3 sram.py write                 写一次：多久翻过来，位线要拉到多低（make sram-write）
    python3 sram.py write --bl 1.0        位线只拉到 1.0 V，写得进去吗
    python3 sram.py mc 200                200 个位元，每只管子都带随机的失配，看读噪声容限的分布（make sram-mc）
    python3 sram.py vmin                  同样的 200 个，电源一路降下去（make sram-vmin）
    python3 sram.py butterfly --pd 0.42 --pg 1.26 --pu 0.42       换尺寸。位元专用的模型只认上面三个数，换了尺寸就改用普通晶体管
                                          （最窄 0.36），所以只能拿这样量出来的几组互相比，看趋势

管子的尺寸取自代工厂的位元 sram_sp_cell_opt1（微米，沟道长都是 0.15）：
    下拉 N 管 0.21    传输 N 管 0.14    上拉 P 管 0.14
"""
from __future__ import annotations

import argparse
import json
import math
import sys

from spicelib import B, deck, run

P = "sky130_fd_pr__"
STOCK = {"pd": 0.21, "pg": 0.14, "pu": 0.14}
SPECIAL = {"pd": "special_nfet_latch", "pg": "special_nfet_pass", "pu": "special_pfet_latch"}      # 位元专用的管子，模型只对这几个尺寸有效
PLAIN = {"pd": "nfet_01v8", "pg": "nfet_01v8", "pu": "pfet_01v8_hvt"}


def fet(role: str, name: str, d: str, g: str, s: str, size: dict) -> str:
    kind = (SPECIAL if size == STOCK else PLAIN)[role]
    return f"x{name} {d} {g} {s} {'vdd' if role == 'pu' else '0'} {P}{kind} w={size[role]:g} l=0.15"


def half(k: str, inp: str, out: str, wl: str, bl: str, size: dict) -> list[str]:
    """位元的一半：一个反相器加一只传输管。"""
    return [fet("pu", f"pu{k}", out, inp, "vdd", size), fet("pd", f"pd{k}", out, inp, "0", size), fet("pg", f"pg{k}", bl, wl, out, size)]


def snm(vin: list[float], f: list[float], g: list[float]) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """两条传输曲线 y = f(x) 和 x = g(y) 围出两只“翅膀”。返回左上、右下两只里能放下的最大正方形：(边长, 左下角 x, 左下角 y)。
    做法：沿 45° 线 y = x + c 截两条曲线，两个交点的横坐标之差就是以它们为对角的正方形的边长。"""
    def cross(xs, ys, c):                       # 折线 (xs, ys) 上 y − x = c 的点的横坐标；y − x 沿曲线单调下降
        for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
            a, b = y0 - x0 - c, y1 - x1 - c
            if a >= 0 >= b and a != b:
                return x0 + (x1 - x0) * a / (a - b)
        return None
    pts = list(zip(g[::-1], vin[::-1]))         # 第二条曲线按横坐标从小到大
    gx, gy = [p[0] for p in pts], [p[1] for p in pts]
    top, up, down = vin[-1], (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    for k in range(-400, 401):
        c = top * k / 400
        a, b = cross(vin, f, c), cross(gx, gy, c)
        if a is not None and b is not None:
            up, down = max(up, (a - b, b, b + c)), max(down, (b - a, a, a + c))
    return up, down


def butterfly(vdd: float, size: dict, temp: float = 25, corner: str = "tt") -> dict:
    out = {}
    for mode, wl in (("hold", 0), ("read", vdd)):
        net = deck("vin a 0 0", f"vwl wl 0 {wl:g}", f"vbl bl 0 {vdd:g}", *half("1", "a", "y", "wl", "bl", size),
                   control=[f"dc vin 0 {vdd:g} {vdd / 180:g}", f"wrdata build/sram_{mode}.txt v(y)"], vdd=vdd, temp=temp, corner=corner, title=f"SRAM 半个位元，{mode}")
        r = run(net, f"sram_{mode}")
        x, y = r.data(f"sram_{mode}.txt")
        both = snm(x, y, y)
        out[mode] = {"x": x, "y": y, "snm": min(b[0] for b in both), "box": both[0]}
    return out


def cell(size: dict) -> list[str]:
    return half("l", "qb", "q", "wl", "bl", size) + half("r", "q", "qb", "wl", "blb", size)


def read(size: dict, cbl: float = 100.0, vdd: float = 1.8) -> dict:
    """q 存 0。两条位线先充到电源电压再放开，然后打开字线。"""
    net = deck(*cell(size), f"vwl wl 0 pulse(0 {vdd} 0.2n 30p 30p 1.5n 10n)", f"cbl bl 0 {cbl}f", f"cblb blb 0 {cbl}f", f".ic v(bl)={vdd} v(blb)={vdd} v(q)=0 v(qb)={vdd}",
               control=["tran 1p 2.2n uic", "wrdata build/sram_read.txt v(wl) v(bl) v(blb) v(q) v(qb)", "let t1 = -1", f"meas tran t1 trig v(wl) val={vdd / 2} rise=1 targ v(bl) val={vdd - 0.1} fall=1",
                        "meas tran bump max v(q)", "meas tran qend find v(qb) at=2.1n", 'echo "ROW $&t1 $&bump $&qend"'], vdd=vdd, title="读一次")
    t, bump, qend = run(net, "sram_read", may_miss=True).rows("ROW")[0]
    return {"t100": t * 1e12, "bump": bump, "ok": qend > vdd / 2, "i_read": cbl * 1e-15 * 0.1 / t}


def write(size: dict, vdd: float = 1.8, vbl: float = 0.0) -> dict:
    """q 原来是 1；位线 bl 拉到 vbl（应当是 0）、blb 留在电源，打开字线，把 q 写成 0。"""
    net = deck(*cell(size), f"vwl wl 0 pulse(0 {vdd} 0.2n 30p 30p 0.6n 10n)", f"vbl bl 0 {vbl:.4f}", f"vblb blb 0 {vdd}", f".ic v(q)={vdd} v(qb)=0",
               control=["tran 0.5p 1.2n uic", "wrdata build/sram_write.txt v(wl) v(q) v(qb)", "let t1 = -1", "let t2 = -1", f"meas tran t1 trig v(wl) val={vdd / 2} rise=1 targ v(q) val={vdd / 2} fall=1",
                        f"meas tran t2 trig v(wl) val={vdd / 2} rise=1 targ v(qb) val={0.8 * vdd} rise=1", "meas tran qend find v(q) at=1.1n", 'echo "ROW $&t1 $&t2 $&qend"'], vdd=vdd, title="写一次")
    t1, t2, qend = run(net, "sram_write", may_miss=True).rows("ROW")[0]
    return {"t_q": t1 * 1e12, "t_qb": t2 * 1e12, "ok": qend < vdd / 2}


def write_margin(size: dict, vdd: float = 1.8) -> float:
    """位线最高停在多少伏还写得进去（V）。越高，写得越有把握。"""
    lo, hi = 0.0, vdd                                   # lo 写得进，hi 写不进
    if not write(size, vdd)["ok"]:
        return 0.0
    while hi - lo > 0.005:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if write(size, vdd, mid)["ok"] else (lo, mid)
    return lo


def monte_carlo(n: int, vdd: float, size: dict, seed: int = 1) -> list[float]:
    """n 个位元的读噪声容限（V）。每个位元的左右两半各放一份，六只管子各带自己的随机失配。"""
    lines = ["vin a 0 0", f"vwl wl 0 {vdd:g}", f"vbl bl 0 {vdd:g}"]
    for k in range(n):
        lines += half(f"l{k}", "a", f"y{k}", "wl", "bl", size) + half(f"r{k}", "a", f"z{k}", "wl", "bl", size)
    net = deck(*lines, control=[f"dc vin 0 {vdd:g} {vdd / 60:g}", "wrdata build/sram_mc.txt " + " ".join(f"v(y{k}) v(z{k})" for k in range(n))], vdd=vdd, title=f"{n} 个带失配的位元")
    net = net.replace(".temp", f".param mc_mm_switch=1\n.option seed={seed}\n.temp", 1)
    x, *cols = run(net, "sram_mc").data("sram_mc.txt")
    return [min(b[0] for b in snm(x, cols[2 * k], cols[2 * k + 1])) for k in range(n)]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["butterfly", "read", "write", "mc", "vmin"])
    ap.add_argument("n", nargs="?", type=int, default=200)
    ap.add_argument("--vdd", type=float, default=1.8)
    ap.add_argument("--bl", type=float, default=0.0, help="写的时候位线拉到多少伏")
    for k in STOCK:
        ap.add_argument(f"--{k}", type=float, default=STOCK[k])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    size = {k: getattr(a, k) for k in STOCK}
    if size != STOCK and min(size.values()) < 0.36:
        sys.exit("换尺寸时三个宽度都要给，每个不小于 0.36，例如 --pd 0.84 --pg 0.42 --pu 0.42")
    B.mkdir(exist_ok=True)
    if a.mode == "butterfly":
        r = butterfly(a.vdd, size)
        if a.json:
            print(json.dumps(r))
            return 0
        print(f"电源 {a.vdd:g} V，管宽（微米）：下拉 {size['pd']:g}　传输 {size['pg']:g}　上拉 {size['pu']:g}")
        print(f"  保持（字线 0）　静态噪声容限 {1000 * r['hold']['snm']:.0f} mV")
        print(f"  读（字线打开）　静态噪声容限 {1000 * r['read']['snm']:.0f} mV；存 0 的那一端被顶到 {r['read']['y'][-1]:.2f} V")
    elif a.mode == "read":
        r = read(size, vdd=a.vdd)
        print(f"位线电容 100 fF。字线打开后，位线降下 100 mV 用了 {r['t100']:.0f} ps（平均电流 {1e6 * r['i_read']:.0f} µA）；存 0 的节点最高晃到 {r['bump']:.2f} V")
        print("PASS  读完之后存的值没有变" if r["ok"] else "FAIL  读坏了：存的值翻了过来")
        return 0 if r["ok"] else 1
    elif a.mode == "write":
        r = write(size, vdd=a.vdd, vbl=a.bl)
        print(f"字线打开后 {r['t_q']:.0f} ps，q 从 1 降过一半；另一端 {r['t_qb']:.0f} ps 升到 80%" if r["ok"] else "字线关上时 q 仍然是 1")
        if not a.bl:
            print(f"位线最高停在 {write_margin(size, a.vdd):.2f} V 还写得进去")
        print("PASS  写进去了" if r["ok"] else "FAIL  没写进去")
        return 0 if r["ok"] else 1
    elif a.mode == "vmin":
        print(f"{a.n} 个带随机失配的位元，读噪声容限（mV）")
        print("  电源      平均    标准差    最差    平均离 0 有几个标准差")
        for vdd in (1.8, 1.2, 1.0, 0.8, 0.7, 0.6):
            v = [1000 * x for x in monte_carlo(a.n, vdd, size)]
            mean = sum(v) / len(v)
            sd = math.sqrt(sum((x - mean) ** 2 for x in v) / (len(v) - 1))
            print(f"  {vdd:.1f} V    {mean:5.0f}     {sd:5.1f}    {min(v):5.0f}        {mean / sd:5.1f}")
    else:
        v = sorted(monte_carlo(a.n, a.vdd, size))
        mean = sum(v) / len(v)
        sd = math.sqrt(sum((x - mean) ** 2 for x in v) / (len(v) - 1))
        if a.json:
            print(json.dumps({"snm": v, "mean": mean, "sd": sd}))
            return 0
        print(f"{len(v)} 个位元，电源 {a.vdd:g} V：读噪声容限平均 {1000 * mean:.0f} mV，标准差 {1000 * sd:.1f} mV，最差 {1000 * v[0]:.0f} mV")
        print(f"平均值离 0 有 {mean / sd:.1f} 个标准差")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
