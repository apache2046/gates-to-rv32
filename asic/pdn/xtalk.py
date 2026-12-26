#!/usr/bin/env python3
"""串扰：两根并排的线，用 ngspice 量毛刺和延迟的变化。网表是 xtalk.sp，这里只换它的 .param。

    python3 xtalk.py cases              邻居不动、同向、反向，延迟各是多少；自己不动时被推出多高的毛刺（make xtalk）
    python3 xtalk.py length             线多长才要紧（make length）
    python3 xtalk.py align              邻居早一点或者晚一点动，影响有多大；相当于耦合电容乘以几（make align）
    python3 xtalk.py fix                六种对策，各能救回多少（make fix）
    python3 xtalk.py one len=800 kv=4 skew=50e-12        自己改几个参数，跑反向的那种情形

延迟都从 v 的输入（1.8 V 降到一半）量到末端反相器的输出。
"""
from __future__ import annotations

import csv
import sys
from functools import lru_cache
from pathlib import Path

import cap2d
from ng import cross, many, run, text
from tech import pad

HERE = Path(__file__).resolve().parent
QUIET, SAME, OPPOSITE = dict(a0=0, a1=0), dict(a0=1.8, a1=0), dict(a0=0, a1=1.8)      # a 的输入；v 的输出总是上升
HOLD_HIGH = dict(v0=0, v1=0, a0=0, a1=1.8)                 # v 停在 1.8 V，a 下降
HOLD_LOW = dict(v0=1.8, v1=1.8, a0=1.8, a1=0)              # v 停在 0 V，a 上升
SKEWS = [k * 25e-12 for k in range(-8, 25)]


@lru_cache(None)
def table() -> dict[str, list[tuple[float, float, float]]]:
    out: dict = {}
    with open(HERE / "data" / "wirecap.csv") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["layer"], []).append((float(r["space_um"]), float(r["rcx_couple_fF"]), float(r["rcx_rest_fF"])))
    return out


def per_um(layer: str, gap: float) -> tuple[float, float]:
    """线距是 gap 时，每微米对这个邻居的电容、对其余一切的电容（一边）。在提取表的两行之间按直线取。"""
    t = table()[layer]
    for (a, u, x), (b, v, y) in zip(t, t[1:]):
        if a <= gap <= b:
            k = (gap - a) / (b - a)
            return u + (v - u) * k, x + (y - x) * k
    return t[-1][1:] if gap > t[-1][0] else t[0][1:]


def delay(p: dict, deck=None) -> float | None:
    """皮秒。deck 是改写网表的函数（插缓冲时用）。"""
    r = run("xtalk.sp", p) if deck is None else deck(p)
    t, _, _, vi, _, vo = r.wave
    a, b = cross(t, vi, 0.9), cross(t, vo, 0.9)
    return (b - a) * 1e12 if a and b else None


def worst(p: dict, deck=None) -> tuple[float, float]:
    """反向的邻居在哪个时刻动最糟：(延迟, 错开多少秒)。"""
    d = many(lambda s: delay({**p, **OPPOSITE, "skew": s}, deck), SKEWS)
    return max(zip(d, SKEWS))


def cmd_cases() -> int:
    d = {n: delay(c) for n, c in (("quiet", QUIET), ("same", SAME), ("opposite", OPPOSITE))}
    print("v 上升，500 微米，邻居和它同时动：")
    for n, zh in (("quiet", "邻居不动"), ("same", "邻居也上升"), ("opposite", "邻居下降")):
        print(f"  {zh}{'　' * (6 - len(zh))} {d[n]:6.1f} ps   {(d[n] / d['quiet'] - 1) * 100:+4.0f}%")
    lo, hi = run("xtalk.sp", HOLD_LOW).meas["vmax"], run("xtalk.sp", HOLD_HIGH).meas["vmin"]
    print("v 自己不动：")
    print(f"  v 停在 0 V，邻居上升      末端冲到 {lo:.3f} V")
    print(f"  v 停在 1.8 V，邻居下降    末端掉到 {hi:.3f} V（掉了 {1.8 - hi:.3f} V）")
    return 0


def cmd_length() -> int:
    print("同样的驱动，邻居反向、同时动；最后一列是 v 停在 1.8 V 时被拉低多少")
    print("     线长      邻居不动     邻居反向     多出来            拉低")
    jobs = [(um, p) for um in (50, 100, 200, 500, 1000) for p in (QUIET, OPPOSITE)]
    d = many(lambda j: delay({**j[1], "len": j[0]}), jobs)
    for k, um in enumerate((50, 100, 200, 500, 1000)):
        q, o, low = d[2 * k], d[2 * k + 1], 1.8 - run("xtalk.sp", {**HOLD_HIGH, "len": um}).meas["vmin"]
        print(f"  {um:5d} µm    {q:6.0f} ps    {o:6.0f} ps    {o - q:+5.0f} ps（{(o / q - 1) * 100:+3.0f}%）   {low:.3f} V")
    return 0


def equivalent(target: float, p: dict) -> float:
    """把耦合电容乘 k 接到地上（邻居换成地），延迟和 target 一样时 k 是多少。"""
    cc, cg = 0.0732, 0.0898

    def at(k: float) -> float:
        return delay({**p, **QUIET, "cc": "1e-6f", "cg": f"{cg + k * cc:.5f}f"})
    a, b = 0.0, 6.0
    da, db = at(a), at(b)
    for _ in range(12):
        k = a + (target - da) * (b - a) / (db - da)
        dk = at(k)
        if abs(dk - target) < 0.05:
            break
        if dk < target:
            a, da = k, dk
        else:
            b, db = k, dk
    return k


def cmd_align() -> int:
    quiet = delay(QUIET)
    print(f"邻居不动时 {quiet:.1f} ps。邻居反向动，比 v 晚 …：")
    d = many(lambda s: delay({**OPPOSITE, "skew": s}), SKEWS)
    for s, x in zip(SKEWS, d):
        print(f"  {s * 1e12:+5.0f} ps   {x:6.1f} ps   {x - quiet:+6.1f}  {'█' * round(max(0, x - quiet) / 8)}")
    top, at = max(zip(d, SKEWS))
    same = min(many(lambda s: delay({**SAME, "skew": s}), SKEWS))
    print(f"最坏 {top:.1f} ps，邻居晚 {at * 1e12:.0f} ps 动；最好（邻居同向）{same:.1f} ps")
    print(f"耦合电容乘几再接到地，能得到同样的延迟：不动 {equivalent(quiet, {}):.2f}，最坏 {equivalent(top, {}):.2f}，最好 {equivalent(same, {}):.2f}")
    return 0


def buffered(p: dict):
    """第 5 段后面插一个缓冲器（两个反相器），后半根线由它驱动。"""
    from ng import HERE as home
    import re
    t = (home / "xtalk.sp").read_text(encoding="utf-8").replace("x6 a5 a6 v5 v6 seg", "xb1 v5 vb vdd inv size=2\nxb2 vb vm vdd inv size={kv}\nx6 a5 a6 vm v6 seg")
    for k, v in p.items():
        t = re.sub(rf"^(\.param\b.*?\b{k}=)[^\s;]+", lambda m, v=v: f"{m[1]}{v}", t, count=1, flags=re.M)
    return text(t, "xtalk_buf")


def ways() -> list[tuple[str, dict, object]]:
    """对策：(名字, 改哪些参数, 改写网表的函数)。"""
    cc, near = per_um("met2", 0.32)
    far, other = per_um("met2", 0.78)
    f = lambda x: f"{x:.5f}f"                                                          # noqa: E731
    open_, _ = cap2d.Section(cap2d.row("met2", 0.14, [0.78], ["a", "b"])).solve("a")
    shut, _ = cap2d.Section(cap2d.row("met2", 0.14, [0.32, 0.32], ["a", "g", "b"])).solve("a")
    cg = 0.0898
    top, topg = per_um("met4", 0.62)
    return [("原样：相邻的两条轨道", {}, None),
            ("隔开一条轨道", dict(cc=f(far), cg=f(cg + other - near)), None),
            ("隔开的那条放一根地线", dict(cc=f(far * shut["b"] / open_["b"]), cg=f(cg + other - near + (shut["a"] - shut["b"]) - (open_["a"] - open_["b"]))), None),
            ("v 的驱动加大到 4 倍", dict(kv=8), None),
            ("中间插一个缓冲器", {}, buffered),
            ("两根都换到第 4 层", dict(r=0.157, cc=f(top), cg=f(cg + topg - near)), None),
            ("a 的驱动减小到 1/4", dict(ka=2), None)]


def cmd_fix() -> int:
    print("  布法                       邻居不动      最坏      多出来     v 停在 1.8 V 时掉多少")
    for zh, p, deck in ways():
        q = delay({**p, **QUIET}, deck)
        w, _ = worst(p, deck)
        r = run("xtalk.sp", {**p, **HOLD_HIGH}) if deck is None else deck({**p, **HOLD_HIGH})
        print(f"  {pad(zh, 24)} {q:6.0f} ps   {w:6.0f} ps   {w - q:+6.0f} ps      {1.8 - r.meas['vmin']:.3f} V")
    return 0


def cmd_one(args: list[str]) -> int:
    p = dict(a.split("=", 1) for a in args)
    q, o = delay({**p, **QUIET}), delay({**OPPOSITE, **p})
    print(f"{' '.join(args)}：邻居不动 {q:.1f} ps，邻居反向 {o:.1f} ps")
    return 0


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "cases"
    sys.exit(cmd_one(sys.argv[2:]) if what == "one" else {"cases": cmd_cases, "length": cmd_length, "align": cmd_align, "fix": cmd_fix}[what]())
