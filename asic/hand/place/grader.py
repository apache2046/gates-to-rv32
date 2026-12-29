#!/usr/bin/env python3
"""检查这一章的练习：python3 grader.py 练习 ex|sol

    legal     裁判：一种摆法合不合法              order     一位里三个单元，次序和左右翻挑最短的
    array     八个字 × 八位，坐标用公式算         faster    给小布局程序换一个更会找的 improve
    port      用库里的单元搭 31 选 1 的读口，又对又小
只用标准库；port 另外要 Yosys 和 sky130 的单元库。
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
from small import ROW, SITE, Board  # noqa: E402


def load(name: str, where: str):
    f = HERE / where / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{where}_{name}", f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fail(why: str) -> int:
    print(f"FAIL  {why}")
    return 1


# ───────────── legal ─────────────
def legal(m) -> int:
    rnd, wide = random.Random(5), {"a": 3, "b": 4, "c": 5, "d": 8, "e": 16, "f": 3, "g": 4, "h": 9}
    rows, sites, taps = 3, 24, {(0, 12), (1, 0), (2, 12)}

    def truth(at: dict) -> bool:
        seen = set(taps)
        for c, w in wide.items():
            if c not in at:
                return False
            r, s = at[c]
            if not (isinstance(r, int) and isinstance(s, int) and 0 <= r < rows and 0 <= s and s + w <= sites):
                return False
            for x in range(s, s + w):
                if (r, x) in seen:
                    return False
                seen.add((r, x))
        return True
    good = {"a": (0, 0), "b": (0, 3), "c": (0, 7), "d": (0, 13), "e": (1, 1), "f": (1, 17), "g": (1, 20), "h": (2, 0)}
    named = [("每个都摆得好好的", good), ("两个单元一模一样的位置", {**good, "f": (1, 20)}), ("只重叠一格", {**good, "b": (0, 2)}), ("伸出右边一格", {**good, "g": (1, 21)}), ("贴着右边，没有出界", {**good, "g": (2, 20)}),
             ("压在阱接触上", {**good, "h": (2, 8)}), ("紧挨着阱接触，没有压到", {**good, "h": (2, 3)}), ("行号是负的", {**good, "a": (-1, 0)}), ("少摆了一个", {k: v for k, v in good.items() if k != "c"}), ("没有对齐格子", {**good, "h": (2, 1.5)}),
             ("在最上面一行的上面", {**good, "h": (3, 0)}), ("起点在界里，尾巴压着别人", {**good, "a": (0, 10)})]
    for say, at in named:
        try:
            got = m.wrong(rows, sites, set(taps), dict(wide), dict(at))
        except Exception as e:                                            # noqa: BLE001
            return fail(f"“{say}”：你的函数自己出错了：{e!r}")
        if bool(got) == truth(at):
            return fail(f"“{say}”：{'这是合法的，你说' + repr(got) if truth(at) else '不合法，你没有看出来'}")
    n = [0, 0]
    for _ in range(4000):
        at = dict(good)
        for c in rnd.sample(sorted(at), rnd.choice((0, 1, 1, 2))):
            at[c] = (rnd.randrange(rows), rnd.randrange(sites - wide[c] + 1))
        t = truth(at)
        n[t] += 1
        if bool(m.wrong(rows, sites, set(taps), dict(wide), at)) == t:
            return fail(f"随机的一种摆法判错了：{at}，应当{'合法' if t else '不合法'}")
    print(f"PASS  legal：{len(named)} 种特意挑的，加 4000 种随机的（{n[1]} 种合法，{n[0]} 种不合法），全判对了")
    return 0


# ───────────── order ─────────────
def pair_length(cells: dict, book: dict, order: str, flip: str) -> float:
    """两行两位，每一位都照 order、flip 摆，线一共多长。"""
    wide = {"q": 4, "n": 4, "r": 5}
    at = {}
    for i, (r, s, _) in book.items():
        kind, bit0 = i[0], 13 * (s // 13)
        at[i] = (r, bit0 + sum(wide[c] for c in order[:order.index(kind)]), int(flip[order.index(kind)]))
    nets: dict = {}
    for i, w, pins, _ in cells:
        r, s, f = at[i]
        for n, x, y, _ in pins:
            nets.setdefault(n, []).append((s * SITE + (w * SITE - x if f else x), r * ROW + (ROW - y if r % 2 else y)))
    return sum(max(x for x, _ in v) - min(x for x, _ in v) + max(y for _, y in v) - min(y for _, y in v) for v in nets.values())


def order(m) -> int:
    d = json.loads((HERE / "data/pair.json").read_text(encoding="utf-8"))
    every = {(o, f): pair_length(d["cells"], d["book"], o, f) for o in map("".join, itertools.permutations("qnr")) for f in map("".join, itertools.product("01", repeat=3))}
    best = min(every.values())
    try:
        got = tuple(m.best(d["cells"], d["book"]))
    except Exception as e:                                                # noqa: BLE001
        return fail(f"你的函数自己出错了：{e!r}")
    if got not in every:
        return fail(f"返回的应当是（次序，左右翻），例如 ('qnr', '000')，你返回了 {got!r}")
    if every[got] > best + 1e-6:
        return fail(f"{got[0]}、{got[1]} 要 {every[got]:.2f} µm，48 种里排第 {sorted(every.values()).index(every[got]) + 1}，最短的是 {best:.2f} µm")
    print(f"PASS  order：{got[0]}、{got[1]}，{best:.2f} µm，48 种里最短；最长的一种要 {max(every.values()):.2f} µm")
    return 0


# ───────────── array ─────────────
LIMIT_ARRAY = 1.03


def array(m) -> int:
    d = json.loads((HERE / "data/array.json").read_text(encoding="utf-8"))
    wide = {c[0]: c[1] for c in d["cells"]}
    try:
        at = m.place()
    except Exception as e:                                                # noqa: BLE001
        return fail(f"你的函数自己出错了：{e!r}")
    seen = {(r, s): "阱接触" for r, s in d["taps"]}
    for c, w in wide.items():
        if c not in at:
            return fail(f"{c} 没有摆。要摆 {len(wide)} 个单元，你摆了 {len(at)} 个")
        r, s, _ = at[c]
        if not (0 <= r < d["rows"] and 0 <= s and s + w <= d["sites"]):
            return fail(f"{c} 在第 {r} 行第 {s} 格，出界了（{d['rows']} 行，每行 {d['sites']} 格）")
        for x in range(s, s + w):
            if (r, x) in seen:
                return fail(f"第 {r} 行第 {x} 格上，{c} 压着{seen[r, x]}")
            seen[r, x] = " " + c

    def length(at: dict) -> tuple[float, dict]:
        nets: dict = {}
        for i, w, pins, _ in d["cells"]:
            r, s, f = at[i]
            for n, x, y, q in pins:
                nets.setdefault(n, []).append((s * SITE + (w * SITE - x if f else x), r * ROW + (ROW - y if r % 2 else y)))
        return sum(max(x for x, _ in v) - min(x for x, _ in v) + max(y for _, y in v) - min(y for _, y in v) for v in nets.values()), nets
    mine, nets = length(at)
    book, _ = length(d["book"])
    for n, say in d["names"].items():                                     # 数据线每一行要去的脚，应当都在同一个 x 上
        if "数据" in say and max(x for x, _ in nets[int(n)]) - min(x for x, _ in nets[int(n)]) > 0.01:
            return fail(f"{say}没有对齐：八行里它要去的脚不在一条竖线上")
    if mine > LIMIT_ARRAY * book:
        return fail(f"摆法合法，数据线也直，可是线长 {mine:.0f} µm，要在 {LIMIT_ARRAY * book:.0f} µm 以内（书里的摆法 {book:.0f} µm）")
    print(f"PASS  array：{len(wide)} 个单元，合法，数据线笔直，线长 {mine:.0f} µm（书里的摆法 {book:.0f} µm）")
    return 0


# ───────────── faster ─────────────
LIMIT_WIRE, LIMIT_TIME = 3900, 120


def faster(m) -> int:
    b = Board()
    start = b.by_bits()
    t0 = time.time()
    try:
        at = m.improve(b, start)
    except Exception as e:                                                # noqa: BLE001
        return fail(f"你的函数自己出错了：{e!r}")
    t = time.time() - t0
    bad = b.wrong(at)
    if bad:
        return fail(f"摆法不合法：{bad}")
    n = b.length(at)
    if n > LIMIT_WIRE:
        return fail(f"线长 {n:.0f} µm，要在 {LIMIT_WIRE} µm 以内（起点 {b.length(start):.0f}；用了 {t:.0f} 秒）")
    if t > LIMIT_TIME:
        return fail(f"线长 {n:.0f} µm，够短了，可是用了 {t:.0f} 秒，限 {LIMIT_TIME} 秒")
    print(f"PASS  faster：线长从 {b.length(start):.0f} 缩到 {n:.0f} µm，摆法合法（限 {LIMIT_WIRE} µm）")
    return 0


# ───────────── port ─────────────
LIMIT_PORT = 131.0


def port(m) -> int:
    import cellnet as C
    import judge as J
    t = C.Net("port", sel=("input", 32), data=("input", 32), y=("output", 1))
    try:
        t.y[0] = m.port(t, [None] + list(t.sel[1:]), [None] + list(t.data[1:]))
        net = t.module()
    except Exception as e:                                                # noqa: BLE001
        return fail(f"网表没有搭起来：{e!r}")
    r = random.Random(3)
    ins, want = {"sel": [0] * 32, "data": [0] * 32}, 0
    vec = [(w, d) for w in range(32) for d in [0, 0xffffffff, 1 << w, 0xffffffff ^ (1 << w)] + [r.getrandbits(32) for _ in range(60)]]
    for k, (w, d) in enumerate(vec):                                      # w = 0：谁也没有选中，应当读出 0
        if w:
            ins["sel"][w] |= 1 << k
        for i in range(32):
            ins["data"][i] |= (d >> i & 1) << k
        want |= (d >> w & 1 if w else 0) << k
    got = J.value(net, ins, (1 << len(vec)) - 1)["y"][0]
    if got != want:
        k = ((got ^ want) & -(got ^ want)).bit_length() - 1
        w, d = vec[k]
        return fail(f"{'没有选中任何字' if not w else f'选中 x{w}'}，数据 {d:08x}，应当读出 {want >> k & 1}，你读出 {got >> k & 1}")
    area, delay = C.area(net), J.timing(net)
    if area > LIMIT_PORT:
        return fail(f"功能对了，面积 {area:.1f} µm²，要在 {LIMIT_PORT:.0f} µm² 以内（{len(net['cells'])} 个单元，最慢 {delay:.0f} ps）")
    print(f"PASS  port：{len(net['cells'])} 个单元，{area:.1f} µm²，最慢 {delay:.0f} ps")
    return 0


if __name__ == "__main__":
    name, where = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "ex"
    sys.exit({"legal": legal, "order": order, "array": array, "faster": faster, "port": port}[name](load(name, where)))
