"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-名字 用的就是它。

每一项先打印算出来的数，再说合不合格；全部合格，最后一行是 PASS。
"""
import importlib.util
import math
import sys

import decap
import field
import line
import plane
import sck
from show import HERE, rows

E24 = {0, 10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91, 100}
ok = True


def verdict(good, text):
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def load(name, folder):
    """把练习的 .py 当模块读进来。"""
    spec = importlib.util.spec_from_file_location(name, HERE / folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def term(folder):
    ohms = load("term", folder).OHMS
    for d in rows("drivers.csv"):
        r = ohms[d["name"]]
        a, b = line.line(sck.Z0, 50 * sck.PS * 1e-12)
        nodes = {"U1": [a, line.Source(line.ramp(sck.V, d["edge"] * 1e-9), d["r"] + r)],
                 "存储器": [b, line.Cap(12e-12)]}
        ts, v = line.run(nodes, 12e-9)
        over, slow = max(v["存储器"]) - sck.V, sck.edge(ts, v["存储器"]) * 1e9
        good = r in E24 and over <= 0.30 and slow <= 1.5
        verdict(good, f"{d['label']}，{r:g} Ω：冲过头 {over:+.2f} V，边沿 {slow:.2f} ns"
                + ("" if r in E24 else "（这个阻值不在表里）"))


def fifty(folder):
    width = load("fifty", folder).width
    for z0, h, er in ((50, 0.0994, 4.1), (50, 1.5, 4.5), (75, 0.2104, 4.4), (40, 0.2104, 4.4)):
        w = width(z0, h, 0.035, er)
        got = field.one(w, h, 0.035, er)[0] if w and w > 0 else float("nan")
        verdict(abs(got - z0) <= 0.3, f"离平面 {h:g} mm，εr {er:g}，要 {z0} Ω：你说 {w:.3f} mm，算出来 {got:.1f} Ω")


def caps(folder):
    mine = load("caps", folder)
    parts = [(n, name, link) for group, link in ((mine.NEAR, decap.NEAR), (mine.FAR, decap.FAR))
             for n, name in group]
    near, total = sum(n for n, _ in mine.NEAR), sum(n for n, _, _ in parts)
    verdict(near <= 4 and total <= 8, f"紧挨着 {near} 只，一共 {total} 只")
    z, f = decap.top(parts)
    verdict(z <= 0.20, f"1 – 100 MHz 里阻抗最高 {z:.3f} Ω，在 {f / 1e6:.0f} MHz")


def slots(folder):
    text = (HERE / folder / "slots.txt").read_text(encoding="utf-8").splitlines()
    chart = [r for r in text if r and not r.startswith("//")]
    first = ({(15, i) for i in range(10, 30)} | {(j, 20) for j in range(1, 9)}
             | {(21, i) for i in range(28, 38)} | {(j, 31) for j in range(6, 10)})
    mark = {c: {(j, i) for j, r in enumerate(chart) for i, x in enumerate(r) if x == c} for c in "x+"}
    same = len(chart) == 30 and {len(r) for r in chart} == {40} and mark["x"] | mark["+"] == first
    verdict(same and len(mark["+"]) <= 2, f"补了 {len(mark['+'])} 格铜" + ("" if same else "；别的字符也变了"))
    boards = [plane.Plane(40, 30, 0.2104e-3, copper=15.2e-6, slot=s) for s in ((), mark["x"])]
    for name, path in (("A", [(6, 4), (6, 26)]), ("B", [(14, 4), (14, 26)]), ("C", [(24, 8), (38, 8)])):
        good, real = (b.solve(path, plane.INF).henry() for b in boards)
        verdict((real - good) * 1e9 <= 0.60, f"走线 {name}：回路电感多出 {(real - good) * 1e9:.2f} nH")


def acterm(folder):
    make = load("acterm", folder).AcTerm
    # 没有线，一只 20 Ω 的电压源接上它：有精确解，电流按 exp(−t / τ) 落到 0
    r, c, rs, v = 76.0, 100e-12, 20.0, 3.3
    ts, got = line.run({"n": [line.Source(v, rs), make(r, c)]}, 20e-9)
    off = max(abs(x - (v - v * rs / (r + rs) * math.exp(-t / ((r + rs) * c))))
              for t, x in zip(ts[1:], got["n"][1:]))
    verdict(off < 5e-3, f"单独接在 20 Ω 的电源上，和精确解最多差 {off * 1e3:.1f} mV")
    a, b = line.line(76.0, 570e-12)
    ts, got = line.run({"near": [a, line.Source(line.ramp(v, 0.32e-9), rs)], "far": [b, make(r, c)]}, 60e-9)
    top, end = max(got["far"]), got["far"][-1]
    verdict(top < v + 0.05, f"接在 100 mm 的线尾，最高 {top:.2f} V")
    verdict(abs(end - v) < 0.02, f"等它停下来，{end:.2f} V，电源供的直流是 {(v - got['near'][-1]) / rs * 1e3:.1f} mA")


if __name__ == "__main__":
    name, folder = sys.argv[1:3]
    {"term": term, "fifty": fifty, "caps": caps, "slots": slots, "acterm": acterm}[name](folder)
    print(f"PASS  练习 {name}" if ok else f"FAIL  练习 {name}：看上面写着“不对”的行")
    sys.exit(0 if ok else 1)
