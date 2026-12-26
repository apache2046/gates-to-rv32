#!/usr/bin/env python3
"""电流是一下一下来的：处理器实测的电流波形，经过封装的电感和片上的电容，电源会抖多少。

    python3 pulse.py load               电流波形：平均、峰值、最挤的半纳秒（make load）
    python3 pulse.py decap              去耦电容单元各有多大，整片一共多少（make decap，用 ngspice）
    python3 pulse.py droop              电源最低掉到多少：自己积分，和 ngspice 对（make droop）
    python3 pulse.py sweep              引脚多几根、片上电容多一点，各有多大用处（make sweep）
    python3 pulse.py slow               电源在抖的时候，一串门慢多少（make slow，用 ngspice）
    python3 pulse.py one pins=4 cdie=400 f=80        自己定一种（cdie 单位 pF，f 单位 MHz）

整片裸片当成一个点：片上的电容和负载接在一起，外面串着引线的电感、电阻和供电网格的电阻。
"""
from __future__ import annotations

import csv
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, B = HERE / "data", HERE / "build"
VDD, STEP = 1.8, 20e-12
LEAD_L, LEAD_R = 2.65e-9, 0.294                            # 一根引线：48 脚 QFN，出处见 data/SOURCE.txt
ENTRY = {1: [(0, 0.5)], 2: [(0, 0.5), (1, 0.5)], 4: [(0, 0), (0, 1), (1, 0), (1, 1)], 6: [(x, y) for x in (0, 1) for y in (0, 0.5, 1)]}


@lru_cache(None)
def load(column: str = "vdd_mean_mA") -> list[float]:
    """一个时钟周期（20 ns）里的电流，每 20 ps 一格，安。第 0 格是时钟上升沿。"""
    with open(DATA / "rv32_current.csv") as f:
        return [max(0.0, float(r[column])) * 1e-3 for r in csv.DictReader(f)]


def at_clock(mhz: float) -> list[float]:
    """换一个时钟频率：每个沿引起的那一阵电流形状不变，只是两阵之间离得近了或者远了。"""
    w, n = load(), round(1e6 / mhz / 20)
    half = len(w) // 2
    out = [0.0] * n
    for k, x in enumerate(w):
        out[(k if k < half else k - half + n // 2) % n] += x
    return out


@lru_cache(None)
def grid_ohm(pins: int) -> float:
    """电源网加地网，从入口到一个平均位置的单元，相当于多少欧。"""
    from grid import cells, solve
    amps = sum(c["uA"] for c in cells()) * 1e-6
    total = 0.0
    for net in ("VPWR", "VGND"):
        g, _, v = solve(net, ENTRY[min(ENTRY, key=lambda k: abs(k - pins))])
        d = g.drop(v)
        total += sum(d) / len(d) / amps
    return total


def on_die() -> tuple[float, float]:
    """片上的电容（法）：去耦电容单元一共多少，静止的逻辑一共多少。"""
    one = {"decap_3": 6.77, "decap_4": 11.77, "decap_6": 21.74, "decap_8": 31.73, "decap_12": 51.70}      # fF，make decap 量出来的
    with open(DATA / "rv32_area.csv") as f:
        rows = {r["kind"]: r for r in csv.DictReader(f)}
    with open(DATA / "cellcap.csv") as f:
        cap = list(csv.DictReader(f))
    dense = sum(float(r["mean_fF"]) for r in cap) / sum(float(r["area_um2"]) for r in cap)                # fF/µm²
    return sum(int(rows[k]["count"]) * c for k, c in one.items()) * 1e-15, dense * float(rows["logic"]["area_um2"]) * 1e-15


def droop(cdie: float, pins: int = 2, wave=None, cycles: int = 20) -> list[float]:
    """最后一个周期里片上的电压。两个未知数，用梯形法一步一步往前走。"""
    wave = wave or load()
    l, r = 2 * LEAD_L / pins, 2 * LEAD_R / pins + grid_ohm(pins)
    a, b = STEP / (2 * l), STEP / (2 * cdie)
    n = len(wave)
    i = sum(wave) / n
    v, out = VDD - r * i, []
    for k in range(n * cycles):
        w = wave[k % n] + wave[k % n - 1]        # 这一步两头的负载电流
        p = i + a * (2 * VDD - r * i - v)        # i' (1 + a r) + a v' = p
        q = v + b * (i - w)                      # v' - b i' = q
        i = (p - a * q) / (1 + a * r + a * b)
        v = q + b * i
        if k >= n * (cycles - 1):
            out.append(v)
    return out


def write_load(wave: list[float]) -> None:
    """负载写成 ngspice 的折线电流源，周而复始。几乎在一条直线上的点省掉。"""
    B.mkdir(exist_ok=True)
    pts, n = [], len(wave)
    for k in range(n + 1):
        y = wave[k % n]
        if 0 < k < n and abs(y - (wave[k - 1] + wave[(k + 1) % n]) / 2) < 2e-6:
            continue
        pts.append(f"{k * 0.02:.2f}n {y:.5g}")
    (B / "load.inc").write_text("iload die 0 pwl(\n+ " + "\n+ ".join(pts) + "\n+ ) r=0\n", encoding="utf-8")


def mv(x: float) -> str:
    return f"{x * 1e3:6.1f} mV"


def cmd_load(a) -> int:
    for col, zh in (("vdd_mean_mA", "平均的一个周期"), ("vdd_worst_mA", "最忙的一个周期")):
        w = load(col)
        win = max(sum(w[(k + j) % len(w)] for j in range(25)) for k in range(len(w))) * STEP
        print(f"{zh}：平均 {sum(w) / len(w) * 1e3:.2f} mA，最高 {max(w) * 1e3:.0f} mA（时钟沿之后 {w.index(max(w)) * 0.02:.2f} ns），最挤的 0.5 ns 搬走 {win * 1e12:.1f} pC")
    w = load()
    busy = sum(1 for x in w if x > sum(w) / len(w)) / len(w)
    print(f"电流高于平均值的时间只占 {busy * 100:.0f}%")
    return 0


def cmd_decap(a) -> int:
    from ng import run
    m = run("decap.sp").meas
    with open(DATA / "rv32_area.csv") as f:
        rows = {r["kind"]: r for r in csv.DictReader(f)}
    print("  单元          电容        面积        每平方微米     处理器里有")
    area = 0.0
    for k in (3, 4, 6, 8, 12):
        r = rows[f"decap_{k}"]
        one = float(r["area_um2"]) / int(r["count"])
        area += float(r["area_um2"])
        c = m[f"c{k}"] * 1e15
        print(f"  decap_{k:<3}   {c:6.2f} fF   {one:6.2f} µm²    {c / one:5.2f} fF      {int(r['count']):,} 个")
    cells, logic = on_die()
    total = sum(float(r["area_um2"]) for r in rows.values())
    print(f"去耦电容单元一共 {cells * 1e12:.0f} pF，占全部面积的 {area / total * 100:.0f}%；逻辑占 {float(rows['logic']['area_um2']) / total * 100:.0f}%，剩下的是填充单元")
    print(f"不动的逻辑门自己也有大约 {logic * 1e12:.0f} pF；合计 {(cells + logic) * 1e12:.0f} pF")
    return 0


def cmd_droop(a) -> int:
    from ng import run
    c = sum(on_die())
    write_load(load())
    r = run("droop.sp", {"rgrid": f"{grid_ohm(2):.3f}", "cdie": f"{c * 1e12:.1f}p"})
    t, v = r.wave[0], r.wave[1]
    last = [x for s, x in zip(t, v) if s >= 380e-9]
    mine = droop(c)
    still = VDD - sum(mine) / len(mine)
    print(f"电源、地各 2 根引脚，供电网格 {grid_ohm(2):.2f} Ω，片上电容 {c * 1e12:.0f} pF")
    print(f"  按平均电流算（静态）        低 {mv(still)}")
    print(f"  最低的时候，自己积分        低 {mv(VDD - min(mine))}   时钟沿之后 {mine.index(min(mine)) * 0.02:.2f} ns")
    print(f"  最低的时候，ngspice         低 {mv(VDD - min(last))}")
    print(f"  弹回来最高（自己积分）      高 {mv(max(mine) - VDD)}")
    bare = droop(on_die()[1])
    print(f"  没有去耦电容单元的话        低 {mv(VDD - min(bare))}，是 1.8 V 的 {(VDD - min(bare)) / VDD * 100:.0f}%")
    return 0


def cmd_sweep(a) -> int:
    print("电源最低掉多少（mV）。横着：片上电容；竖着：电源和地各有几根引脚")
    caps = (107, 200, 286, 400, 800, 1600)
    print("  引脚  " + "".join(f"{c:>8d} pF" for c in caps))
    for pins in (1, 2, 4, 6):
        print(f"  {pins:3d}   " + "".join(f"{(VDD - min(droop(c * 1e-12, pins))) * 1e3:11.1f}" for c in caps))
    return 0


CHAIN = """* 一串反相器，每一级后面带四个一样大的（自己算一个，另外挂三个）；电源是上一步算出来的、正在抖的电压
.include "../../.tools/pdk/sky130_spice/models_tt.spice"
.temp 25
.subckt inv a y vdd size=1
xp y a vdd vdd sky130_fd_pr__pfet_01v8_hvt w=1    l=0.15 ad=0.26  as=0.26  pd=2.52 ps=2.52 m={{size}}
xn y a 0   0   sky130_fd_pr__nfet_01v8     w=0.65 l=0.15 ad=0.169 as=0.169 pd=1.82 ps=1.82 m={{size}}
.ends
vdd vdd 0 pwl({supply})
vin n0 0 pwl(0 0 {start}n 0 {start2}n 1.8)
{stages}
.control
tran 5p {stop}n
wrdata build/chain.txt {probe}
.endc
.end
"""


def chain(stages: int, supply: list[tuple[float, float]], start: float) -> float:
    """皮秒：从第 2 级的输出到最后一级的输出（两个都是同一个方向的沿）。"""
    from ng import cross, text
    body = [f"x{k} n{k} n{k + 1} vdd inv\nxl{k} n{k + 1} z{k} vdd inv size=3" for k in range(stages + 2)]
    pts = " ".join(f"{t:.4g}n {v:.5g}" for t, v in supply)
    r = text(CHAIN.format(supply=pts, start=start, start2=start + 0.05, stages="\n".join(body), stop=start + 0.11 * stages + 1.5, probe=f"v(n2) v(n{stages + 2}) v(vdd)"), "chain")
    t, a, b, _ = r.wave
    return (cross(t, b, 0.9, last=False) - cross(t, a, 0.9, last=False)) * 1e12


def cmd_slow(a) -> int:
    c = sum(on_die())
    bare, full = droop(on_die()[1]), droop(c)
    print("一串反相器，时钟沿之后 0.9 ns 出发。延迟（ps）：")
    print("  级数    电源稳在 1.8 V    照上面那样抖     没有去耦电容单元")
    for n in (6, 20, 80):
        row = []
        for v in (None, full, bare):
            pts = [(0.0, VDD), (60.0, VDD)] if v is None else [(k * 0.02 * 5, v[k * 5 % len(v)]) for k in range(0, 200 * 2)]
            row.append(chain(n, pts, 0.8))
        print(f"  {n:4d}      {row[0]:8.1f}       {row[1]:8.1f}（{(row[1] / row[0] - 1) * 100:+.1f}%）   {row[2]:8.1f}（{(row[2] / row[0] - 1) * 100:+.1f}%）")
    return 0


def cmd_one(a: list[str]) -> int:
    p = dict(x.split("=") for x in a)
    c, pins, f = float(p.get("cdie", sum(on_die()) * 1e12)) * 1e-12, int(p.get("pins", 2)), float(p.get("f", 50))
    v = droop(c, pins, at_clock(f), cycles=max(20, int(f) // 3))
    print(f"引脚各 {pins} 根，片上 {c * 1e12:.0f} pF，{f:g} MHz：最低掉 {(VDD - min(v)) * 1e3:.1f} mV（{(VDD - min(v)) / VDD * 100:.1f}%），平均低 {(VDD - sum(v) / len(v)) * 1e3:.1f} mV")
    return 0


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "droop"
    sys.exit(globals()[f"cmd_{what}"](sys.argv[2:]))
