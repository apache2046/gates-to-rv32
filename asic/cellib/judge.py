#!/usr/bin/env python3
"""检查练习：python3 judge.py 名字 目录（ex 或 sol）。make ex-NAME 用的就是它。

每一项都先打印算出来的数，再说合不合格；全部合格最后一行是 PASS。答案文件里 # 后面是注释。
"""
from __future__ import annotations

import itertools
import re
import sys
from pathlib import Path

import effort
import euler
import net
from lib import HERE, inputs, load, outputs, sites, truth, value
from mini import Mini

ok = True


def verdict(good: bool, text: str) -> None:
    global ok
    ok &= bool(good)
    print(("  ok    " if good else "  不对  ") + text)


def answers(name: str, folder: str) -> dict[str, str]:
    """一行一条：名字 = 内容。"""
    text = Path(HERE / folder / f"{name}.txt").read_text(encoding="utf-8")
    out = {}
    for t in text.splitlines():
        t = t.split("#")[0].strip()
        if t:
            k, eq, v = t.partition("=")
            if not eq:
                sys.exit(f"看不懂这一行（应当写成 名字 = 内容）：{t}")
            out[k.strip()] = v.strip()
    return out


# ───────────────────────── 认出六个单元 ─────────────────────────
def who(folder: str) -> None:
    got, L = answers("who", folder), load()
    cells = net.read(HERE / "data/unknown.txt")
    for u, c in cells.items():
        name = got.get(u, "")
        short = next((n for n in (name, f"{name}_1", f"{name}_0") if n in L), None)
        if short is None:
            verdict(False, f"{u}：{'还没有填' if name in ('', '?') else f'库里没有 {name}'}")
            continue
        real = net.read()[short]
        if len(real["fets"]) != len(c["fets"]):
            verdict(False, f"{u}：{name} 有 {len(real['fets'])} 只晶体管，{u} 有 {len(c['fets'])} 只")
        elif L[short]["kind"] == "comb":
            verdict(net.signature(real) == net.signature(c), f"{u}：{name} 的真值表和 {u} {'一样' if net.signature(real) == net.signature(c) else '不一样'}")
        else:
            verdict(twin(c, real), f"{u}：{name}，把引脚对上以后随机动 300 次，输出{'都一样' if twin(c, real) else '不一样'}")


def twin(a: dict, b: dict) -> bool:
    """两个时序单元是不是一样：引脚怎么对应都试一遍，有一种能让输出一直相同就算。"""
    import random
    pa, pb = ([p for p in c["pins"] if p not in net.RAILS] for c in (a, b))
    da, db = ({x for f in c["fets"] for x in (f.d, f.s)} for c in (a, b))
    ia, ib = [p for p in pa if p not in da], [p for p in pb if p not in db]
    oa, ob = [p for p in pa if p in da], [p for p in pb if p in db]
    if (len(ia), len(oa)) != (len(ib), len(ob)):
        return False
    for perm in itertools.permutations(ib):
        r, x, y, pins, same = random.Random(1), net.Switch(a), net.Switch(b), dict.fromkeys(ia, 0), 0
        for k in range(300):
            pins[r.choice(ia)] ^= 1
            v, w = x.settle(pins), y.settle({q: pins[p] for p, q in zip(ia, perm)})
            if k > 20 and any(v[p] != w[q] for p, q in zip(oa, ob)):
                break
            same = k
        if same == 299:
            return True
    return False


# ───────────────────────── 晚到的信号接哪个脚 ─────────────────────────
ARRIVE = {"a": 0, "b": 260, "c": 120, "d": 0, "e": 200, "f": 420, "g": 40}
GROUPS = {"n": "abc", "y": ["n", "e", "f", "g"]}


def late(p, q) -> tuple[float, str]:
    m = Mini(f"n = a31oi_1({', '.join(p)}, d); y = nand4_1({', '.join(q)})")
    return max((ARRIVE[w] + t, w) for (w, _), t in m.pins().items())


def pins(folder: str) -> None:
    got = answers("pins", folder)
    p, q = got.get("n", "").replace(",", " ").split(), got.get("y", "").replace(",", " ").split()
    verdict(sorted(p) == sorted("abc"), f"n 的 A1 A2 A3 接 {' '.join(p)}，要正好是 a b c 换个次序")
    verdict(sorted(q) == sorted(GROUPS["y"]), f"y 的 A B C D 接 {' '.join(q)}，要正好是 n e f g 换个次序")
    if ok:
        best = min(late(a, b)[0] for a in itertools.permutations("abc") for b in itertools.permutations(GROUPS["y"]))
        t, w = late(p, q)
        verdict(t <= best + 1, f"最晚 {t:.0f} ps 到（从 {w} 来的那条路）；最好能到 {best:.0f} ps")


# ───────────────────────── 排一行 ─────────────────────────
def gate(order: list[str]) -> tuple[int, list, list]:
    """y = !((a + b + c)·(d + e))：N 管 a b c 并联，再和并联的 d e 串起来；P 管反过来。"""
    n = {"a": ("VGND", "m"), "b": ("VGND", "m"), "c": ("VGND", "m"), "d": ("m", "y"), "e": ("m", "y")}
    p = {"a": ("VPWR", "s"), "b": ("s", "t"), "c": ("t", "y"), "d": ("VPWR", "u"), "e": ("u", "y")}
    return euler.place([(g, p[g], n[g]) for g in "abcde"], order)


def row(folder: str) -> None:
    order = answers("row", folder).get("order", "").split()
    verdict(sorted(order) == list("abcde"), f"从左到右的栅极：{' '.join(order)}，要正好是 a b c d e 换个次序")
    if not ok:
        return
    cut, p, n = gate(order)
    print(f"        P 行：{euler.draw(p)[0]}\n        N 行：{euler.draw(n)[0]}")
    w = euler.width(5, cut)
    verdict(cut == 0, f"断开 {cut} 处，宽 {w:.2f} µm，{euler.to_sites(w)} 格")


# ───────────────────────── 给一条路径定大小 ─────────────────────────
PATH = [("inv", "A", 1), ("nor2", "B", 3), ("nand3", "A", 1), ("nor2", "B", 2), ("inv", "A", 1)]


def size(folder: str) -> None:
    got, L = answers("size", folder), load()
    drives = [1]
    for k, (base, _, _) in enumerate(PATH[1:], 2):
        v = got.get(f"s{k}", "")
        have = effort.sizes(L, base)
        good = v.isdigit() and int(v) in have
        verdict(good, f"第 {k} 级 {base}_{v or '?'}" + ("" if good else f"：库里有的是 {' '.join(map(str, have))}"))
        drives.append(int(v) if good else 1)
    if ok:
        r = effort.measure(PATH, drives, L, 80.0)
        verdict(r["ps"] <= 560, f"较慢的边沿 {r['ps']:.0f} ps，要在 560 ps 以内")
        verdict(r["area"] <= 60, f"连支路一共 {r['area']} 格，最多 60 格")


# ───────────────────────── 睡觉时输入该停在哪 ─────────────────────────
SLEEP = "p = nand2_1(a, b); q = nor3_1(p, c, d); r = a21oi_1(q, e, a); s = xor2_1(b, e); y = nand3_1(r, s, c)"


def leakage(v: dict, text: str = SLEEP) -> float:
    """整个小电路的漏电，pW：每个单元按自己这时的输入状态查 leakage_power 组。"""
    m, at, total = Mini(text), dict(v), 0.0
    for c, ys, xs in m.cells:
        here = {p: at[x] for p, x in zip(inputs(c), xs)}
        total += next(k for when, k in c["leak"] if value(when, here, 1))
        for y, w in zip(outputs(c), ys):
            at[w] = value(c["pins"][y]["function"], here, 1)
    return 1000 * total


def sleep(folder: str) -> None:
    got = answers("sleep", folder)
    v = {}
    for w in "abcde":
        good = got.get(w) in ("0", "1")
        verdict(good, f"{w} = {got.get(w, '?')}" + ("" if good else "：要写 0 或 1"))
        v[w] = int(got[w]) if good else 0
    if ok:
        every = [leakage(dict(zip("abcde", b))) for b in itertools.product((0, 1), repeat=5)]
        mine = leakage(v)
        verdict(mine <= min(every) + 1e-6, f"漏电 {mine:.2f} pW；32 种状态平均 {sum(every) / 32:.2f} pW，比你这个更小的还有 {sum(x < mine - 1e-6 for x in every)} 种")


# ───────────────────────── 拼得比库里的还小 ─────────────────────────
LIMIT = {"a21bo_1": 6, "o21ba_1": 6, "nor4bb_1": 7, "or4b_1": 7, "xor3_1": 14}
HEAVY = 30.0                             # fF；五个单元都允许推这么重


def trap(folder: str) -> None:
    global ok
    got, L, slow = answers("trap", folder), load(), []
    for name, most in LIMIT.items():
        text = got.get(name, "")
        if text in ("", "?"):
            verdict(False, f"{name}：还没有填")
            continue
        c, m = L[name], Mini(text.replace("->", "=") if "->" in text else f"y = {text}", L)
        n = len(inputs(c))
        used = [d["short"] for d, _, _ in m.cells]
        if m.ins != list("abcd"[:n]) or len(m.outs) != 1:
            verdict(False, f"{name}：输入要正好用到 {' '.join('abcd'[:n])}，输出一个；现在输入 {' '.join(m.ins)}，输出 {len(m.outs)} 个")
        elif next(iter(m.truth().values())) != truth(c, outputs(c)[0]):
            verdict(False, f"{name}：真值表和 {name} 不一样")
        else:
            ref = Mini(f"y = {name}({', '.join('abcd'[:n])})", L)
            slow += [name] * (m.delay(out_load=HEAVY) > ref.delay(out_load=HEAVY))
            verdict(m.area() <= most, f"{name}（{sites(c)} 格，推 5 fF 要 {ref.delay():.0f} ps）→ {' + '.join(used)}：{m.area()} 格，{m.delay():.0f} ps；最多 {most} 格")
    heavy = got.get("heavy", "?").replace(",", " ").replace("，", " ").split()
    if not ok:
        print(f"        上面五个都对了，再看 heavy：推 {HEAVY:g} fF 时，哪几个反而不如库单元快")
        ok = False
    else:
        verdict(sorted(heavy) == sorted(slow), f"推 {HEAVY:g} fF 时不如库单元快的：你写的是 {' '.join(heavy)}" + ("" if sorted(heavy) == sorted(slow) else "，不对。一个一个量：make mini OUT=30 T='…' T2='…'"))


def main(argv: list[str]) -> int:
    name, folder = argv[0], argv[1] if len(argv) > 1 else "ex"
    if not Path(HERE / folder / f"{name}.txt").exists():
        sys.exit(f"没有找到 {folder}/{name}.txt")
    {"who": who, "pins": pins, "row": row, "size": size, "sleep": sleep, "trap": trap}[name](folder)
    print(f"PASS  {name}" if ok else f"FAIL  {name}：看上面标着“不对”的几行")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
