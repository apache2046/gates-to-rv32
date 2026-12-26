#!/usr/bin/env python3
"""这个目录的自我检查。

    python3 -B check.py            全部：和纸笔算的比，配方做得出反相器，十三种错都抓得住，故意改坏的程序都被发现
    python3 -B check.py physics    只查模拟器的物理：原子守恒、扩散、沉积、刻蚀
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from math import exp, pi, sqrt
from pathlib import Path

import faults
import wafer

HERE = Path(__file__).resolve().parent


class Tally:
    def __init__(self):
        self.bad = 0

    def __call__(self, ok, name: str, text: str = "") -> None:
        self.bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'}  {name}{'：' if text else ''}{text}", flush=True)


def spread(column, d: float) -> tuple[float, float]:
    """一列杂质的 (平均高度, 标准差)，nm。"""
    v = [abs(a) for a in column]
    total = sum(v)
    m = sum(a * (z + 0.5) for z, a in enumerate(v)) / total
    return m * d, sqrt(sum(a * (z + 0.5 - m) ** 2 for z, a in enumerate(v)) / total) * d


def physics() -> int:
    say = Tally()
    w = wafer.Wafer(400, 900, 300, background=0.0)
    w.implant("P", 200, 1e13)
    dose = sum(w.fresh[40]) * w.d * 1e-7
    say(abs(dose / 1e13 - 1) < 0.002, "打进 1e13 个磷，硅里数出来", f"{dose:.3e}")
    top, before = 900.0, spread(w.fresh[40], w.d)
    rp, dr = wafer.ranges("P", 200)
    say(abs(top - before[0] - rp) < 2 and abs(before[1] - dr) < 2, "停的深度和散开的宽度等于表里的", f"{top - before[0]:.0f} ± {before[1]:.0f} nm，表里 {rp:.0f} ± {dr:.0f}")
    # 退火以后还是钟形，方差加上 2Dt。D 在这里另算一遍：硼在 1000 °C 的扩散系数
    d1000 = 0.76 * exp(-3.46 / (8.617e-5 * 1273.15))
    w.anneal(1000, 600)
    want = sqrt(dr ** 2 + 2 * d1000 * 600 * 1e14)
    after = spread(w.doped[40], w.d)[1]
    say(abs(after - want) < 1.5, "1000 °C 退火 10 分钟，散开的宽度", f"{after:.1f} nm，纸笔算的是 {want:.1f}")

    w = wafer.Wafer(1200, 800, 600, background=0.0)                   # 挖一条沟，再退火：原子一个不少
    w.deposit(wafer.NIT, 100)
    w.resist([x < 120 for x in range(w.nx)], 300)
    w.etch(100, {wafer.NIT: 1})
    w.etch(320, {wafer.SI: 1})
    w.strip()
    w.wet(100, {wafer.NIT})
    w.implant("As", 20, 1e15)
    a = sum(map(sum, w.fresh))
    w.anneal(1050, 1800)
    b = sum(map(sum, w.doped))
    say(abs(b / a - 1) < 1e-9, "沟旁边退火半小时，原子数退火后 / 退火前", f"{b / a:.6f}")

    w = wafer.Wafer(1000, 100, 600)                                   # 台阶上沉积：平地 100 厚，竖壁 100 厚，外拐角是四分之一个圆
    w.deposit(wafer.POLY, 200)
    w.resist([x < 100 for x in range(w.nx)], 100)
    w.etch(200, {wafer.POLY: 1})
    w.strip()
    w.deposit(wafer.OX, 100)
    side = sum(c[w.z0 + 30] == wafer.OX for c in w.cols) * w.d
    corner = sum(m == wafer.OX for c in w.cols[100:] for m in c[w.z0 + 40:]) * w.d ** 2
    say(side == 100 and abs(corner / (pi * 100 ** 2 / 4) - 1) < 0.08, "沉积 100 nm：竖壁上的厚度、外拐角的面积", f"{side:.0f} nm，{corner:.0f} nm²（四分之一圆是 {pi * 2500:.0f}，差的是按整格数的误差）")
    w.wet(60, {wafer.OX})
    left = sum(c[w.z0 + 30] == wafer.OX for c in w.cols) * w.d
    say(abs(left - 40) <= 5, "药水吃掉 60 nm，竖壁上还剩", f"{left:.0f} nm")

    w = wafer.Wafer(100, 200, 300)                                    # 刻多晶硅，栅氧慢五十倍
    w.grow(3.2)
    w.deposit(wafer.POLY, 180)
    w.etch(200, {wafer.POLY: 1, wafer.SI: 1, wafer.OX: 1 / 50})
    say(w.cols[5].count(wafer.OX) == 1 and w.cols[5].count(wafer.POLY) == 0, "多刻一成，栅氧还在")
    w.etch(500, {wafer.POLY: 1, wafer.SI: 1, wafer.OX: 1 / 50})
    say(w.cols[5].count(wafer.OX) == 0 and w.top(5) < w.z0 - 10, "再刻下去，栅氧穿了，硅上刻出坑", f"深 {(w.z0 - w.top(5)) * w.d:.0f} nm")
    print("FAIL  physics" if say.bad else "PASS  physics")
    return 1 if say.bad else 0


def run(folder: Path, cmd: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", *cmd.split()], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, encoding="utf-8")
    return p.returncode, p.stdout


def everything() -> int:
    say, bad = Tally(), physics()
    for cmd in ("litho1d.py check", "litho2d.py check", "defects.py check", "cell.py check"):
        rc, out = run(HERE, cmd)
        bad += rc != 0
        say(rc == 0, cmd, out.strip().split("\n")[-1])
    rc, out = run(HERE, "recipe.py recipes/inverter.txt")
    say(rc == 0, "照配方做的反相器", out.strip().split("\n")[-1])
    rc, out = run(HERE, "metal.py")
    say(rc == 0 and re.search(r"^met1 .*铝合金$", out, re.M) and re.search(r"^Metal1 .*铝合金$", out, re.M), "met1 是铝；IHP 的文档明说自己用铝，算出来也是铝")
    for name, edit, title, want, rx in faults.listed():
        y, _, _, text = faults.commit(edit)
        say(y == want and not text.split("\n")[-1].startswith("PASS") and re.search(rx, text), f"犯错：{title}", f"Y = {y[0]} {y[1]}")
    order = [w.split()[0] for w in (HERE / "sol/flow.txt").read_text(encoding="utf-8").split("\n") if w.strip() and w[0] != "#"]
    order.insert(order.index("contact"), order.pop(order.index("anneal")))        # 退火挪到填钨以后：模拟器做得出来，批改的时候要提醒
    late = HERE / "build/flow_late.txt"
    late.parent.mkdir(exist_ok=True)
    late.write_text("\n".join(order), encoding="utf-8")
    rc, out = run(HERE, "judge.py flow build/flow_late.txt")
    say(rc == 0 and "钨" in out, "练习 flow：填了钨再退火，批改时有提醒")
    copy = HERE / "build/mutant"
    for line in (HERE / "bugs/mutants.txt").read_text(encoding="utf-8").split("\n"):
        if not line.strip() or line.startswith("#"):
            continue
        name, old, new, cmd, title = (p.strip() for p in line.split("||"))
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns("build", "ex", "sol", "*.png"))
        src = (copy / name).read_text(encoding="utf-8")
        if src.count(old) != 1:
            say(False, f"改坏程序：{title}", f"{name} 里“{old}”出现了 {src.count(old)} 次")
            continue
        (copy / name).write_text(src.replace(old, new), encoding="utf-8")
        rc, out = run(copy, cmd)
        say(rc != 0 and "Traceback" not in out, f"改坏程序：{title}", f"{cmd} 说 {out.strip().split(chr(10))[-1]}")
    shutil.rmtree(copy, ignore_errors=True)
    return 1 if bad or say.bad else 0


if __name__ == "__main__":
    sys.exit(physics() if sys.argv[1:] == ["physics"] else everything())
