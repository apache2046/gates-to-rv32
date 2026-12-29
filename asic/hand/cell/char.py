"""特征化：用 ngspice 量一个单元的延迟、转换时间、能量、漏电、输入电容和存储约束。自己的单元和库里的用同一把尺子。

    python3 char.py fa_1                     量库里的一个单元，和代工厂的数逐项相比
    python3 char.py hand__rf4                量自己的单元（out/ 里要有版图）
    python3 char.py hand__rf4 --corner ss    换工艺角

量法照 sky130 的 .lib 开头写的约定：延迟从 50% 量到 50%，转换时间从 20% 量到 80%，输入是直线斜坡，斜坡的全长 = 转换时间 ÷ 0.6；
能量按“电源给出的，减去负载的 ½CV²”来记；建立时间是输出多花 10% 时间的那一点。

结果是一个字典，write_lib() 把它写成 Liberty：
    {"cap": {引脚: fF}, "arcs": [{"out", "in", "type", "sense", "rise"|"fall": {"delay", "slew", "energy"}}], "checks": [...], "leak": nW}
"""
from __future__ import annotations

import itertools
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from extract import netlist  # noqa: E402
from sim import CORNER, run  # noqa: E402

SLEWS = [0.02, 0.06, 0.16, 0.45, 1.2]                          # ns
LOADS = [0.5, 2.5, 8.0, 25.0, 80.0]                            # fF
JOBS = int(os.environ.get("JOBS") or 3)
STEP = lambda ramp: min(0.01, ramp / 4)                          # 仿真的最大步长，ns。从 10 ps 减到 2 ps，延迟只差 0.2%，时间要三倍


def many(fn, items) -> list:
    with ThreadPoolExecutor(JOBS) as ex:
        return list(ex.map(fn, items))


class Bench:
    """一个单元接好电源；每个输入一个电压源，每个输出一个电容。"""

    def __init__(self, cell: str, corner: str = "tt"):
        self.cell, self.corner = cell, corner
        self.text, self.ports = netlist(cell)
        self.vdd = CORNER[corner][0]
        self.sub = re.search(r"^\.subckt (\S+)", self.text, re.M)[1]

    def lines(self, drive: dict[str, str], loads: dict[str, str]) -> list[str]:
        """drive：{输入: 电压源的写法}；loads：{输出: 电容的写法}。单元的电源单独一路（vcell），好量它给出的电荷。"""
        rail = {"VPWR": "vc", "VPB": "vc", "VGND": "0", "VNB": "0"}
        o = [self.text, "vcell vc 0 {vdd}", f"x1 {' '.join(rail.get(p, 'n_' + p.lower()) for p in self.ports)} {self.sub}"]
        o += [f"v_{p.lower()} n_{p.lower()} 0 {s}" for p, s in drive.items()]
        o += [f"c_{p.lower()} n_{p.lower()} 0 {c}" for p, c in loads.items()]
        return o


def pwl(vdd: float, start: int, *steps: tuple[float, float, int]) -> str:
    """分段直线的电压源。steps：(50% 的时刻 ns, 全长 ns, 变成 0 还是 1)"""
    pts, lv = [(0.0, start)], start
    for t, ramp, to in steps:
        if to == lv:
            continue
        pts += [(t - ramp / 2, lv), (t + ramp / 2, to)]
        lv = to
    return "pwl(" + " ".join(f"{t:.5f}n {v * vdd:g}" for t, v in pts) + ")"


def edge(b: Bench, name: str, drive, loads: dict[str, float], inp: str, out: str, in_up: bool, out_up: bool, slew: float, t0: float, end: float) -> tuple[float, float, float]:
    """跑一次，量 inp 在 t0 附近的那个沿到 out 的延迟、out 的转换时间（ps）、这段时间里电源给出的能量（fJ）。没有翻就返回 nan。"""
    v = b.vdd
    ramp = slew / 0.6
    lo, hi = (0.2 * v, 0.8 * v) if out_up else (0.8 * v, 0.2 * v)
    d, i, o = "rise" if out_up else "fall", f"v(n_{inp.lower()})", f"v(n_{out.lower()})"
    td = t0 - ramp / 2 - 0.02
    r = run(name, b.lines(drive, {p: f"{c}f" for p, c in loads.items()}), [
        f"tran {STEP(ramp):.4f}n {end:.3f}n",
        f"meas tran a when {i}={v / 2} {'rise' if in_up else 'fall'}=last td={td:.4f}n",
        f"meas tran b when {o}={v / 2} {d}=last td={td:.4f}n",
        f"meas tran c when {o}={lo:.4f} {d}=last td={td:.4f}n", f"meas tran e when {o}={hi:.4f} {d}=last td={td:.4f}n",
        f"meas tran q integ i(vcell) from={td:.4f}n to={end:.4f}n"], b.corner)
    if not {"b", "c", "e", "q"} <= set(r):
        return (float("nan"),) * 3
    return 1e12 * (r["b"] - t0 * 1e-9), 1e12 * (r["e"] - r["c"]), -1e15 * r["q"] * v


# ───────────────────────── 组合电路 ─────────────────────────
def comb(cell: str, func: dict[str, str], inputs: list[str], corner: str = "tt", slews=SLEWS, loads=LOADS) -> dict:
    """func：{输出: Python 表达式}。每个输入到每个输出，其余输入的每一种能让它翻的状态都量，表里留最慢的。"""
    b = Bench(cell, corner)
    outs = list(func)
    val = lambda o, s: eval(func[o], {}, s) & 1
    jobs = []
    for o in outs:
        for p in inputs:
            rest = [q for q in inputs if q != p]
            for bits in itertools.product((0, 1), repeat=len(rest)):
                side = dict(zip(rest, bits))
                if val(o, {**side, p: 0}) != val(o, {**side, p: 1}):
                    jobs.append((o, p, side))

    def one(job):
        o, p, side = job
        v, ctl, rise = b.vdd, [], val(o, {**side, p: 1})                       # 输入升的时候输出升不升
        also = sum(val(q, {**side, p: 0}) != val(q, {**side, p: 1}) for q in outs if q != o)      # 还有几个输出跟着一起翻
        for s in slews:
            for c in loads:
                ramp = s / 0.6
                half = ramp + (0.06 if corner != "ss" else 0.14) * c + (1.0 if corner != "ss" else 2.2)
                t1, t2, end = 0.1 + ramp / 2, 0.1 + ramp / 2 + half, 0.1 + 2 * half
                src = f"[ 0 {v} 0.1n {ramp}n {ramp}n {half - ramp}n 1 ]"
                ctl += [f"alter @v_{p.lower()}[pulse] = {src}", f"alter c_{o.lower()} = {c}f", f"tran {STEP(ramp):.4f}n {end:.4f}n"]
                for k, (t, up) in enumerate(((t1, rise), (t2, not rise))):
                    x, y = (0.2 * v, 0.8 * v) if up else (0.8 * v, 0.2 * v)
                    d = "rise" if up else "fall"
                    n = f"v(n_{o.lower()})"
                    ctl += [f"let b{k} = 1e6", f"let c{k} = 0", f"let e{k} = 1e6", f"meas tran b{k} when {n}={v / 2} {d}=last", f"meas tran c{k} when {n}={x:.4f} {d}=last", f"meas tran e{k} when {n}={y:.4f} {d}=last",
                            f"meas tran q{k} integ i(vcell) from={t - ramp / 2 - 0.02:.4f}n to={t - ramp / 2 - 0.02 + half:.4f}n"]
                ctl += [f'echo "ROW {t1} {t2} $&b0 $&c0 $&e0 $&q0 $&b1 $&c1 $&e1 $&q1"', "destroy all"]
        drive = {p: f"pulse(0 {v} 1n 0.1n 0.1n 1n 1)", **{q: str(x * v) for q, x in side.items()}}
        name = f"{cell}_{corner}_{o}_{p}_{''.join(str(x) for x in side.values())}"
        rows = run(name, b.lines(drive, {q: "1f" if q == o else "2f" for q in outs}), ctl, corner).rows("ROW")
        got = {}
        for k, up in ((0, rise), (1, not rise)):
            tab = {"delay": [], "slew": [], "energy": []}
            for i in range(len(slews)):
                part = rows[i * len(loads):(i + 1) * len(loads)]
                tab["delay"].append([1e12 * r[2 + 4 * k] - 1e3 * r[k] for r in part])
                tab["slew"].append([1e12 * (r[4 + 4 * k] - r[3 + 4 * k]) for r in part])
                # 两个输出一起翻的时候，电源只给了一份能量。算功耗的工具会把每个输出的表各加一遍，所以平分；别的输出那 2 fF 也要扣掉
                tab["energy"].append([(-1e15 * v * r[5 + 4 * k] - 0.5 * (c + 2.0 * also) * v * v) / (1 + also) for r, c in zip(part, loads)])
            got["rise" if up else "fall"] = tab
        return {"out": o, "in": p, "type": "combinational", "sense": "positive_unate" if rise else "negative_unate", "side": side, **got}
    arcs: dict[tuple, dict] = {}
    for a in many(one, jobs):
        key = (a["out"], a["in"], a["sense"])
        side = a.pop("side")
        if key not in arcs:
            arcs[key] = {**a, "sides": [side]}
            continue
        old = arcs[key]
        old["sides"].append(side)
        for e in ("rise", "fall"):
            for i in range(len(slews)):
                for j in range(len(loads)):
                    if a[e]["delay"][i][j] > old[e]["delay"][i][j]:
                        old[e]["delay"][i][j] = a[e]["delay"][i][j]
                    old[e]["slew"][i][j] = max(old[e]["slew"][i][j], a[e]["slew"][i][j])
                    old[e]["energy"][i][j] += a[e]["energy"][i][j]
    for a in arcs.values():                                                   # 能量取各种状态的平均
        for e in ("rise", "fall"):
            a[e]["energy"] = [[x / len(a["sides"]) for x in row] for row in a[e]["energy"]]
    return {"cell": cell, "corner": corner, "slews": slews, "loads": loads, "cap": caps(b, inputs, {q: 0 for q in inputs}, outs), "arcs": list(arcs.values()), "checks": [],
            "leak": leak(b, inputs, outs), "func": func}


def caps(b: Bench, pins: list[str], idle: dict[str, int], outs: list[str]) -> dict[str, float]:
    """输入电容：这只脚从 0 到电源再回来，灌进去的电荷 ÷ 电压。其余输入的几种状态取平均。"""
    v = b.vdd

    def one(p):
        got = []
        for fill in (0, 1):
            drive = {q: str(fill * v) for q in idle if q != p} | {p: pwl(v, 0, (1.0, 0.1, 1), (3.0, 0.1, 0))}
            r = run(f"{b.cell}_{b.corner}_cap_{p}_{fill}", b.lines(drive, {q: "5f" for q in outs}), ["tran 0.005n 4n", f"meas tran u integ i(v_{p.lower()}) from=0.9n to=1.9n", f"meas tran d integ i(v_{p.lower()}) from=2.9n to=3.9n"], b.corner)
            got += [-1e15 * r["u"] / v, 1e15 * r["d"] / v]
        return sum(got) / len(got)
    return dict(zip(pins, many(one, pins)))


def leak(b: Bench, pins: list[str], outs: list[str], n: int = 16) -> float:
    """漏电（nW）：输入的几种状态取平均。gmin 调小，免得量到仿真器自己的电阻。"""
    states = list(itertools.product((0, 1), repeat=len(pins)))
    states = states[:: max(1, len(states) // n)]
    ctl = [f"option gmin=1e-15 abstol=1e-15"]
    for s in states:
        ctl += [f"alter v_{p.lower()} dc = {x * b.vdd}" for p, x in zip(pins, s)] + ["op", 'print i(vcell)', "let p = -i(vcell)", 'echo "LEAK $&p"']
    r = run(f"{b.cell}_{b.corner}_leak", b.lines({p: "0" for p in pins}, {q: "1f" for q in outs}), ctl, b.corner)
    x = [q[0] for q in r.rows("LEAK")]
    return 1e9 * b.vdd * sum(x) / len(x)


if __name__ == "__main__":
    import cells
    a = sys.argv[1:]
    corner = a[a.index("--corner") + 1] if "--corner" in a else "tt"
    m = cells.characterise(a[0], corner)
    print(json.dumps(m, indent=1)[:4000])
