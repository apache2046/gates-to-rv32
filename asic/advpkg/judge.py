#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印算出来的数，再说合不合格；全部合格最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import math
import random
import re
import sys

import bumps
import cost
import reach
import stack
from common import HERE, inputs

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def answers(name: str, folder: str, *keys: str) -> dict:
    """读 名字 = 数 的几行，# 后面是说明。"""
    text = (HERE / folder / f"{name}.txt").read_text(encoding="utf-8")
    got = {k: float(v) for k, v in re.findall(r"^(\w+)\s*=\s*([-\d.]+)", text, re.M)}
    miss = [k for k in keys if k not in got]
    if miss:
        verdict(False, f"没有读到 {'、'.join(miss)}，每行要写成 名字 = 数")
        print(f"FAIL  {name}：文件写得不全")
        sys.exit(1)
    return got


def ex_bumps(folder: str) -> None:
    a = answers("bumps", folder, "open", "pitch_x", "pitch_y", "nx", "ny")
    w, h, seal, nx, ny = 2400.0, 1600.0, 36.4, int(a["nx"]), int(a["ny"])
    if not (0 < nx <= 60 and 0 < ny <= 60):
        return verdict(False, "行数和列数要在 1 到 60 之间")
    pts = [{"x": w / 2 + (i - (nx - 1) / 2) * a["pitch_x"], "y": h / 2 + (j - (ny - 1) / 2) * a["pitch_y"], "open": a["open"], "shape": "圆"} for j in range(ny) for i in range(nx)]
    bad = bumps.check(pts, w, h, seal)
    verdict(not bad, f"{nx} × {ny} 个，违反规则 {len(bad)} 处" + (f"，头一处是{bad[0]}" if bad else ""))
    verdict(len(pts) >= 500, f"一共 {len(pts)} 个，至少要 500")
    best = max((r["open"] for r in bumps.RULE.values() if r["id"] != "ball" and len(bumps.place(r, w, h, seal)) >= 500), default=0)
    verdict(a["open"] == best, f"开孔 {a['open']:g} µm" + ("，是放得下 500 个的里面最粗的" if a["open"] == best else "，不是放得下 500 个的里面最粗的那一档"))


def ex_memory(folder: str) -> None:
    a = answers("memory", folder, "per_side", "layers", "gbit")
    k, n, g, p = int(a["per_side"]), int(a["layers"]), int(a["gbit"]), inputs("stack")
    span = k * 11 + (k - 1) * .5
    verdict(0 < span <= 33, f"每边 {k} 摞，一排长 {span:g} mm，边长 33 mm")
    tall = stack.height(p, "bump", n)
    verdict(n in (4, 8, 12, 16) and tall <= 775, f"{n} 层，高 {tall:.0f} µm，上限 775")
    verdict(g in (24, 32), f"每层 {g} Gbit，只有 24 和 32 两种")
    verdict(2 * k * 2 >= 8, f"一共 {2 * k} 摞，{2 * k * 2} TB/s，至少要 8")
    size = 2 * k * n * g / 8
    verdict(size >= 190, f"一共 {size:g} GB，至少要 190")
    fewer = [(x, y) for x in range(1, k + 1) for y in (4, 8, 12, 16) if (x, y) < (k, n) and 4 * x >= 8 and 2 * x * y * 32 / 8 >= 190 and stack.height(p, "bump", y) <= 775]
    verdict(not fewer, "摞数和层数不能再少了" if not fewer else f"还能更少：每边 {fewer[0][0]} 摞、{fewer[0][1]} 层就够")


def ex_split(folder: str) -> None:
    a = answers("split", folder, "a", "b", "c")
    base = inputs("cost")
    for key, name, change in (("a", "7 nm，300 mm²", {"node": 7, "area": 300}), ("b", "5 nm，800 mm²，硅中介层", {"node": 5, "area": 800, "on": 1}), ("c", "5 nm，600 mm²，缺陷密度 0.2", {"node": 5, "area": 600, "d0": .2})):
        n = int(a[key])
        t = {k: s["total"] for k in range(1, 9) if (s := cost.system({**base, **change}, k))}
        if n not in t:
            verdict(False, f"{key}（{name}）：颗数要在 1 到 8 之间，而且每颗不能超过光罩")
            continue
        best = min(t.values())
        want = min(k for k in t if t[k] <= 1.05 * best)
        near = t[n] / best
        note = "" if n == want else "，太贵了" if near > 1.05 else "，便宜，但是颗数还能少"
        verdict(n == want, f"{key}（{name}）：{n} 颗，花费是最便宜的 {near:.3f} 倍{note}")


def ex_kgd(folder: str) -> None:
    path = HERE / folder / "kgd.py"
    spec = importlib.util.spec_from_file_location("kgd_answer", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rnd = random.Random(1)

    def roll(n, y, cover, y_die, count=40000):
        """不用公式：造一颗，测一颗，凑够 n 颗装一个，数好的封装。"""
        good = 0
        for _ in range(count):
            fine = True
            for _ in range(n):
                while True:
                    die = rnd.random() < y
                    if die or rnd.random() >= cover:                  # 好的放行；坏的有 1 − cover 的机会漏过去
                        break
                fine &= die and rnd.random() < y_die
            good += fine
        return good / count

    for case in ((1, .9, 0.0, 1.0), (4, .8, .99, .99), (8, .6, .9, .99), (8, .9, 1.0, .95), (2, .43, .8, 1.0)):
        got, want = mod.good_packages(*case), roll(*case)
        wide = 5 * math.sqrt(want * (1 - want) / 40000) + 1e-9        # 掷骰子自己的误差，放宽到 5 倍标准差
        verdict(abs(got - want) <= wide, f"n={case[0]}，y={case[1]}，cover={case[2]}，y_die={case[3]}：公式 {got:.3f}，掷骰子 {want:.3f}")


def ex_wire(folder: str) -> None:
    a = answers("wire", folder, "w", "rate")
    if not (.05 <= a["w"] <= 20 and .1 <= a["rate"] <= 200):
        return verdict(False, "w 要在 0.05 到 20 µm 之间，rate 要在 0.1 到 200 Gbit/s 之间")
    p = {**inputs("reach"), "w": a["w"], "t": 2.25 * a["w"], "rate": a["rate"]}
    eye = 2 * reach.peak(p, 3.0) - 1
    verdict(eye >= .4, f"{a['w']:g} µm 宽，{a['rate']:g} Gbit/s，3 mm 远：" + (f"眼图最坏张开 {100 * eye:.0f}%，至少要 40%" if eye > 0 else "眼图闭上了"))
    total = 1000 / (2 * a["w"]) * a["rate"] / 8
    verdict(total >= 1300, f"每毫米 {1000 / (2 * a['w']):.0f} 根，一共 {total:.0f} GB/s，至少要 1300")


def ex_amd(folder: str) -> None:
    d = answers("amd", folder, "d0")["d0"]
    if not 0 < d < 2:
        return verdict(False, "d0 要在 0 到 2 之间")
    p = {**inputs("cost"), "node": 16, "area": 777, "d2d": 852 / 777 - 1, "pk0": 0, "pk1": 0, "sort0": 0, "sort1": 0, "y_die": 1, "y_pkg": 1, "cover": 1}
    ratio = lambda x: cost.system({**p, "d0": x}, 4)["total"] / cost.system({**p, "d0": x}, 1)["total"]          # noqa: E731
    lo, hi = .01, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ratio(mid) > .59 else (lo, mid)
    verdict(abs(d - lo) <= .005, f"缺陷密度 {d:g} 时，四颗的花费是一颗的 {100 * ratio(d):.1f}%，要的是 59%")


def main(argv: list[str]) -> int:
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    if not list((HERE / folder).glob(name + ".*")):
        sys.exit(f"没有找到 {folder}/{name}.*")
    {"bumps": ex_bumps, "memory": ex_memory, "split": ex_split, "kgd": ex_kgd, "wire": ex_wire, "amd": ex_amd}[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
