"""自己的摆法：先给每个单元一个愿望（第几行、靠哪一位），再用局部搜索和真实线长下的时序慢慢改好。

    b = Block(m, rows=10, sites=126)              一块多少行、每行多少格；引脚的位置和 pnr.py 用的一样
    b.by_bits()                                   起点：一级逻辑占一行，左右按位排。没有明显的“位”时用 b.by_flow()，或者自己写 b.wish = {实例: (行, 格, 0)} 再 b.start()
    b.tune(rounds=8)                              一轮：慢的线加权 → 搜索 → 换大小号、换脚 → 再搜索；留下最好的一轮
    r = pnr.run(b.case("名字"))                    照这个摆法布线、提取、算时序

所有估算里，线的电容按半周长算：每 µm 0.17 fF，加上 1 µm 的零头。和布完线提取的比过二十几块小版图，延迟只差 1% 到 6%。
时序每次都从头算，一两千个单元以内够用；几万个单元时 tune 会很慢，要么分块，要么只搜索不换大小号。
"""
from __future__ import annotations

import copy
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cellnet as C  # noqa: E402
import judge as J  # noqa: E402
import pnr  # noqa: E402
import netsta  # noqa: E402
import pdks  # noqa: E402
from pnr import EDGE, EX, ROW, SITE, widths  # noqa: E402

BIN = J.WORK / "place"
CAP = 0.17e-3                                        # 每 µm 线多少 pF
_pins: dict = {}
_same: dict = {}


def binary() -> str:
    src = HERE / "place.cpp"
    if not BIN.exists() or BIN.stat().st_mtime < src.stat().st_mtime:
        BIN.parent.mkdir(parents=True, exist_ok=True)
        tmp = BIN.with_name(f"place.{__import__('os').getpid()}")
        subprocess.run(["c++", "-O3", "-std=c++17", "-o", str(tmp), str(src)], check=True)
        tmp.replace(BIN)
    return str(BIN)


def lef_pins() -> dict:
    """每个单元每只脚的中心（最大的那块金属），µm，从单元左下角算起。"""
    if not _pins:
        for f in (pnr.ref() / "lef").glob("*.lef"):
            for m in re.finditer(r"^MACRO (\S+)\n(.*?)^END \1", f.read_text(encoding="utf-8"), re.M | re.S):
                pins = {}
                for q in re.finditer(r"^  PIN (\S+)\n(.*?)^  END \1", m[2], re.M | re.S):
                    box = [[float(v) for v in r] for r in re.findall(r"RECT\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)", q[2])]
                    if box and q[1] not in ("VPWR", "VGND", "VPB", "VNB"):
                        x0, y0, x1, y1 = max(box, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
                        pins[q[1]] = ((x0 + x1) / 2, (y0 + y1) / 2)
                _pins[m[1]] = pins
    return _pins


def taps(rows: int, sites: int, macros=()) -> list[tuple[int, int]]:
    """井抽头（和宏）占了哪几格：问 OpenROAD 一次，记下来。"""
    tag = f"{rows}x{sites}" + ("_" + str(abs(__import__("zlib").crc32(repr(macros).encode()))) if macros else "")
    f = J.WORK / "taps" / f"{tag}.txt"
    if not f.exists():
        d = f.with_suffix("")
        d.mkdir(parents=True, exist_ok=True)
        n = C.Net("one", a=("input", 1), y=("output", 1))
        n.y[0] = n.inv_1(n.a[0])
        m = n.module()
        C.write(m, d / "net.v")
        t = pnr.script({"net": m, "rows": rows, "sites": sites, "period": 1000, "macros": []}, m)
        (d / "run.tcl").write_text("\n".join(t[:t.index("# AFTER_TAPS")] + ["write_def taps.def", "exit"]) + "\n", encoding="utf-8")
        pnr.openroad(d)
        got = re.findall(r"tapvpwrvgnd_1 .*?\( (\d+) (\d+) \)", (d / "taps.def").read_text(encoding="utf-8"))
        f.write_text("".join(f"{round((int(y) / 1000 - EDGE) / ROW)} {round((int(x) / 1000 - EX) / SITE)}\n" for x, y in got), encoding="utf-8")
    return [tuple(map(int, x.split())) for x in f.read_text(encoding="utf-8").split("\n") if x]


def same_pins() -> dict:
    """哪几个输入可以对调而功能不变：在每个单元的真值表上试出来的。"""
    if _same:
        return _same
    out = _same
    for c in C.library()["cells"]:
        if c["kind"] != "comb" or c["base"] in out:
            continue
        ins = [q["name"] for q in c["pins"] if q["direction"] == "input"]
        outs = [q["name"] for q in c["pins"] if q["direction"] == "output"]
        if len(ins) > 5 or not outs:
            continue
        n = 1 << len(ins)
        mask = (1 << n) - 1
        def table(order):
            m = {"ports": {**{q: {"direction": "input", "bits": [i]} for i, q in enumerate(ins)}, **{"o" + q: {"direction": "output", "bits": [90 + i]} for i, q in enumerate(outs)}},
                 "cells": {"u": {"type": c["name"], "connections": {**{q: [order[i]] for i, q in enumerate(ins)}, **{q: [90 + i] for i, q in enumerate(outs)}}}}}
            return J.value(m, {q: [sum(((v >> i) & 1) << v for v in range(n))] for i, q in enumerate(ins)}, mask)
        try:
            ref = table(list(range(len(ins))))
        except Exception:                             # noqa: BLE001  功能写得太特别的，不管
            continue
        for i in range(len(ins)):
            for j in range(len(ins)):
                if i != j:
                    o = list(range(len(ins)))
                    o[i], o[j] = j, i
                    if table(o) == ref:
                        out.setdefault(c["base"], {}).setdefault(ins[i], []).append(ins[j])
        out.setdefault(c["base"], {})
    return out


class WireSta(netsta.Sta):
    """课程自己的时序程序，每根线多加上连线的电容。"""
    extra: dict = {}

    def _load(self):
        super()._load()
        for b, c in self.extra.items():
            if b in self.net:
                self.net[b].cap += c


class Block:
    def __init__(self, m: dict, rows: int, sites: int, pins: dict | None = None, clock: str | None = None, fixed: dict | None = None):
        """fixed：钉住不动的单元，{实例: (行, 格, 翻不翻)}。"""
        self.m, self.rows, self.sites, self.clock = copy.deepcopy(m), rows, sites, clock
        self.side = pins or pnr.datapath_pins(m, clock)
        self.fixed = dict(fixed or {})
        self.names = [i for i in self.m["cells"] if i not in self.fixed]
        self.at, self.weight, self.ports, self.wish = dict(self.fixed), {}, {}, {}
        where = {pnr.bit(k, i, len(p["bits"])): b for k, p in self.m["ports"].items() for i, b in enumerate(p["bits"])}
        for n, (x, y, _) in pnr.pin_xy(self.side, sites * SITE, rows * ROW).items():
            self.ports.setdefault(where[n], []).append((x - EX, y - EDGE))
        self.taps = taps(rows, sites)
        self.blocked = list(self.taps)
        for i, (r, s, mir) in self.fixed.items():
            self.blocked += [(r, x) for x in range(s, s + self.width(i))]
            for q, (b,) in self.m["cells"][i]["connections"].items():
                if isinstance(b, int) and q in lef_pins()[self.m["cells"][i]["type"]]:
                    self.ports.setdefault(b, []).append(self.pin(i, q))

    def width(self, inst: str) -> int:
        return widths()[self.m["cells"][inst]["type"]]

    def filling(self) -> float:
        return sum(self.width(i) for i in self.names) / (self.rows * self.sites - len(self.blocked))

    def pin(self, i: str, q: str) -> tuple[float, float]:
        r, s, mir = self.at[i]
        dx, dy = lef_pins()[self.m["cells"][i]["type"]][q]
        return s * SITE + (self.width(i) * SITE - dx if mir else dx), r * ROW + (ROW - dy if r % 2 else dy)

    # ── 起点 ──
    def bits_levels(self) -> tuple[dict, dict, int]:
        """每个单元属于第几位、第几级：往前找，用到的最高那一位输入就是它的位；直接产生输出的，归到那一位输出。"""
        outs = lambda c: C.OUTS[pdks.short_of(C.PDK, c["type"])]
        drv = {c["connections"][q][0]: i for i, c in self.m["cells"].items() for q in outs(c) if q in c["connections"]}
        ins = {k: p["bits"] for k, p in self.m["ports"].items() if p["direction"] == "input" and k != self.clock}
        n = max(len(b) for b in ins.values())
        bit = {b: i * n // len(bits) for bits in ins.values() for i, b in enumerate(bits)}
        hi, lev = {}, {}
        order, seen = [], set()
        for start in self.m["cells"]:                                     # 先序深度优先，不用递归
            stack = [(start, 0)]
            while stack:
                i, done = stack.pop()
                if done:
                    order.append(i)
                    continue
                if i in seen:
                    continue
                seen.add(i)
                stack.append((i, 1))
                c = self.m["cells"][i]
                stack += [(drv[b], 0) for q, (b,) in c["connections"].items() if q not in outs(c) and b in drv and drv[b] not in seen]
        for i in order:
            c = self.m["cells"][i]
            best, l = 0, 0
            for q, (b,) in c["connections"].items():
                if q in outs(c):
                    continue
                if b in bit:
                    best = max(best, bit[b])
                elif b in drv:
                    best, l = max(best, hi.get(drv[b], 0)), max(l, lev.get(drv[b], 0))
            hi[i], lev[i] = best, l + 1
        for k, p in self.m["ports"].items():
            if p["direction"] == "output":
                for j, b in enumerate(p["bits"]):
                    if b in drv:
                        hi[drv[b]], lev[drv[b]] = min(j * n // max(1, len(p["bits"]) - 1 if len(p["bits"]) == n + 1 else len(p["bits"])), n - 1), 99
        return hi, lev, n

    def by_bits(self) -> None:
        """逻辑一级一级从上（输入）排到下（输出），一行排满换下一行；行里按位，第 0 位在右。"""
        hi, lev, n = self.bits_levels()
        room = {r: self.sites - sum(b[0] == r for b in self.blocked) for r in range(self.rows)}
        spare = sum(room.values()) - sum(self.width(i) for i in self.names)
        row, used = self.rows - 1, 0
        for i in sorted(self.names, key=lambda i: lev[i]):
            w = self.width(i)
            if used + w > room[row] - spare / self.rows and row > 0:
                row, used = row - 1, 0
            self.wish[i] = (row, max(0.0, self.sites * (1 - (hi[i] + 0.5) / n) - w / 2), 0)
            used += w
        self.start()

    def start(self) -> None:
        """按愿望放一次，不搜索。"""
        self._run(self.wish, 0, 1, 1, 1)

    def by_flow(self, rounds=60):
        """另一种起点，给看不出“位”的网表：每个单元放在和它相连的单元、引脚的中间，再摊匀。"""
        nets, w, h = self.nets(), self.sites * SITE, self.rows * ROW
        pos = {i: [w / 2, h / 2] for i in self.names}
        mine = {}
        for b, pins in nets.items():
            for k, _ in pins:
                mine.setdefault(self.names[k], []).append(b)
        for _ in range(rounds):
            mid = {b: [sum(v) / len(v) for v in zip(*([pos[self.names[k]] for k, _ in pins] + [list(q) for q in self.ports.get(b, [])] * 3))] for b, pins in nets.items()}
            pos = {i: [sum(mid[b][d] for b in mine[i]) / len(mine[i]) for d in (0, 1)] for i in self.names}
        order = sorted(self.names, key=lambda i: pos[i][1])                    # 按高低摊到每一行，行里再按左右摊开
        total, used, rows = sum(self.width(i) for i in self.names), 0, {}
        for i in order:
            rows.setdefault(min(self.rows - 1, int(used / total * self.rows)), []).append(i)
            used += self.width(i)
        self.wish = {}
        for r, group in rows.items():
            group.sort(key=lambda i: pos[i][0])
            free, x = self.sites - sum(self.width(i) for i in group), 0
            for i in group:
                self.wish[i] = (r, max(0.0, x), 0)
                x += self.width(i) + free / len(group)
        self.start()

    # ── 局部搜索 ──
    def nets(self):
        out = {}
        for k, i in enumerate(self.names):
            for q, (b,) in self.m["cells"][i]["connections"].items():
                if isinstance(b, int):
                    out.setdefault(b, []).append((k, q))
        return out

    def _run(self, wish, moves, t0, t1, seed, vx=1.0, vy=1.0):
        nets = self.nets()
        num = {b: k for k, b in enumerate(nets)}
        t = [f"{self.rows} {self.sites} {len(self.names)} {len(num)} {len(self.blocked)} {moves} {t0} {t1} {seed} {vx} {vy}"] + [f"{r} {s}" for r, s in self.blocked]
        for i in self.names:
            c = self.m["cells"][i]
            pins = [(num[b], *lef_pins()[c["type"]][q]) for q, (b,) in c["connections"].items() if isinstance(b, int)]
            r, x, mir = wish[i]
            t.append(f"{self.width(i)} {r} {x} {mir} {len(pins)} " + " ".join(f"{a} {x:.3f} {y:.3f}" for a, x, y in pins))
        for b in nets:
            p = self.ports.get(b, [])
            t.append(f"{self.weight.get(b, 1.0):.4f} {len(p)} " + " ".join(f"{x:.3f} {y:.3f}" for x, y in p))
        r = subprocess.run([binary()], input="\n".join(t), capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr)
        self.at = {**self.fixed, **{i: tuple(map(int, line.split())) for i, line in zip(self.names, r.stdout.split("\n"))}}
        return tuple(map(float, r.stderr.split()))

    def search(self, moves=4_000_000, t0=6.0, t1=0.05, seed=1, vx=1.0, vy=1.0):
        return self._run(self.at or self.wish, moves, t0, t1, seed, vx, vy)

    # ── 时序 ──
    def spans(self) -> dict:
        """每根线的半周长，µm。"""
        out = {}
        for b, pins in self.nets().items():
            xy = list(self.ports.get(b, [])) + [self.pin(self.names[k], q) for k, q in pins]
            out[b] = max(x for x, _ in xy) - min(x for x, _ in xy) + max(y for _, y in xy) - min(y for _, y in xy)
        return out

    def sta(self) -> WireSta:
        WireSta.extra = {b: CAP * (s + 1.0) for b, s in self.spans().items()}
        return WireSta(self.m, C.library(), C.PDK, self.clock or "clk")

    def delay(self) -> float:
        return self.sta().endpoints()[0]["need"]

    def wire(self) -> float:
        return sum(self.spans().values())

    def reweigh(self, sharp=6.0, top=8.0, keep=0.5):
        """越慢的路上的线，拉得越紧：从终点往回推每根线还富余多少，富余越少权重越大。"""
        s = self.sta()
        ends = s.endpoints()
        worst = ends[0]["need"]
        need = {}                                     # 最晚什么时候要到，从后往前推
        for e in ends:
            need[(e["net"], e["edge"])] = min(need.get((e["net"], e["edge"]), 1e9), worst / 1000)
        order = sorted(range(len(s.cells)), key=lambda i: -max((x for b in s.cells[i][2].values() if b in s.net for x in s.net[b].at if x is not None), default=0))
        for i in order:
            _, c, k = s.cells[i]
            for a in c["arcs"]:
                o, q = k.get(a["pin"]), k.get(a["related_pin"])
                if o not in s.net or q not in s.net:
                    continue
                dst, src = s.net[o], s.net[q]
                for out, tab in enumerate(("cell_rise", "cell_fall")):
                    if tab not in a["tables"] or (o, out) not in need:
                        continue
                    d = netsta._at_load(a["tables"][tab], dst.cap)
                    for e in netsta._in_edges(a, out):
                        if src.at[e] is not None:
                            need[(q, e)] = min(need.get((q, e), 1e9), need[(o, out)] - netsta._on(d, src.slew[e]))
        for b, net in s.net.items():
            sl = min((need[(b, e)] - net.at[e] for e in (0, 1) if (b, e) in need and net.at[e] is not None), default=worst / 1000)
            crit = max(0.0, 1 - max(0.0, sl) / (worst / 1000))
            self.weight[b] = keep * self.weight.get(b, 1.0) + (1 - keep) * (1 + top * crit ** sharp)
        return worst

    def score(self, s=None):
        """软一点的“最慢”：第二慢、第三慢的路变快也算数，免得卡在一条路上。"""
        ends = (s or self.sta()).endpoints()
        top = ends[0]["need"]
        return top * sum((e["need"] / top) ** 24 for e in ends) ** (1 / 24)

    def resize(self, steps=8, full=0.985, paths=4):
        """贪心：在最慢的几条路上，试着换大小号，或者把来得晚的信号换到更快的那只等价的脚上。负载里算上了线。"""
        for _ in range(steps):
            s = self.sta()
            best, pick, seen = self.score(s), None, set()
            start, was = best, self.filling()
            for e in s.endpoints()[:paths]:
                for st in s.path(e)["steps"]:
                    if (st["inst"], st["in"]) in seen:
                        continue
                    seen.add((st["inst"], st["in"]))
                    c = self.m["cells"][st["inst"]]
                    k = c["connections"]
                    base = C.INFO[c["type"]]["base"]
                    for other in same_pins().get(base, {}).get(st["in"], ()):
                        k[st["in"]], k[other] = k[other], k[st["in"]]
                        d = self.score()
                        if d < best - 0.2:
                            best, pick = d, (st["inst"], (st["in"], other))
                        k[st["in"]], k[other] = k[other], k[st["in"]]
                    row = J.SIZES.get(base, [])
                    if c["type"] not in row:
                        continue
                    q, old = row.index(c["type"]), c["type"]
                    for x in (q - 1, q + 1, q + 2):
                        if 0 <= x < len(row):
                            c["type"] = row[x]
                            if self.filling() <= max(full, was):
                                d = self.score()
                                if d < best - 0.2:
                                    best, pick = d, (st["inst"], row[x])
                            c["type"] = old
            if not pick:
                return False
            c = self.m["cells"][pick[0]]
            if isinstance(pick[1], tuple):
                x, y = pick[1]
                c["connections"][x], c["connections"][y] = c["connections"][y], c["connections"][x]
            else:
                c["type"] = pick[1]
        return True

    def shrink(self, limit):
        """大得没有必要的单元换回小号，只要延迟不超过 limit。"""
        n = 0
        for i in self.names:
            c = self.m["cells"][i]
            base = C.INFO[c["type"]]["base"]
            row = J.SIZES.get(base, [])
            if c["type"] not in row:
                continue
            for x in row[:row.index(c["type"])]:
                if widths()[x] < widths()[c["type"]]:
                    old, c["type"] = c["type"], x
                    if self.delay() <= limit:
                        n += 1
                        break
                    c["type"] = old
        return n

    def tune(self, rounds=8, moves=3_000_000, seed=1, full=0.985, log=None, sharp=6.0, top=8.0, vx=1.0, vy=1.0, steps=10, paths=4, hot=6.0):
        best = (1e9, None, None)
        for k in range(rounds):
            self.reweigh(sharp, top)
            self.search(moves, hot * 0.7 ** k + 0.3, 0.05, seed * 100 + k, vx, vy)
            kept = copy.deepcopy(self.m), dict(self.at)
            self.resize(steps, full, paths)
            try:
                self._run(self.at, moves // 3, 0.6, 0.05, seed * 100 + k + 50, vx, vy)
            except RuntimeError:                      # 放大以后塞不下了，退回去
                self.m, self.at = kept
            if k > rounds // 2:
                self.shrink(self.delay() * 1.002)
                self._run(self.at, moves // 3, 0.5, 0.05, seed * 100 + k + 70, vx, vy)
            d = self.delay()
            if d < best[0]:
                best = (d, copy.deepcopy(self.m), dict(self.at))
            if log:
                log(k, d, sum(self.spans().values()), self.filling())
        d, self.m, self.at = best
        return d

    def case(self, name: str, period: float = 1000, **more) -> dict:
        orient = {(0, 0): "R0", (0, 1): "MY", (1, 0): "MX", (1, 1): "R180"}
        return {"name": name, "net": self.m, "rows": self.rows, "sites": self.sites, "period": period, "pins": self.side, "clock": self.clock,
                "place": {i: (s, r, orient[(r % 2, mir)]) for i, (r, s, mir) in self.at.items()}, **more}
