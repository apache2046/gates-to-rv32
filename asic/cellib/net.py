#!/usr/bin/env python3
"""看单元里的晶体管：分成几级，每一级上拉、下拉各是什么；再把管子当开关，跑出真值表。

    python3 net.py a21oi_1 fa_1          一级一级列出来（make show C=a21oi_1）
    python3 net.py --truth xor2_1        把管子当开关，列真值表
    python3 net.py --file F u1           从另一个文件里读网表（格式和 data/cells.txt 一样）
    python3 net.py --verify              全部单元：开关模型的结果和 Liberty 写的功能逐一比对（make verify）
    python3 net.py --verify --break      故意把每个单元里一只管子的栅极接错，看比对抓得住几个
    python3 net.py --outputs             普通单元的输出引脚叫 Y 还是 X，最后一级是不是反相器（make outputs）
    python3 net.py --guess FILE          FILE 里是没有名字的单元，说出每一段像库里的哪一种

网表在 data/cells.txt。开关模型：N 管栅极为 1 时通，P 管栅极为 0 时通；一根线通过导通的管子连到电源就是 1，连到地就是 0，
两边都连不到就保持原来的值，两边都连到就是短路。从输入变化开始一轮一轮地算，直到不再变。
"""
from __future__ import annotations

import collections
import functools
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAILS = {"VPWR": 1, "VGND": 0, "KAPWR": 1, "VPWRIN": 1, "LOWLVPWR": 1, "VPB": 1, "VNB": 0}
Fet = collections.namedtuple("Fet", "k w d g s l")


@functools.lru_cache(None)
def read(path: str | Path = HERE / "data/cells.txt") -> dict:
    """单元 → {"pins": […], "fets": [Fet …], "other": […]}"""
    out, cur = {}, None
    for t in Path(path).read_text(encoding="utf-8").splitlines():
        w = t.split()
        if not w or t.startswith("#"):
            continue
        if t.startswith("."):
            cur = out[w[0][1:]] = {"pins": w[1:], "fets": [], "other": []}
        elif t.startswith("*"):
            cur["other"].append(t[2:])
        elif len(w) not in (5, 6) or w[0] not in "NPnp":
            sys.exit(f"看不懂这一行：{t}")
        else:
            cur["fets"].append(Fet(w[0], float(w[1]), w[2], w[3], w[4], float(w[5]) if len(w) > 5 else 0.15))
    return out


class Switch:
    """把一个单元当成一堆开关。"""

    def __init__(self, c: dict, start: int = 0):
        self.fets = c["fets"]
        self.nets = sorted({n for f in self.fets for n in (f.d, f.g, f.s)} | set(c["pins"]))
        self.v = {n: start for n in self.nets}
        self.short: set = set()
        self.float: set = set()

    def settle(self, ins: dict) -> dict:
        src = {**{n: v for n, v in RAILS.items() if n in self.v}, **ins}
        self.v.update(src)
        for _ in range(80):
            up = {n: n for n in self.nets}

            def root(n):
                while up[n] != n:
                    n = up[n]
                return n
            joined = [f for f in self.fets if self.v[f.g] == (f.k in "Nn")]
            hot = {}                                   # 从电源、地和输入往外走，走到别的源头就停
            for n0, val in src.items():
                todo, seen = [n0], {n0}
                near = [f for f in joined]
                while todo:
                    n = todo.pop()
                    for f in near:
                        for a, b in ((f.d, f.s), (f.s, f.d)):
                            if a == n and b not in seen and b not in src:
                                seen.add(b)
                                todo.append(b)
                                hot.setdefault(b, set()).add(val)
            new = {n: (next(iter(hot[n])) if len(hot[n]) == 1 else self.v[n]) for n in hot}
            changed = any(self.v[n] != x for n, x in new.items())
            self.v.update(new)
            if not changed:
                break
        self.short = {n for n, s in hot.items() if len(s) > 1}
        self.float = {n for n in self.nets if n not in hot and n not in src}
        return self.v


# ───────────────────────── 分级 ─────────────────────────
def stages(c: dict) -> list[dict]:
    """源漏连在一起的管子是一级。每级：{"fets", "ins", "outs"}，按信号的先后排。"""
    up: dict = {}

    def root(n):
        up.setdefault(n, n)
        while up[n] != n:
            n = up[n]
        return n
    for i, f in enumerate(c["fets"]):
        for n in (f.d, f.s):
            up[root(n if n not in RAILS else ("rail", i))] = root(("fet", i))
    groups = collections.defaultdict(list)
    for i, f in enumerate(c["fets"]):
        groups[root(("fet", i))].append(f)
    gates = {f.g for f in c["fets"]} | {p for p in c["pins"] if p not in RAILS}
    out = []
    for fs in groups.values():
        inner = {n for f in fs for n in (f.d, f.s)} - set(RAILS)
        ins = {f.g for f in fs} - set(RAILS)
        out.append({"fets": fs, "ins": ins, "outs": sorted(n for n in inner if n in gates and (n not in c["pins"] or any(n in (f.d, f.s) for f in fs)))})
    made = {n: i for i, s in enumerate(out) for n in s["outs"]}
    order, left = [], list(range(len(out)))
    while left:
        wait = {i: sum(made.get(n, i) != i and made[n] not in order for n in out[i]["ins"]) for i in left}
        ready = [i for i in left if not wait[i]] or [min(left, key=lambda i: (wait[i], not out[i]["ins"] & set(c["pins"])))]      # 绕成环的：从等得最少的开始
        order += ready
        left = [i for i in left if i not in ready]
    return [out[i] for i in order]


def paths(fets: list, a: str, b: str, kind: str) -> list[list[Fet]]:
    """a 到 b 之间，由 kind（N 或 P）管串成的每一条通路。"""
    out = []

    def walk(n, used, seen):
        if n == b:
            out.append(list(used))
            return
        for f in fets:
            if f.k.upper() == kind and f not in used and n in (f.d, f.s):
                m = f.s if n == f.d else f.d
                if m not in seen and (m == b or m not in RAILS):
                    walk(m, [*used, f], seen | {m})
    walk(a, [], {a})
    return out


def network(fets: list, y: str, rail: str, kind: str, no: dict | None = None) -> str:
    """一张上拉或下拉网：每条通路写成一串栅极，并联的几只（宽度翻倍用的）合成一条。no：反相器的输出 → 输入，两样都要求导通的通路不可能通。"""
    seen = set()
    for p in paths(fets, y, rail, kind):
        g = [f.g for f in p]
        if not any((no or {}).get(x) in g for x in g):
            seen.add(tuple(dict.fromkeys(g)))
    keep = [g for g in seen if not any(set(h) < set(g) for h in seen)]
    return " + ".join(sorted(("·".join(g) for g in keep), key=lambda s: (s.count("·"), s)))


def show(name: str, c: dict) -> str:
    n, p = sum(f.k in "Nn" for f in c["fets"]), sum(f.k in "Pp" for f in c["fets"])
    ss = stages(c)
    out = [f"{name}：{len(c['fets'])} 只晶体管（N {n}，P {p}），{len(ss)} 级；引脚 {' '.join(x for x in c['pins'] if x not in RAILS)}"]
    out += [f"  另有 {t}" for t in c["other"]]
    no = {s["outs"][0]: next(iter(s["ins"])) for s in ss if len(s["outs"]) == 1 and len(s["ins"]) == 1 and s["outs"][0] not in s["ins"]}
    for k, s in enumerate(ss, 1):
        wn, wp = (sorted({f.w for f in s["fets"] if f.k in t}) for t in ("Nn", "Pp"))
        size = "，".join(f"{t} 管宽 {'、'.join(f'{w:g}' for w in ws)}" for t, ws in (("N", wn), ("P", wp)) if ws)
        out.append(f"  第 {k} 级：{len(s['fets'])} 只，{size}")
        for y in s["outs"]:
            down, upn = network(s["fets"], y, "VGND", "N", no), network(s["fets"], y, "VPWR", "P", no)
            out.append(f"     {y} 接到地的通路：{down or '没有'}；接到电源的通路：{upn or '没有'}")
    return "\n".join(out)


def depth(c: dict) -> int:
    """从输入到输出，最多穿过几级。"""
    ss = stages(c)
    d = {}
    for s in ss:
        k = 1 + max([d.get(n, 0) for n in s["ins"]] or [0])
        for n in s["outs"]:
            d[n] = k
    return max(d.values() or [0])


# ───────────────────────── 和 Liberty 对 ─────────────────────────
def comb_ok(c: dict, lib: dict) -> bool:
    from lib import inputs, outputs, truth, value
    ins = inputs(lib)
    n = len(ins)
    want = {y: truth(lib, y) for y in outputs(lib)}
    z = {y: lib["pins"][y]["three_state"] for y in want}
    s = Switch(c)
    for k in range(1 << n):
        pins = {p: k >> i & 1 for i, p in enumerate(ins)}
        v = s.settle(pins)
        for y, t in want.items():
            off = z[y] and value(z[y], pins, 1)
            if off:
                if y not in s.float:
                    return False
            elif v[y] != t >> k & 1 or y in s.float or s.short:
                return False
    return True


def seq_ok(c: dict, lib: dict, steps: int = 300) -> bool:
    """触发器、锁存器、门控单元：随机地动一根输入，按 ff / latch 组的定义算出该是几，和开关模型比。"""
    from lib import inputs, outputs, value
    ins = inputs(lib)
    r = random.Random(1)
    s = Switch(c, 0)
    pins = {p: r.getrandbits(1) for p in ins}
    s.settle(pins)
    g = lib["seq"][0]
    ev = lambda f, **more: value(f, {**{k: pins[k] for k in pins}, **more}, 1)
    if lib["gating"]:                                    # 时钟低的时候锁住使能，时钟高的时候放行
        clk = next(p for p, q in lib["pins"].items() if q["clock"])
        en = None
        for _ in range(steps):
            p = r.choice(ins)
            pins[p] ^= 1
            v = s.settle(pins)
            if not pins[clk]:
                en = int(any(pins[q] for q in ins if q != clk))
            if en is not None and (v["GCLK"] != (en & pins[clk]) or s.short):
                return False
        return True
    state, a, b = None, *(g["vars"] + [None])[:2]
    clock = g.get("clocked_on") or g.get("enable")
    data = g.get("next_state") or g.get("data_in")
    q = {} if state is None else {}
    last = ev(clock)
    for _ in range(steps):
        p = r.choice(ins)
        pins[p] ^= 1
        v = s.settle(pins)
        know = {} if state is None else {a: state, b: 1 - state}
        now, clr, pre = ev(clock), bool(g.get("clear")) and ev(g["clear"]), bool(g.get("preset")) and ev(g["preset"])
        if clr and pre:
            state = None                                 # 同时清零和置位：不比
        elif clr or pre:
            state = int(not clr)
        elif (g["type"] == "ff" and now and not last) or (g["type"] == "latch" and now):
            need = set(re.findall(r"\w+", data))
            state = ev(data, **know) if a not in need or know else None
        last = now
        if state is None or (clr and pre):
            continue
        for y in outputs(lib):
            if v[y] != value(lib["pins"][y]["function"], {a: state, b: 1 - state}, 1) or s.short:
                return False
    return True


def broken(c: dict, r: random.Random) -> dict:
    i = r.randrange(len(c["fets"]))
    f = c["fets"][i]
    others = sorted({x.g for x in c["fets"]} - {f.g}) or ["VPWR"]
    return {**c, "fets": [*c["fets"][:i], f._replace(g=r.choice(others)), *c["fets"][i + 1:]]}


def verify(spoil: bool = False) -> int:
    from lib import load
    L, cells, r = load(), read(), random.Random(3)
    tally = collections.defaultdict(lambda: [0, 0, []])
    skip = []
    for name, lib in L.items():
        c = cells.get(name)
        if c is None or lib["kind"] == "other" or not c["fets"] or "lsbuf" in name or name == "macro_sparecell":
            skip.append(name)
            continue
        c = broken(c, r) if spoil else c
        ok = comb_ok(c, lib) if lib["kind"] == "comb" else seq_ok(c, lib)
        t = tally["组合" if lib["kind"] == "comb" else "时序"]
        t[0] += 1
        t[1] += ok
        if ok == spoil:
            t[2].append(name)
    for k, (n, good, names) in tally.items():
        if spoil:
            print(f"{k}单元 {n} 个，每个接错一只管子：抓住 {n - good} 个" + (f"；没有抓住的 {len(names)} 个，例如 {' '.join(names[:8])}" if names else ""))
        else:
            print(f"{k}单元 {n} 个：{good} 个一致" + (f"；不一致的：{' '.join(names)}" if names else ""))
    bad = sum(n - good for n, good, _ in tally.values())
    print(f"没有比的 {len(skip)} 个：没有逻辑功能的填充类单元、两路电源的电平转换单元、备用单元，和只有电阻的 conb_1")
    if not spoil:
        print("PASS  管子搭出来的，就是 Liberty 写的" if not bad else "FAIL")
    return int(bool(bad)) if not spoil else 0


def last_stage() -> int:
    from lib import load, ordinary, outputs
    t = collections.defaultdict(lambda: [0, 0, []])
    for n, lib in load().items():
        if ordinary(lib):
            y = outputs(lib)[0]
            s = next(s for s in stages(read()[n]) if y in s["outs"])
            r = t[y]
            r[0] += 1
            r[1] += len(s["ins"]) == 1 and lib["base"] != "inv"
            if y == "X" and len(s["ins"]) > 1:
                r[2].append(n)
    for y, (n, k, odd) in sorted(t.items()):
        print(f"输出叫 {y} 的 {n} 个：最后补了一只反相器的 {k} 个" + (f"；例外是 {' '.join(odd)}" if odd else ""))
    return 0


def signature(c: dict) -> tuple:
    """和线名、大小无关的功能指纹：只看组合单元。输入输出按是否接在栅极、源漏来分。"""
    from lib import canon
    pins = [p for p in c["pins"] if p not in RAILS]
    driven = {n for f in c["fets"] for n in (f.d, f.s)}
    ins, outs = [p for p in pins if p not in driven], [p for p in pins if p in driven]
    s, t = Switch(c), [0] * len(outs)
    for k in range(1 << len(ins)):
        v = s.settle({p: k >> i & 1 for i, p in enumerate(ins)})
        for j, y in enumerate(outs):
            t[j] |= v[y] << k
    return len(ins), tuple(sorted(canon(x, len(ins)) for x in t)), len(c["fets"])


def main(argv: list[str]) -> int:
    if "--verify" in argv:
        return verify("--break" in argv)
    if "--outputs" in argv:
        return last_stage()
    if "--guess" in argv:
        from lib import load, ordinary
        L = load()
        known = {signature(read()[n]): n for n in reversed(list(L)) if L[n]["kind"] == "comb" and n in read() and (ordinary(L[n]) or L[n]["base"] in ("fa", "ha"))}
        for n, c in read(argv[argv.index("--guess") + 1]).items():
            print(f"{n}：{known.get(signature(c), '库里没有这样的')}")
        return 0
    where = HERE / "data/cells.txt"
    if "--file" in argv:
        k = argv.index("--file")
        where = argv[k + 1]
        argv = argv[:k] + argv[k + 2:]
    cells = read(where)
    for n in (a for a in argv if not a.startswith("-")):
        if n not in cells:
            sys.exit(f"没有 {n}")
        if "--truth" in argv:
            pins = [p for p in cells[n]["pins"] if p not in RAILS]
            driven = {x for f in cells[n]["fets"] for x in (f.d, f.s)}
            ins, outs = [p for p in pins if p not in driven], [p for p in pins if p in driven]
            s = Switch(cells[n])
            print(" ".join(ins) + "  |  " + " ".join(outs))
            for k in range(1 << len(ins)):
                v = s.settle({p: k >> i & 1 for i, p in enumerate(reversed(ins))})
                print(" ".join(str(v[p]).center(len(p)) for p in ins) + "  |  " + " ".join(("短路" if y in s.short else "悬空" if y in s.float else str(v[y])).center(len(y)) for y in outs))
        else:
            print(show(n, cells[n]))
    if not argv:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
