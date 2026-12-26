#!/usr/bin/env python3
"""make check：把这一章的结论各抽查一项，再确认几份故意弄坏的确实会被看出来。

只有 Python 时查得了大半；ngspice、工艺库没有装的那几项会写明“跳过”。
"""
from __future__ import annotations

import csv
import io
import random
import subprocess
import sys
from contextlib import redirect_stdout
from statistics import stdev

import cell
import euv
import field
import nodes
import wire
from ng import HERE, SKY130, program

bad = 0


def expect(good: bool, what: str) -> None:
    global bad
    bad += not good
    print(("ok    " if good else "FAIL  ") + what)


def odd(path) -> list[str]:
    """表里说不通的地方：栅距总比最密的金属宽，鳍比自己高薄，SRAM 位元总是十几个“栅距 × 金属间距”，而且正好两个栅距宽。"""
    out = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            v = {k: float(x) for k, x in r.items() if x and k not in ("process", "device", "source")}
            g, m = v.get("gate_pitch"), v.get("metal_pitch")
            if g and m and g < m:
                out.append(f"{r['process']} 的栅距比金属间距小")
            if "fin_wide" in v and not v["fin_wide"] < v["fin_high"]:
                out.append(f"{r['process']} 的鳍比自己高还厚")
            if g and m and "sram_um2" in v and not 10 < v["sram_um2"] * 1e6 / g / m < 25:
                out.append(f"{r['process']} 的 SRAM 位元等于 {v['sram_um2'] * 1e6 / g / m:.0f} 个栅距 × 金属间距")
            if g and "sram_high" in v and abs(v["sram_um2"] * 1e6 / v["sram_high"] / g / 2 - 1) > 0.03:
                out.append(f"{r['process']} 的 SRAM 位元宽 {v['sram_um2'] * 1e6 / v['sram_high']:.0f}，不是两个栅距 {2 * g:g}")
    return out


def thrown(deep: float, flat: bool = False) -> float:
    """不套公式：真的把杂质原子随机撒下去，撒 3,000 只管子，量阈值的起伏（毫伏）。flat 是故意犯的错：不管落得深浅都算一样。"""
    rng, atoms, got = random.Random(1), field.dopants(deep)[1], []
    for _ in range(3000):
        x, s = rng.expovariate(atoms), 0.0                               # 从表面往下走，走多远碰到下一个，也是随机的
        while x < 1:
            s += 1 if flat else 1 - x
            x += rng.expovariate(atoms)
        got.append(field.one_atom() * s)
    return stdev(got)


def quiet(fn, *a) -> int:
    with redirect_stdout(io.StringIO()):
        return fn(*a)


def judged(name: str, answer: str) -> int:
    """用判题程序检查一份答案，返回它的退出码。"""
    code = f"import judge, pathlib; judge.{name}(pathlib.Path({str(HERE / answer)!r})); raise SystemExit(0 if judge.ok else 1)"
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=HERE, stdout=subprocess.DEVNULL).returncode


def main() -> int:
    expect(not odd(HERE / "data/nodes.csv"), "data/nodes.csv 里没有说不通的数")
    found = odd(HERE / "bugs/nodes.csv")
    expect(len(found) == 4, f"bugs/nodes.csv 里埋的四处错都找到了：{'；'.join(found)}")
    part = {r["process"]: r["sram_array"] * r["sram_um2"] for r in nodes.load() if r["sram_array"]}
    expect(all(abs(part[k] - want) < 0.015 for k, want in (("TSMC N3E", 0.74), ("TSMC N2", 0.80), ("Intel 18A", 0.79))),
           "阵列的密度 × 位元的面积，和报道写的“位元占几成”一致：" + "，".join(f"{k} {v:.0%}" for k, v in part.items()))
    worst = max(abs(cell.density(g, h, n, f) / want - 1) for _, _, g, h, n, f, want in cell.PUBLISHED)
    expect(worst < 0.001, f"四个公布的晶体管密度都能用公式算出来，最多差 {100 * worst:.2f}%")
    expect(all(cell.fins(h, p) == n for _, h, p, n in cell.SEEN), f"{len(cell.SEEN)} 种单元里每只管子几片鳍，规则说的和看到的一样：{[n for *_, n in cell.SEEN]}")

    expect(quiet(field.check) == 0, "电势：六种能用纸笔算的情形都对")
    for field.BUG in (1, 2, 0):                                          # 先弄坏两次，再复原
        field.solve.cache_clear()
        field.share.cache_clear()
        if field.BUG:
            expect(quiet(field.check) == 1, ("", "故意忘掉栅介质和硅的介电常数不同", "故意忘掉平面管里离子的电荷")[field.BUG] + "：看得出来")
    p, f = field.measure("plane", 24), field.measure("fin", 24)
    expect(p[0] > 150 and f[0] < 75, f"24 nm 的沟道：平面管的斜率 {p[0]:.0f} mV，鳍 {f[0]:.0f} mV")

    ours, (_, thick, gate, slope, dibl) = field.measure("fin", field.PAPER[2], field.PAPER[1]), field.PAPER
    expect(slope <= ours[0] < 1.2 * slope and dibl <= ours[1] < 2 * dibl,
           f"真的鳍（厚 {thick:g}、栅长 {gate:g} nm）斜率约 {slope}、DIBL 约 {dibl}，程序算出 {ours[0]:.0f}、{ours[1]:.0f}：偏悲观，还不到两倍")

    want, got, wrong = field.dopants(12)[2], thrown(12), thrown(12, flat=True)
    expect(abs(got / want - 1) < 0.05, f"撒 3,000 次杂质原子，阈值起伏 {got:.1f} mV，公式算的是 {want:.1f}")
    expect(wrong / want > 1.5, f"故意不管原子落得深浅：{wrong:.1f} mV，看得出来")

    a, b = (euv.best(p, 193.0, 1.35) for p in (80, 72))
    expect(a > 0.5 and b < 0.05 and euv.best(36, 13.5, 0.33) > 0.5, "193 nm 印得出 80 nm 的周期，印不出 72；13.5 nm 印得出 36")
    n = euv.photons(30, 13.5) * 169
    expect(3300 < n < 3500 and euv.fewer(1000, 1000) < 0.51, f"30 mJ/cm² 在 13 × 13 nm 上有 {n:,.0f} 个 13.5 nm 的光子")
    expect(quiet(wire.check) == 0, "连线：一小段一小段算出来的，和 0.38 RC 相差不到 2%")

    if program() and SKY130.exists():
        import fin
        m = {**fin.planes(), **fin.fins()}
        a, b = m["SKY130 N 管"], m["ASAP7 N 鳍"]
        expect(a["slope"] > 80 and b["slope"] < 65 and a["dibl"] > b["dibl"], f"斜率：SKY130 {a['slope']:.0f} mV，ASAP7 的鳍 {b['slope']:.0f} mV；DIBL {a['dibl']:.0f} 和 {b['dibl']:.0f} mV/V")
    else:
        print("跳过  没有 ngspice 或 SKY130 的晶体管模型：斜率")
    try:
        import core
        got = [core.synth("alu", k, "area") for k in ("sky130", "asap7")]
    except SystemExit as e:
        got = [None, None]
        expect(False, str(e))
    if all(got):
        r = got[0]["area"] / got[1]["area"]
        expect(40 < r < 80, f"同一个 ALU：SKY130 {got[0]['area']:,.0f} µm²，ASAP7 {got[1]['area']:,.1f} µm²，{r:.0f} 倍")
    else:
        print("跳过  没有装 SKY130 或 ASAP7 的工艺库：综合")

    expect(judged("split", "bugs/split_greedy.py") != 0, "按次序乱放的拆法（bugs/split_greedy.py）会被判题抓住")
    expect(judged("drive", "bugs/drive_round.py") != 0, "把半片鳍算成一片的（bugs/drive_round.py）会被判题抓住")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
