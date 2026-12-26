#!/usr/bin/env python3
"""批改练习：python3 -B judge.py 练习名 文件。通过时最后一行是 PASS，退出码 0。"""
from __future__ import annotations

import importlib.util
import re
import sys
import zlib
from pathlib import Path

import defects
import faults
import litho1d
import picture
import probe
import recipe
from wafer import POLY

HERE = Path(__file__).resolve().parent


class Wrong(Exception):
    """答案不对，附上原因。"""


def words(path: Path) -> list[list[str]]:
    return [w for w in (t.split("#")[0].split() for t in path.read_text(encoding="utf-8").split("\n")) if w]


def module(path: Path):
    spec = importlib.util.spec_from_file_location("answer", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build_and_test(r) -> None:
    w = r.run()
    lines = probe.report(w, r)
    print("\n".join(r.notes + lines))
    if not lines[-1].startswith("PASS"):
        raise Wrong("做出来的反相器不合格，原因见上面")


def flow(path: Path) -> None:
    want, r = [w[0] for w in words(path)], recipe.load(faults.BASE)
    have = [s.ident for s in r.steps]
    if sorted(want) != sorted(have):
        odd = [f"少了 {i}" for i in have if i not in want] + [f"不认得 {i}" for i in want if i not in have] + [f"{i} 写了几次" for i in sorted(set(want)) if want.count(i) > 1]
        raise Wrong("，".join(odd))
    r.steps = [r.steps[r.index(i)] for i in want]
    build_and_test(r)
    if want.index("anneal") > want.index("contact"):
        print("能用，是因为模拟器只知道铝怕热。真的工厂里，孔里填了钨就不能再烤到 1000 °C，anneal 要排在 contact 前面")


def repair(path: Path) -> None:
    build_and_test(recipe.load(path))


def pixels(png: bytes) -> bytes:
    """PNG 里的像素，不管压缩成什么样。"""
    out, i = b"", 8
    while i < len(png):
        n = int.from_bytes(png[i:i + 4], "big")
        if png[i + 4:i + 8] == b"IDAT":
            out += png[i + 8:i + 8 + n]
        i += 12 + n
    return zlib.decompress(out)


def which(path: Path) -> None:
    edits, bad = {n: e for n, e, *_ in faults.listed()}, []
    said = {w[0]: w[1] for w in words(path) if len(w) > 1}
    for k in "ABCDE":
        name = said.get(k, "?")
        if name not in edits:
            print(f"{k}  {name}：bugs/faults.txt 里没有这个名字" if name != "?" else f"{k}  还没有填")
            bad.append(k)
            continue
        ours = pixels(picture.png(recipe.load(faults.BASE, edits[name]).run(), -500, 1500))
        differ = sum(a != b for a, b in zip(ours, pixels((HERE / f"ex/which_{k}.png").read_bytes())))
        print(f"{k}  照 {name} 做一片，和图上" + ("一样" if differ < 100 else f"差 {differ} 格"))
        bad += [k] if differ >= 100 else []
    if bad:
        raise Wrong("不对的是 " + " ".join(bad))


def bias(path: Path) -> None:
    answer = module(path).mask_width
    lam, na, src = litho1d.LIGHT["KrF"], 0.70, litho1d.source("circle", sigma=0.5)
    level, bad = litho1d.level_for(150, 360, lam, na, src), 0
    print("想要 nm  周期 nm  掩膜画 nm  印出来 nm  调用次数")
    for target, pitch in ((150, 360), (150, 420), (150, 500), (150, 640), (150, 1500), (180, 700), (120, 520), (100, 200)):
        calls = []

        def print_it(w):
            calls.append(w)
            return litho1d.printed(min(max(w, 1), pitch - 1), pitch, lam, na, src, level)
        w = answer(target, pitch, print_it)
        got = None if w is None else litho1d.printed(min(max(w, 1), pitch - 1), pitch, lam, na, src, level)
        possible = pitch > 300                                        # 周期 200 nm 收不到第 1 级，怎样画都印不出来
        ok = (got is not None and abs(got - target) <= 1 if possible else w is None) and len(calls) <= 60
        bad += not ok
        print(f"{target:6d}  {pitch:7d}  {'印不出' if w is None else f'{w:9.1f}'}  {'-' if got is None else f'{got:9.1f}'}  {len(calls):6d}{'' if ok else '   ← 不对'}")
    if bad:
        raise Wrong(f"{bad} 条线不对")


def harvest(path: Path) -> None:
    answer = module(path).sellable

    def truth(spots):
        return not any(y >= 16 for _, y in spots) and len({(x // 5, y // 8) for x, y in spots}) <= 1
    for spots, why in (([], "一个缺陷也没有"), ([(1, 1)], "坏了一个核"), ([(1, 1), (2, 3), (4, 7)], "三个缺陷都在同一个核里"), ([(1, 1), (6, 1)], "坏了左右相邻的两个核"),
                       ([(1, 1), (1, 9)], "坏了上下相邻的两个核"), ([(3, 17)], "公用部分坏了"), ([(1, 1), (3, 17)], "公用部分和一个核都坏了")):
        if bool(answer(list(spots))) != truth(spots):
            raise Wrong(f"{why}，应当{'能' if truth(spots) else '不能'}卖，缺陷在 {spots}")
    total = whole = sold = 0
    for w in defects.wafers(defects.CLUMPS, 31):
        spots: dict = {c: [] for c in defects.dies(20)}
        for x, y in w:
            c = (int(x // 20), int(y // 20))
            if c in spots:
                spots[c].append((x - 20 * c[0], y - 20 * c[1]))
        for s in spots.values():
            total, whole, sold = total + 1, whole + (not s), sold + truth(s)
            if bool(answer(list(s))) != truth(s):
                raise Wrong(f"这一颗判断错了：{s}")
    print(f"25 片，{total} 颗：完好的 {whole} 颗（{100 * whole / total:.0f}%），能卖的 {sold} 颗（{100 * sold / total:.0f}%）")


def sadp(path: Path) -> None:
    given, r = recipe.load(HERE / "ex/sadp.txt"), recipe.load(path)
    if r.width != given.width or r.masks != given.masks:
        raise Wrong("开头的 wafer 和 mask 两行不要改")
    if sum(a[0] == "resist" for s in r.steps for _, a in s.acts) > 1:
        raise Wrong("只许曝光一次，resist 只能出现一次")
    w = r.run()
    print(picture.text(w))
    for nm in (15, 60):                                               # 线脚和线腰各看一刀
        row = "".join("#" if c[w.z0 + w.k(nm)] == POLY else " " for c in w.cols)
        lines = [(m.start() * w.d, m.end() * w.d) for m in re.finditer("#+", row)]
        wide = [b - a for a, b in lines]
        gap = [c - a for (a, _), (c, _) in zip(lines, lines[1:])]
        print(f"硅面以上 {nm} nm：{len(lines)} 根线，宽 {' '.join(f'{v:.0f}' for v in wide) or '-'}；周期 {' '.join(f'{v:.0f}' for v in gap) or '-'}")
        if len(lines) != 8 or any(abs(v - 50) > 10 for v in wide) or any(abs(v - 200) > 10 for v in gap):
            raise Wrong("要 8 根线，每根宽 50 ± 10，周期 200 ± 10")


def main() -> int:
    name, path = sys.argv[1], Path(sys.argv[2])
    try:
        {"flow": flow, "which": which, "bias": bias, "repair": repair, "harvest": harvest, "sadp": sadp}[name](path)
    except Wrong as e:
        print(f"FAIL  {name}：{e}")
        return 1
    except recipe.RecipeError as e:
        print(f"FAIL  {name}：配方有错，{e}")
        return 1
    print(f"PASS  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
