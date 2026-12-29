"""检查这一章的练习：python3 grader.py 练习 ex|sol

    report    读一份时序报告，填五个空              tree      把 587 个触发器分成组，种一棵省的时钟树
    hold      每个终点差多少补多少                  floor     给 SRAM 宏和处理器摆位置，芯片越小越好
只用标准库。数据在 data/ 里，都是从真的版图里量出来的。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def module(name: str, where: str):
    f = HERE / where / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{where}_{name}", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


def data(name: str) -> dict:
    return json.loads((HERE / "data" / f"{name}.json").read_text(encoding="utf-8"))


# ───────────── report ─────────────
def report(where: str) -> int:
    got = dict(re.findall(r"^(\w+)\s*=\s*(\S+)", (HERE / where / "report.txt").read_text(encoding="utf-8"), re.M))
    num = {"skew": (2.52, 0.03, "时钟到触发器 _11487_ 花了多久"), "data": (2.34, 0.03, "数据几时到"), "need": (0.35, 0.02, "数据至少还要晚多少")}
    say = {"kind": ("hold", "Path Type 那一行写着 min"), "fix": ("b", "数据只早了三分之一纳秒，要紧的是时钟晚了 2.5 ns：先看树为什么这么深")}
    for k in ("kind", *num, "fix"):
        if k not in got or "?" in got[k]:
            return fail(f"{k} 还没有填")
    for k, (want, why) in say.items():
        if got[k].lower() != want:
            return fail(f"{k} = {got[k]} 不对。看这里：{why}")
    for k, (want, near, why) in num.items():
        try:
            if abs(float(got[k]) - want) > near:
                return fail(f"{k} = {got[k]} 不对。要的是：{why}")
        except ValueError:
            return fail(f"{k} = {got[k]} 不是一个数")
    print("PASS  report：五个空都对")
    return 0


# ───────────── tree ─────────────
def load_of(d: dict, group: list[int]) -> float:
    """一个门控单元带这一组，负载多少 fF：时钟脚，加上照外框估的线。触发器越多，线比外框的半周长绕得越多。"""
    xy = [d["ffs"][i][:2] for i in group]
    half = max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)
    return len(group) * d["cap"] + d["wire"] * half * max(1.0, 0.5 + 0.09 * len(group) ** 0.9)


def wire_of(d: dict, group: list[int]) -> float:
    return (load_of(d, group) - len(group) * d["cap"]) / d["wire"]


def tree(where: str) -> int:
    d, limit = data("ffs"), 60.0
    m = module("tree", where)
    ffs = [tuple(f) for f in d["ffs"]]
    try:
        g = [list(x) for x in m.groups(list(ffs), lambda q: load_of(d, list(q)), limit)]
    except Exception as e:                                     # noqa: BLE001
        return fail(f"你的函数自己出错了：{e!r}")
    seen = sorted(i for x in g for i in x)
    if seen != list(range(len(ffs))):
        return fail(f"每个触发器要恰好出现一次：你给了 {len(seen)} 个，应当是 {len(ffs)} 个" if len(seen) != len(ffs) else "有的触发器出现了两次")
    for x in g:
        if len({ffs[i][2] for i in x}) != 1:
            return fail("有一组里混了两种使能：它们不能共用一个门控单元")
        if load_of(d, x) > limit + 1e-6:
            return fail(f"有一组太重：{load_of(d, x):.1f} fF，最多 {limit:.0f}")
    wire = sum(wire_of(d, x) for x in g)
    print(f"{len(g)} 组，线 {wire:,.0f} µm（过关：不超过 {LEAVES} 组、{WIRE:,} µm）")
    if len(g) > LEAVES:
        return fail("组太多：每一组要一个门控单元，17.5 µm²")
    if wire > WIRE:
        return fail("线太长：把离得近的分在一起")
    print("PASS  tree")
    return 0


LEAVES, WIRE = 50, 5300


# ───────────── hold ─────────────
def hold(where: str) -> int:
    d, keep = data("holds"), 0.1
    cells = {n: {"sites": s, "ff": a, "tt": b, "ss": c, "late": e} for n, s, a, b, c, e in d["cells"]}
    m = module("hold", where)
    total = 0
    for k, (ff, tt, ss, setup) in enumerate(d["ends"]):
        try:
            pick = list(m.choose({"ff": ff, "tt": tt, "ss": ss, "setup": setup}, {n: dict(c) for n, c in cells.items()}, keep))
        except Exception as e:                                 # noqa: BLE001
            return fail(f"第 {k} 个终点：你的函数自己出错了：{e!r}")
        if any(n not in cells for n in pick):
            return fail(f"第 {k} 个终点：没有这种单元：{pick}")
        for c, s in (("ff", ff), ("tt", tt), ("ss", ss)):
            if s + sum(cells[n][c] for n in pick) < keep - 1e-9:
                return fail(f"第 {k} 个终点在 {c} 下还差 {keep - s - sum(cells[n][c] for n in pick):.3f} ns，你选的是 {pick}")
        if setup - sum(cells[n]["late"] for n in pick) < 0:
            return fail(f"第 {k} 个终点的 setup 被拖垮了")
        total += sum(cells[n]["sites"] for n in pick)
    print(f"{len(d['ends'])} 个终点，一共 {total} 格，{total * 1.2512:,.0f} µm²（过关：不超过 {SITES} 格；全用 dlygate4sd3_1 是 {8 * len(d['ends'])} 格）")
    if total > SITES:
        return fail("太大：差 0.02 ns 的地方，不用补 0.36 ns 的单元")
    print("PASS  hold")
    return 0


SITES = 1000


# ───────────── floor ─────────────
RAM, SITE, ROW = (479.78, 397.5), 0.46, 2.72
AREA, FILL, BLOCK = 54373, 0.90, (228.2, 97.9)                 # 所有单元的面积；最多填到几成；寄存器堆这一块不能拆开


def floor(where: str) -> int:
    f = (HERE / where / "floor.txt").read_text(encoding="utf-8")
    got: dict[str, list] = {}
    for line in f.splitlines():
        w = line.split("#")[0].split()
        if w:
            try:
                got.setdefault(w[0], []).append([float(x) for x in w[1:]])
            except ValueError:
                return fail(f"这一行读不懂：{line}")
    if len(got.get("die", [])) != 1 or len(got["die"][0]) != 2 or len(got.get("ram", [])) != 1 or len(got["ram"][0]) != 2 or not got.get("cells") or any(len(c) != 4 for c in got["cells"]):
        return fail("要一行 die 宽 高，一行 ram x y，至少一行 cells x0 y0 x1 y1")
    (w, h), (rx, ry) = got["die"][0], got["ram"][0]
    ram = (rx, ry, rx + RAM[0], ry + RAM[1])
    room = {"左": rx, "右": w - ram[2], "下": ry, "上": h - ram[3]}
    side = [max(0, min(1, room[k] / 20)) for k in ("左", "右")]
    if min(room.values()) < 0:
        return fail("宏伸到芯片外面去了")
    if room["上"] < 14:
        return fail(f"宏的顶边有 34 只脚，要拐出来走：上面至少留 14 µm，你留了 {room['上']:.1f}")
    if min(side) < 1:
        return fail(f"顶边的线从两侧绕下来，左右各要 20 µm，你留了 {room['左']:.1f} 和 {room['右']:.1f}")
    ok = 0.0
    fit = False
    for k, (x0, y0, x1, y1) in enumerate(got["cells"]):
        if x0 < 5.52 - 1e-6 or y0 < 10.88 - 1e-6 or x1 > w - 5.52 + 1e-6 or y1 > h - 10.88 + 1e-6:
            return fail(f"第 {k + 1} 块单元离芯片的边太近：左右 5.52，上下 10.88 µm")
        if x1 - x0 < 30 or y1 - y0 < 30:
            return fail(f"第 {k + 1} 块单元太窄：窄于 30 µm 的地方，电源条照顾不到")
        if x0 < ram[2] + 2 and x1 > ram[0] - 2 and y0 < ram[3] + 5 and y1 > ram[1] - 5:
            return fail(f"第 {k + 1} 块单元压着宏，或者挨得太近：左右留 2 µm，上下留 5 µm")
        for q in got["cells"][:k]:
            if x0 < q[2] and x1 > q[0] and y0 < q[3] and y1 > q[1]:
                return fail(f"第 {k + 1} 块单元和前面的重叠")
        rows, sites = int((y1 - y0 + 1e-6) // ROW), int((x1 - x0 + 1e-6) // SITE)
        ok += rows * ROW * sites * SITE
        fit = fit or (sites * SITE >= BLOCK[0] and rows * ROW >= BLOCK[1])
    if not fit:
        return fail(f"寄存器堆是整整一块，{BLOCK[0]} × {BLOCK[1]} µm，没有一块地方放得下它")
    if AREA / ok > FILL:
        return fail(f"单元要 {AREA:,} µm²，你的行一共 {ok:,.0f}，要填到 {AREA / ok:.0%}；最多 {FILL:.0%}")
    print(f"芯片 {w:.1f} × {h:.1f} = {w * h:,.0f} µm²，单元填到 {AREA / ok:.0%}（过关：不超过 {DIE:,}；流程发表的那一颗 507,300）")
    if w * h > DIE:
        return fail("还可以再小")
    print("PASS  floor")
    return 0


DIE = 292000


def main(a: list[str]) -> int:
    if len(a) < 1 or a[0] not in ("report", "tree", "hold", "floor"):
        print(__doc__)
        return 0 if not a else 2
    return {"report": report, "tree": tree, "hold": hold, "floor": floor}[a[0]](a[1] if len(a) > 1 else "ex")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
