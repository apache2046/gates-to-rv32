#!/usr/bin/env python3
"""抽查这个目录里的每一样东西，每一条都和一个独立的结果比；再确认几份故意弄错的会被发现（make check）。"""
from __future__ import annotations

import csv
import math
import random
import subprocess
import sys
from pathlib import Path

import cap2d
import em
import pulse
import tech
import xtalk
from grid import PART, cells, crowded, pdnsim_most, solve
from mesh import Mesh
from ng import run

HERE = Path(__file__).resolve().parent
failed = 0


def check(ok: bool, text: str) -> None:
    global failed
    failed += not ok
    print(("  ok    " if ok else "  不对  ") + text)


def strips(w: float, s: float, b: float) -> tuple[float, float]:
    """两条没有厚度的带子夹在两块地正中间：电容的精确解（Cohn 1955），（每根对地, 两根之间）÷ 介电常数。"""
    def k_of(x: float) -> float:
        a, c = 1.0, math.sqrt(1 - x * x)
        while abs(a - c) > 1e-14:
            a, c = (a + c) / 2, math.sqrt(a * c)
        return math.pi / 2 / a
    t, u = math.tanh(math.pi * w / 2 / b), math.tanh(math.pi * (w + s) / 2 / b)
    even, odd = (4 * k_of(k) / k_of(math.sqrt(1 - k * k)) for k in (t * u, t / u))
    return even, (odd - even) / 2


def supply() -> None:
    m = Mesh()
    m.pin("pad", 1.8)
    m.res("pad", "a", 0.5)
    m.pull("a", 0.01)
    check(abs(m.solve()["a"] - 1.795) < 1e-12, "mesh：一个电阻、一个负载，和手算一样")
    for feed, limit in (("full", 0.03), ("corner", 1.0)):
        for net in ("VPWR", "VGND"):
            g, m, v = solve(net, feed)
            err = max(abs(d * 1e6 - c[f"pdnsim_{net.lower()}_{feed}_uV"]) for d, c in zip(g.drop(v), cells())) / 1e3
            into = sum(i for a, b, i in m.currents(v) if a in m.v0 and b not in m.v0) - sum(i for a, b, i in m.currents(v) if b in m.v0 and a not in m.v0)
            want = sum(c["uA"] for c in cells()) * 1e-6 * (1 if net == "VPWR" else -1)
            check(err < limit and abs(into - want) < 1e-9, f"grid {net} {feed}：和 PDNSim 比，一个单元最多差 {err:.3f} mV（限 {limit}）；进来的电流等于取走的")
    ours = {(net, k): crowded(*solve(net, "corner"))[k][1] for net in ("VPWR", "VGND") for k in PART if k not in ("met2", "met3")}
    far, where = max((abs(ma / pdnsim_most()[net, "corner", k] - 1), f"{net} {PART[k]}") for (net, k), ma in ours.items())
    check(far < 0.05, f"最挤的金属和通孔：电流和 PDNSim 列出来的比，最多差 {far * 100:.1f}%（{where}）")
    one, four = (crowded(*solve("VPWR", p))["via4"][0] for p in ("corner", [(0, 0), (0, 1), (1, 0), (1, 1)]))
    check(one > 1 > four, f"第 4 – 5 层通孔：一个角供电用掉 {one * 100:.0f}%，四个入口 {four * 100:.0f}%")


def dynamic() -> None:
    c = sum(pulse.on_die())
    pulse.write_load(pulse.load())
    r = run("droop.sp", {"rgrid": f"{pulse.grid_ohm(2):.3f}", "cdie": f"{c * 1e12:.1f}p"})
    spice = pulse.VDD - min(v for t, v in zip(*r.wave[:2]) if t >= 380e-9)
    mine = pulse.VDD - min(pulse.droop(c))
    check(abs(spice - mine) < 1e-3, f"pulse：最低的时候，自己积分 {mine * 1e3:.1f} mV，ngspice {spice * 1e3:.1f} mV")
    meas = run("decap.sp").meas
    check(all(abs(meas[f"c{k}"] * 1e15 / v - 1) < 0.01 for k, v in ((3, 6.77), (4, 11.77), (6, 21.74), (8, 31.73), (12, 51.70))), "pulse：去耦电容单元的电容和程序里用的一样")


def field() -> None:
    keep, cap2d.LAYERS = cap2d.LAYERS, [(99.0, 1.0)]
    w, s = 0.3, 0.3
    q, _ = cap2d.Section({"a": (0, 0.5, w, 0.5), "b": (w + s, 0.5, 2 * w + s, 0.5), "lid": (-4.0, 1.0, 5.0, 1.0)}, 0.006, side=0.001, top=0.001).solve("a")
    cap2d.LAYERS = keep
    ground, both = strips(w, s, 1.0)
    e1, e2 = (q["a"] - q["b"]) / cap2d.EPS0 / ground - 1, q["b"] / cap2d.EPS0 / both - 1
    check(abs(e1) < 0.02 and abs(e2) < 0.05, f"cap2d：没有厚度的带子，和精确解差 {e1 * 100:+.1f}%（对地）、{e2 * 100:+.1f}%（之间）")
    with open(HERE / "data" / "wirecap.csv") as f:
        rows = [r for r in csv.DictReader(f) if (r["layer"], r["space_um"]) in (("met2", "0.28"), ("met2", "0.7"), ("met4", "0.6"))]
    worst = max(abs(cap2d.pair(r["layer"], float(r["width_um"]), float(r["space_um"]))[0] / float(r["rcx_couple_fF"]) - 1) for r in rows)
    check(worst < 0.1, f"cap2d：和 OpenRCX 的表比，三种线距最多差 {worst * 100:.0f}%（最小线距除外）")


def coupled(deck: str = "xtalk.sp") -> bool:
    def d(p: dict) -> float:
        r = run(deck, p)
        return (xtalk.cross(r.wave[0], r.wave[5], 0.9) - xtalk.cross(r.wave[0], r.wave[3], 0.9)) * 1e12
    quiet, same, against = d(xtalk.QUIET), d(xtalk.SAME), d(xtalk.OPPOSITE)
    ok = same < 0.7 * quiet and against > 1.4 * quiet
    if deck == "xtalk.sp":
        check(ok, f"xtalk：同向 {same:.0f} ps < 不动 {quiet:.0f} ps < 反向 {against:.0f} ps")
    return ok


def grown(j: float) -> float:
    """裂开以后接着用同一个求解器算：空洞长到 1 µm 要多少秒。"""
    g, k = em.push(j, em.HOT), em.spread(em.HOT)
    line, dt = em.Line(280e-6, 500), em.crack_time(j, 280e-6, em.HOT) / 200
    while line.end(g) < em.S_CRIT:
        line.step(dt, k, g)
    t, hole = 0.0, 0.0
    while hole < 1e-6:
        hole += line.step(dt, k, g, free=True)
        t, dt = t + dt, min(dt * 1.05, 1e-6 / em.drift(j, em.HOT) / 300)
    return t


def migration() -> None:
    line, err = em.Line(1.0, 200), 0.0
    for k in range(400):
        line.step(0.05 / 400, 1.0, 1.0)
    err = max(abs(s - em.series((i + 0.5) / 200, 0.05)) for i, s in enumerate(line.s))
    check(err < 1e-3, f"em：应力和级数解最多差 {err:.5f}")
    a, b = (em.crack_time(j * em.MA, 100e-6, em.HOT) for j in (1.0, 2.0))
    check(abs(a / b - 4) < 0.02, f"em：电流加倍，裂开的时间剩 1/{a / b:.2f}")
    days = [grown(j * em.MA) / 86400 for j in (1.0, 2.0)]
    far = days[1] * 86400 * em.drift(2 * em.MA, em.HOT) / 1e-6 - 1
    check(abs(days[0] / days[1] - 2) < 0.03 and abs(far) < 0.02,
          f"em：裂开以后接着仿真，2 MA/cm² 下空洞长到 1 µm 要 {days[1]:.1f} 天，和漂移速度的公式差 {far * 100:+.1f}%；电流加倍，剩 1/{days[0] / days[1]:.2f}")
    long = [em.crack_time(j * em.MA, 100e-6, em.HOT) / 3600 / h for j, h in em.PAPER.items()]
    check(all(1.15 <= x <= 1.20 for x in long), "em：裂开的时间是论文的 " + "、".join(f"{x:.2f}" for x in long) + " 倍；论文说铜不动时应当长 1.15 – 1.20 倍")
    edge = em.blech(em.HOT) / 100
    check(abs(edge - 936) < 1, f"em：线里原来没有应力，电流密度 × 长度的界线是 {edge:.0f} A/cm，论文里是 936")
    for left in em.LEFT:
        um = em.blech(em.HOT, left) / (2 * em.MA)          # 2 MA/cm² 下的界线长度，米
        check(em.crack_time(2 * em.MA, 0.98 * um, em.HOT, left=left) is None and em.crack_time(2 * em.MA, 1.05 * um, em.HOT, left=left) is not None,
              f"em：原有拉应力 {left / 1e6:.1f} MPa，2 MA/cm²：比 {um * 1e6:.2f} µm 短一点的裂不了，长一点的会裂")
    rnd = random.Random(1)
    drawn, want = sorted(min(rnd.lognormvariate(0, 0.5) for _ in range(100)) for _ in range(4000))[400], em.first_fail(0.5, 100, 0.1)
    check(abs(drawn / want - 1) < 0.03, f"em：一百个串在一起，坏掉一成是在 {want:.3f}；抽签 4,000 次得到 {drawn:.3f}")
    check(all(abs(em.slower(1.0, t, 110) ** 0.5 / want - 1) < 0.01 for t, want in ((85, 2.09), (125, 0.67))), "em：换算温度的公式和 GF180 手册的表差不到 1%")


def windows() -> None:
    from report import flow
    with open(HERE / "data" / "rv32_miller.csv") as f:
        p = {r["factor"]: float(r["all_setup_slack_ns"]) for r in csv.DictReader(f) if r["corner"].startswith("max_ss")}
    ws = float(flow()["timing__setup__ws"])
    check(abs(p["1"] - ws) < 0.002 and p["2"] <= p["window"] <= p["1"] <= p["0"], f"sta：邻居不动时最差的余量 {p['1']:.3f} ns，流程自己的报告 {ws:.3f} ns；按窗口算落在乘 1 和乘 2 之间")


def lef() -> None:
    f = HERE.parents[1] / ".tools/librelane/pdk/ciel/sky130/versions/18519922fbe66f4bb44388c662ab9bb1daa19f53/sky130A/libs.ref/sky130_fd_sc_hd/techlef/sky130_fd_sc_hd__nom.tlef"
    if not f.exists():
        print("  --    没有装 LibreLane，tech.py 里的数这次不和技术 LEF 核对")
        return
    bad = tech.tlef_mismatch(f.read_text())
    check(not bad, "tech：电阻、上限、厚度和技术 LEF 逐条一致" if not bad else "tech：" + "；".join(bad))


def planted() -> None:
    """bugs/ 里的每一份，都要被各自的检查拦下来。"""
    check(not coupled("bugs/xtalk_to_ground.sp"), "bugs/xtalk_to_ground.sp 被发现")
    for bug, name in (("star_keeps_current", "star"), ("pair_all_neighbours", "pair"), ("decap_average", "decap")):
        code = f"import judge, pathlib, sys; sys.exit(0 if judge.{name}(pathlib.Path('bugs/{bug}.py').resolve()) else 1)"
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=HERE, capture_output=True, text=True)
        check(r.returncode == 1 and "Traceback" not in r.stderr, f"bugs/{bug}.py 被发现")


if __name__ == "__main__":
    for part in (lef, supply, dynamic, field, coupled, windows, migration, planted):
        part()
    print("FAIL" if failed else "全部一致")
    sys.exit(1 if failed else 0)
