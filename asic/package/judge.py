#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项先打印算出来的数，再说合不合格；全部合格，最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import math
import re
import sys

import bond
import coil
import qfn
import shapes
from shapes import HERE, PACKAGES, QFN48

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def words(folder: str, name: str) -> list[str]:
    """练习文件里去掉注释以后的字。"""
    text = (HERE / folder / name).read_text(encoding="utf-8")
    return " ".join(t.split("#")[0] for t in text.splitlines()).split()


def module(folder: str, name: str):
    spec = importlib.util.spec_from_file_location(f"{folder}_{name}", HERE / folder / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def diagram(folder: str) -> None:
    pkg = PACKAGES["QFN-32"]
    want = {p.pad: p for p in bond.plan(bond.ring(pkg, 1.4, 0.09), pkg).wires}
    dia = bond.load(HERE / folder / "diagram.csv")
    same = dia.pkg is pkg and dia.die == (1.4, 1.4) and abs(dia.d - shapes.WIRE) < 1e-6 and [p.pad for p in dia.wires] == list(want)
    same = same and all(p.net == want[p.pad].net and math.dist((p.x, p.y), (want[p.pad].x, want[p.pad].y)) < 0.001 and abs(p.open - want[p.pad].open) < 0.001 for p in dia.wires)
    verdict(same, "裸片、线径和焊盘都没有动过" if same else "裸片、线径或者焊盘被改动了：只能改 to、tx、ty 这三列")
    r = bond.check(dia)
    for rule, text in bond.RULES.items():
        mine = [f.text for f in r.faults if f.rule == rule]
        verdict(not mine, f"{rule}：" + ("；".join(mine[:3]) if mine else text))


def ground(folder: str) -> None:
    try:
        pins = [int(w) for w in words(folder, "ground.txt")]
    except ValueError:
        pins = []
    good = len(set(pins)) == len(pins) == 4 and all(1 <= n <= 48 for n in pins)
    verdict(good, f"挑的是 {'、'.join(map(str, pins))} 脚" if good else "要写四个不同的脚号，1 到 48")
    if not good:
        return

    def path(n: int):
        s, k = divmod(n - 1, 12)
        a, m = (5.5 - k) * 0.122, 1.2 - 0.105
        x, y = ((-m, a), (-a, -m), (m, -a), (a, m))[s]
        return shapes.loop(x, y, *QFN48.lead(n)[:2])
    each = [coil.together([path(n)], plane=None) for n in pins]
    both = coil.together([path(n) for n in pins], plane=None)
    print("  单独一根：" + "、".join(f"{v:.2f}" for v in each) + f" nH；要是互不影响，合起来是 {1 / sum(1 / v for v in each):.2f}")
    verdict(both <= 0.60, f"四根合起来 {both:.2f} nH，不能超过 0.60")


def vias(folder: str) -> None:
    m = re.search(r"vias\s*=\s*(\d+)", " ".join(words(folder, "vias.txt")))
    n = int(m[1]) if m else 0
    side = math.isqrt(n)
    verdict(side * side == n and 1 <= side <= 6, f"{n} 个过孔")
    if not ok:
        return
    out = qfn.many([{**qfn.UP5K, "watt": 1.2, "vias": (k, k), "via": min(1.2, 4.6 / max(1, k - 1))} for k in ((side - 1, side) if side > 1 else (side,))])
    hot = [60 + 1.2 * o["theta"] for o in out]
    verdict(hot[-1] <= 110, f"{n} 个过孔：θJA {out[-1]['theta']:.1f} K/W，结温 {hot[-1]:.0f} °C，不能超过 110")
    if side > 1:
        verdict(hot[0] > 110, f"少一档，{(side - 1) ** 2} 个：结温 {hot[0]:.0f} °C，" + ("不够，所以不能再少" if hot[0] > 110 else "也够，还可以更少"))


def floor(folder: str) -> None:
    f = module(folder, "floor").bakes
    for limit, outs, want in ((168, [100, 60, 30], [3]), (168, [100, 68], []), (168, [100, 68, 1], [3]), (72, [40, 40, 40], [2, 3]), (168, [9, 20, 0, 30], []), (24, [10, 30], None), (48, [20, 20, 20, 20, 20], [3, 5]), (168, [], [])):
        got = f(limit, list(outs))
        verdict(got == want, f"上限 {limit}，开袋 {outs}：应当 {want}" + ("" if got == want else f"，得到 {got}"))


def life(folder: str) -> None:
    m = module(folder, "life")
    close = lambda a, b, e=1e-6: isinstance(a, (int, float)) and abs(a - b) <= e * max(1e-9, abs(b))              # noqa: E731
    got = m.chance(3, 1, 0.5)
    verdict(close(got, 0.5), f"三枚硬币，反面不超过一枚的机会：{got}，应当 0.5")
    for parts, bad, sure in ((231, 0, 0.9), (77, 0, 0.6)):
        got, want = m.worst(parts, bad, sure), 1 - (1 - sure) ** (1 / parts)
        verdict(close(got, want, 1e-4), f"{parts} 颗，坏 0 颗，{100 * sure:.0f}% 的把握：{100 * got:.3f}%，公式是 {100 * want:.3f}%")
    for parts, bad, sure in ((231, 1, 0.9), (231, 3, 0.9)):
        got = m.worst(parts, bad, sure)
        tail = sum(math.comb(parts, k) * got ** k * (1 - got) ** (parts - k) for k in range(bad + 1)) if 0 < got < 1 else 1
        verdict(close(tail, 1 - sure, 1e-3), f"{parts} 颗，坏 {bad} 颗：最多 {100 * got:.2f}%；真是这个比例，坏得这么少的机会是 {100 * tail:.1f}%，应当 {100 * (1 - sure):.0f}%")
    for p, sure, bad, want in ((0.01, 0.9, 0, 230), (0.01, 0.9, 1, 388), (0.001, 0.6, 0, 916)):
        got = m.needed(p, sure, bad)
        verdict(got == want, f"证明坏的不超过 {100 * p:g}%，{100 * sure:.0f}% 的把握，允许坏 {bad} 颗：{got} 颗，应当 {want}")


def main(argv: list[str]) -> int:
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    if not list((HERE / folder).glob(name + ".*")):
        sys.exit(f"没有找到 {folder}/{name}.*")
    {"diagram": diagram, "ground": ground, "vias": vias, "floor": floor, "life": life}[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
