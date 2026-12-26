#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印看到的，再说对不对；全部对了，最后一行是 PASS。
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import clinic
import copper
import factory
import gerber
import stackup
from bitmap import Bitmap, capsule, circle
from compare import spots
from files import Files

HERE = Path(__file__).resolve().parent
ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def lines(name: str, folder: str) -> list[str]:
    """文本文件去掉 # 后面的注释和空行。"""
    text = (HERE / folder / name).read_text(encoding="utf-8")
    return [t for t in (t.split("#")[0].strip() for t in text.split("\n")) if t]


def load(name: str, folder: str):
    """把读者写的 Python 文件当作一个模块读进来。"""
    spec = importlib.util.spec_from_file_location(name, HERE / folder / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ───────────────────────── 手写一份 Gerber ─────────────────────────
def hand(folder: str) -> None:
    want = Bitmap(12, 8, 50)
    for p in (circle(2, 2, 2.0), [(9, 5), (11, 5), (11, 7), (9, 7)], capsule(2, 2, 2, 6, 0.5), capsule(2, 6, 10, 6, 0.5), [(5, 1), (11, 1), (11, 3), (5, 3)]):
        want.fill(p)
    shapes = gerber.read((HERE / folder / "hand.gbr").read_text(encoding="utf-8"))
    small, got = gerber.paint(shapes, Bitmap(12, 8, 4)), gerber.paint(shapes, want.new())
    print("  你画出来的：\n" + "\n".join("    " + t for t in small.text().split("\n")))
    kinds = [s.kind for s in shapes]
    verdict(kinds.count("flash") == 2, f"盖章 {kinds.count('flash')} 个，要 2 个")
    verdict(kinds.count("draw") == 2, f"画线 {kinds.count('draw')} 笔，要 2 笔")
    verdict(kinds.count("region") == 1, f"填满的区域 {kinds.count('region')} 块，要 1 块")
    less, more = want - got.grow(0.021), got - want.grow(0.021)
    verdict(not less, "该有铜的地方都有" if not less else "这里少了铜：" + "，".join(f"({x:.1f}, {y:.1f})" for x, y in spots(less, 2.0)[:4]) + " 附近")
    verdict(not more, "没有多出来的铜" if not more else "这里多了铜：" + "，".join(f"({x:.1f}, {y:.1f})" for x, y in spots(more, 2.0)[:4]) + " 附近")


# ───────────────────────── 工序的次序 ─────────────────────────
def order(folder: str) -> None:
    todo = factory.read_order(HERE / folder / "order.txt")
    twice = [t for t in factory.STEPS if todo.count(t) != 1]
    verdict(not twice, "十二道工序各做一次" if not twice else "这几道没有做，或者做了不止一次：" + "、".join(twice))
    good, text = factory.report(factory.make(Files(res=100), todo))
    print("  " + text.replace("\n", "\n  "))
    verdict(good, "照这个次序做出来的板" + ("是好的" if good else "不对，见上面两样检查的结果"))


# ───────────────────────── 六块病板 ─────────────────────────
def same(a: factory.Board, b: factory.Board) -> bool:
    """两块板是不是一个样：每一层的图，加上孔壁有没有铜。"""
    pairs = [(p, q) for p, q in zip(factory.everything(a), factory.everything(b))]
    return all(p.rows == q.rows for p, q in pairs) and [h[3] != "光" for h in a.holes] == [h[3] != "光" for h in b.holes]


def clinic_(folder: str) -> None:
    art, said = Files(res=100), {}
    for t in lines("clinic.txt", folder):
        n, *rest = t.split()
        said[int(n)] = rest
    for n, case in enumerate(clinic.CASES, 1):
        rest = said.get(n, [])
        if len(rest) != 2 or rest[0] not in factory.STEPS or rest[1] not in clinic.HOW:
            verdict(False, f"第 {n} 块：写成“{n} 工序 毛病”，毛病从 {'、'.join(clinic.HOW)} 里选")
            continue
        amount = [float(v) for v in case.split()[2:]]
        if (rest[1] in ("偏了", "不够", "过头")) != bool(amount) or (amount and rest[1] != case.split()[1]):
            verdict(False, f"第 {n} 块：{rest[0]} {rest[1]}，做出来不是这个样子")
            continue
        verdict(same(clinic.patient(art, n), clinic.replay(art, *rest, *amount)), f"第 {n} 块：照“{' '.join(rest)}”再做一块，和它比")


# ───────────────────────── 算几笔账 ─────────────────────────
def ledger(folder: str) -> None:
    core, small = stackup.sheets(Files("core", 10)), stackup.sheets(Files("count4", 10))
    near = core[2][2]
    want = {"方块": 30 / 0.2, "电阻": copper.track(0.2, 30) * 1000, "过孔": copper.tube(0.3) / copper.THICK, "地距": near, "倍数": small[2][2] / near,
            "细了": 0.15 - 2 * copper.THICK * factory.SIDEWAYS, "拼板": 6, "价钱": 90 * 70 / 25.4 ** 2 * 5}
    got = {}
    for t in lines("ledger.txt", folder):
        m = re.fullmatch(r"(\S+)\s*=\s*([-\d.eE]+)", t)
        if m:
            got[m.group(1)] = float(m.group(2))
    for k, v in want.items():
        close = k in got and abs(got[k] - v) <= (0.02 * v if k != "拼板" else 0.1)
        verdict(close, f"{k} = {got[k]:g}" if k in got else f"{k} 还没有填")


# ───────────────────────── 没有小数点的钻孔文件 ─────────────────────────
def spell(v: float, whole: int, frac: int, keep: str) -> str:
    """把一个坐标写成老式的样子：没有小数点，一头的零还省掉了。"""
    t = str(round(v * 10 ** frac)).zfill(whole + frac)
    return (t.rstrip("0") if keep == "前" else t.lstrip("0")) or "0"


def old(folder: str) -> None:
    m = load("old", folder)
    for text, whole, frac, keep, want in (("01575", 2, 4, "前", 1.575), ("1575", 2, 4, "后", 0.1575), ("0235", 3, 3, "前", 23.5), ("23500", 3, 3, "后", 23.5), ("5", 3, 3, "后", 0.005)):
        got = m.number(text, whole, frac, keep)
        verdict(got is not None and abs(got - want) < 1e-9, f"{text}，整数 {whole} 位、小数 {frac} 位、留着{keep}面的零：{got}，应当是 {want}")
    for board in ("count4", "core"):
        art = Files(board, 10)
        pads = [(p.x, p.y) for p in art.points if p.hole]
        for unit, whole, frac, scale in (("INCH", 2, 4, 25.4), ("METRIC", 3, 3, 1.0)):
            for keep in ("前", "后"):
                hits = [(spell(x / scale, whole, frac, keep), spell(y / scale, whole, frac, keep)) for x, y, _ in art.holes]
                got = m.guess(hits, pads)
                verdict(got == (unit, keep), f"{board} 的 {len(hits)} 个孔，第一个写成 X{hits[0][0]}Y{hits[0][1]}：猜的是 {got}，应当是 {(unit, keep)}")


# ───────────────────────── 给图纸加胖 ─────────────────────────
def comp(folder: str) -> None:
    m, art = load("comp", folder), Files(res=100)
    for um in (30.0, 60.0):
        b = factory.Board(art)
        want = dict(b.want)
        film = {s: m.compensate(want[s], um) for s in "TB"}
        if not all(isinstance(q, Bitmap) for q in film.values()):
            verdict(False, f"蚀刻 {um:g} µm：compensate 没有给出图")
            continue
        b.want = film
        for name, step in factory.STEPS.items():
            step(b, um) if name == "蚀刻" else step(b)
            if name == "蚀刻":
                break
        thin = sum(((want[s] & b.body) - b.cu[s].grow(0.011)).area() for s in "TB")
        fat = sum((b.cu[s] - want[s].grow(0.011)).area() for s in "TB")
        verdict(thin < 0.02 and fat < 0.02, f"蚀刻 {um:g} µm：做出来的铜和图纸比，少了 {thin:.2f} mm²，多了 {fat:.2f} mm²")
    got = m.compensate(factory.Board(art).want["T"], 150.0)
    verdict(got is None, "蚀刻 150 µm：加胖以后，膜上的缝会窄到 0.1 mm 以下，" + ("你说做不了，对" if got is None else "这时应当返回 None"))


def main() -> int:
    name, folder = sys.argv[1], sys.argv[2]
    try:
        {"hand": hand, "order": order, "clinic": clinic_, "ledger": ledger, "old": old, "comp": comp}[name](folder)
    except NotImplementedError:
        verdict(False, "还没有写")
    except (AttributeError, TypeError, ValueError) as e:
        verdict(False, f"运行到一半出错：{type(e).__name__}：{e}")
    print(f"PASS  {name}" if ok else f"FAIL  {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
