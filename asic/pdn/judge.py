#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录。make ex-NAME 用的就是它；目录是 ex 或者 sol。"""
from __future__ import annotations

import csv
import importlib.util
import math
import random
import re
import sys
from pathlib import Path

import tech
from em import slower
from grid import PART, Grid, crowded
from mesh import Mesh
from pulse import VDD, droop, load

HERE = Path(__file__).resolve().parent


def say(ok: bool, text: str) -> bool:
    print(("  ok    " if ok else "  不对  ") + text)
    return ok


def module(path: Path):
    spec = importlib.util.spec_from_file_location("answer", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── pads：四个电源入口放在哪里 ─────────────────────────
HOT = (0.72, 0.72, 1.0, 1.0, 2e-3)                         # 右上角多一块电路：左、下、右、上（占 core 的几成），一共多取 2 mA
LIMIT_MV, MOST = 6.5, 4


def hot_grid(entries: list[tuple[float, float]]):
    g = Grid("VPWR")
    m = g.build(entries)
    x0, y0, x1, y1 = g.core
    a, b, c, d = x0 + HOT[0] * (x1 - x0), y0 + HOT[1] * (y1 - y0), x0 + HOT[2] * (x1 - x0), y0 + HOT[3] * (y1 - y0)
    spots = [k for k in m.g if k[0] == "m1" and a <= k[2] <= c and b <= k[1] <= d]
    for k in spots:
        m.pull(k, HOT[4] / len(spots))
    return g, m, m.solve()


def pads(path: Path) -> bool:
    lines = [t.split("#")[0].strip() for t in path.read_text(encoding="utf-8").splitlines()]
    entries = [tuple(float(x) for x in t.split(",")) for t in lines if t]
    if not say(1 <= len(entries) <= MOST and all(len(p) == 2 and 0 <= p[0] <= 1 and 0 <= p[1] <= 1 for p in entries), f"{len(entries)} 个入口（最多 {MOST} 个，位置都在 0 到 1 之间）"):
        return False
    g, m, v = hot_grid(entries)
    k = min((k for k in v if k[0] == "m1"), key=v.__getitem__)
    low = (VDD - v[k]) * 1e3
    name, (use, ma, lim, at) = max(crowded(g, m, v).items(), key=lambda kv: kv[1][0])
    ok = say(low <= LIMIT_MV, f"最远的单元低 {low:.2f} mV，在（{k[2]:.0f}, {k[1]:.0f}）；上限 {LIMIT_MV} mV")
    return say(use <= 1, f"最挤的是 {PART[name]}，在（{at[0]:.0f}, {at[1]:.0f}），用掉上限的 {use * 100:.0f}%") and ok


# ───────────────────────── width：线宽和通孔个数 ─────────────────────────
def width_answers() -> dict[str, tuple[float, str]]:
    """{名字: (至少要多少, 怎么算的)}。"""
    hot = slower(1.0, 110, 90) ** 0.5                      # 寿命和 90 °C 时一样，按 n = 2，上限电流要乘上这个
    return {"rail": (0.9 / tech.I_WIRE["met1"], "0.9 ÷ 2.8"),
            "strap": (21 / tech.I_WIRE["met5"], "21 ÷ 10.17"),
            "cuts": (math.ceil(9 / tech.I_VIA["via4"]), "9 ÷ 2.49，进位"),
            "hot": (6 / (tech.I_WIRE["met4"] * hot), f"6 ÷（6.8 × {hot:.3f}）"),
            "long": (6 / (tech.I_WIRE["met4"] / 2), "按 n = 2，寿命 4 倍，电流上限减半：6 ÷ 3.4")}


def width(path: Path) -> bool:
    text, ok = path.read_text(encoding="utf-8"), True
    for k, (need, how) in width_answers().items():
        m = re.search(rf"^{k}\s*=\s*([\d.]+)", text, re.M)
        if not m:
            ok = say(False, f"{k:<6} 还没有填")
            continue
        got = float(m[1])
        if got < need - 1e-9:
            ok = say(False, f"{k:<6} {got:g} 太小，电流超过上限")
        elif got > need * 1.03 + 0.005:
            ok = say(False, f"{k:<6} {got:g} 太大，白白多占地方")
        else:
            say(True, f"{k:<6} {got:g}（至少 {need:.3f}：{how}）")
    return ok


# ───────────────────────── decap：去耦电容要多大 ─────────────────────────
def one_pulse(charge: float, wide: float, period: float) -> list[float]:
    """每个周期一个三角形的电流脉冲。"""
    n, w = round(period / 20e-12), round(wide / 20e-12)
    top = 2 * charge / wide
    return [top * (1 - abs(k - w / 2) / (w / 2)) if k <= w else 0.0 for k in range(n)]


CASES = [("本章的处理器，2 对引脚，最多低 90 mV", lambda: load(), 2, 0.090),
         ("电流大三倍的芯片，6 对引脚，最多低 120 mV", lambda: [3 * x for x in load()], 6, 0.120),
         ("每 5 ns 一个 0.4 ns 宽的脉冲，搬 200 pC，4 对引脚，最多低 100 mV", lambda: one_pulse(200e-12, 0.4e-9, 5e-9), 4, 0.100)]


def decap(path: Path) -> bool:
    need, ok = module(path).need, True
    for zh, wave, pins, limit in CASES:
        w = wave()
        c = need(w, pins, limit)
        if not isinstance(c, (int, float)) or not 1e-13 < c < 1e-7:
            ok = say(False, f"{zh}：返回了 {c!r}，要的是电容，单位法")
            continue
        low, less = VDD - min(droop(c, pins, w)), VDD - min(droop(c * 0.97, pins, w))
        good = low <= limit * 1.0005 and less > limit
        ok &= say(good, f"{zh}：{c * 1e12:.0f} pF，掉 {low * 1e3:.1f} mV" + ("" if good else "，超过了" if low > limit * 1.0005 else "，还可以再小 3% 以上"))
    return ok


# ───────────────────────── pair：哪几根线会让时序变红 ─────────────────────────
def pair_rows() -> list[dict]:
    with open(HERE / "data" / "rv32_pairs.csv") as f:
        return [{k: (v if k in ("victim", "neighbour") else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


def broken(rows: list[dict], tighter: float) -> list[tuple[str, str, float]]:
    """标准答案：时钟周期收紧 tighter 纳秒之后，算上反向的邻居会变红的线。"""
    late: dict[str, float] = {}
    most: dict[str, tuple[float, str]] = {}
    slack: dict[str, float] = {}
    for r in rows:
        v = r["victim"]
        slack[v] = r["slack_ns"] - tighter
        if r["victim_from_ns"] <= r["neighbour_to_ns"] and r["neighbour_from_ns"] <= r["victim_to_ns"]:
            x = r["couple_fF"] * r["ps_per_fF"] / 1000
            late[v] = late.get(v, 0.0) + x
            most[v] = max(most.get(v, (0.0, "")), (x, r["neighbour"]))
    out = [(v, most[v][1], slack[v] - x) for v, x in late.items() if slack[v] >= 0 > slack[v] - x]
    return sorted(out, key=lambda t: (t[2], t[0]))


def shuffled(seed: int) -> list[dict]:
    """同样的格式，换一批数：防止只对着一份数据写。"""
    rnd, rows = random.Random(seed), []
    for v in range(12):
        a = rnd.uniform(1, 9)
        b, s, slope = a + rnd.uniform(0.2, 4), rnd.uniform(0.2, 0.6), rnd.choice((2.5, 5.65, 10.52, 20.66))
        for n in range(rnd.randint(1, 4)):
            c = rnd.uniform(0, 14)
            rows.append(dict(victim=f"n{v}", neighbour=f"m{v}_{n}", couple_fF=round(rnd.uniform(1.5, 20), 2), ps_per_fF=slope, victim_from_ns=a, victim_to_ns=b,
                             neighbour_from_ns=c, neighbour_to_ns=c + rnd.uniform(0.1, 3), slack_ns=s))
    rnd.shuffle(rows)
    return rows


def pair(path: Path) -> bool:
    fn, ok = module(path).broken, True
    for zh, rows, tighter in (("处理器，周期收到 19.08 ns", pair_rows(), 0.92), ("处理器，周期收到 18.25 ns", pair_rows(), 1.75), ("另一批线", shuffled(8), 0.15), ("再换一批线", shuffled(21), 0.2)):
        want, got = broken(rows, tighter), fn([dict(r) for r in rows], tighter)
        try:
            good = [(a, b) for a, b, _ in got] == [(a, b) for a, b, _ in want] and all(abs(x[2] - y[2]) < 5e-4 for x, y in zip(got, want))
        except (TypeError, ValueError):
            good = False
        ok &= say(good, f"{zh}：{len(want)} 根线变红" + ("，最糟的是 {}（旁边是 {}），余量 {:.3f} ns".format(*want[0]) if good and want else "" if good else f"，你找出来 {len(got) if isinstance(got, list) else '不是列表'}"))
    return ok


# ───────────────────────── star：求解器最要紧的一步 ─────────────────────────
def star(path: Path) -> bool:
    remove, rnd, ok = module(path).remove, random.Random(5), True
    for size in (3, 6, 12, 40):
        m = Mesh()
        m.pin(0, 1.8)
        for k in range(1, size):                           # 先连成一棵树，再随机加几条边
            m.res(k, rnd.randrange(k), rnd.uniform(0.1, 5))
            m.pull(k, rnd.uniform(0, 0.02))
        for _ in range(size):
            a, b = rnd.randrange(size), rnd.randrange(size)
            if a != b:
                m.res(a, b, rnd.uniform(0.1, 5))
        want = m.solve()
        g, pull = {k: dict(r) for k, r in m.g.items()}, {k: m.i.get(k, 0.0) for k in m.g}
        order = [k for k in g if k != 0]
        rnd.shuffle(order)
        keep = rnd.sample(order, min(2, len(order) - 1))   # 留两个节点不拿掉，它们的电压应当不变
        for k in order:
            if k not in keep:
                remove(g, pull, k)
        if set(g) != {0, *keep}:
            ok = say(False, f"{size:3d} 个节点的随机电路：应当只剩 {len(keep) + 1} 个节点，现在还有 {len(g)} 个")
            continue
        left = Mesh()
        left.pin(0, 1.8)
        try:
            for a in g:
                left.pull(a, pull[a])
                for b, s in g[a].items():
                    if a < b:
                        if abs(g[b][a] - s) > 1e-12 * abs(s):
                            raise KeyError("两个方向的电导不一样")
                        left.res(a, b, 1 / s)
            err = max(abs(left.solve()[k] - want[k]) for k in keep)
            good, why = err < 1e-9, f"拿到只剩 {len(keep) + 1} 个节点，它们的电压和原来最多差 {err:.1e} V"
        except (KeyError, ValueError, ZeroDivisionError) as e:
            good, why = False, f"拿掉节点之后的电路是坏的：{e}"
        ok &= say(good, f"{size:3d} 个节点的随机电路：{why}")
    return ok


def main(argv: list[str]) -> int:
    name, folder = argv[0], HERE / argv[1]
    path = next((p for p in folder.glob(f"{name}.*") if p.suffix in (".txt", ".py")), None)
    if path is None:
        print(f"FAIL  {name}：{folder.name}/ 里没有 {name} 的文件")
        return 1
    ok = {"pads": pads, "width": width, "decap": decap, "pair": pair, "star": star}[name](path)
    print(f"{'PASS' if ok else 'FAIL'}  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
