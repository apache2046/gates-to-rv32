"""从一行棍棒图画出一个单元的版图。

棍棒图从左到右写，一格一样东西：
    [a]        一对晶体管，上面 P 管、下面 N 管，栅极都接 a
    [g/gn]     P 管的栅极接 g，N 管的栅极接 gn
    y          源漏上的接触，P 管和 N 管都接到 y；  p/n 两边接不同的线；  V 是电源（上）和地（下）
    -          串联的两只管子中间，不用接触；  -/n 只有 N 管那边有接触
    [./g]      只有 N 管，上面空着；  [g/.] 只有 P 管
    ||         扩散区断开，后面重新开始
    [a:0.42,0.64]   这一对的宽度：N 管 0.42 µm，P 管 0.64 µm；不写就用单元自己的默认值
    >0.04      后面的东西往右让 0.04 µm，给布线多留点地方

例：库里的二输入与非门        V [a] y/- [b] V/y
读出来：P 管  电源-[a]-y-[b]-电源，两只并联；N 管  地-[a]-（中间点）-[b]-y，两只串联。

place() 按设计规则允许的最小间距算出每样东西的坐标；route() 交给 route.cpp 把同名的接起来；
finish() 补上阱、注入、接触层，得到能写进 GDS 的图形。长度在程序里都是 nm 的整数。
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SITE, ROW = 460, 2720                                   # 和 sky130_fd_sc_hd 一样的格宽、行高
N0, P1 = 235, 2485                                       # N 管扩散区的下沿，P 管扩散区的上沿，也照着库里的来
TIGHT, SERIES, BREAK, FIRST = 210, 360, 520, 270         # 接触到栅极，栅极到栅极（中间没有接触），断开时接触到接触，左边界到第一个接触
CUT = 170                                                # 接触孔的边长
STRAP = 95                                               # 源漏上那条 li1 的半宽。栅极落在 20 nm 的格子上，接触孔正好在两格中间，所以两边各宽 10
SUPPLY = {"P": "VPWR", "N": "VGND"}
NPC = (975, 1345)                                        # npc 的一条带子，和库里的单元同样高，从左边界到右边界，挨着放就接成一条
OLD_NPC = False                                          # True：照第一版那样把 npc 画错，给检查程序当故意弄坏的样品
LAYER = {"nwell": (64, 20), "diff": (65, 20), "poly": (66, 20), "licon1": (66, 44), "li1": (67, 20), "mcon": (67, 44), "met1": (68, 20),
         "nsdm": (93, 44), "psdm": (94, 20), "npc": (95, 20), "hvtp": (78, 44), "bound": (235, 4), "sc": (81, 4)}


def parse(text: str, wn: int, wp: int) -> list[tuple]:
    """→ [("gate", P 网, N 网, wn, wp) | ("tap", P 网或 None, N 网或 None) | ("gap",) | ("move", nm)]"""
    out = []
    for t in text.split():
        if t == "||":
            out.append(("gap",))
        elif t[0] == ">":
            out.append(("move", round(float(t[1:]) * 1000)))
        elif t[0] == "[":
            m = re.fullmatch(r"\[([^:\]]+)(?::([\d.]+),([\d.]+))?\]", t)
            if not m:
                raise ValueError(f"看不懂 {t}")
            p, _, n = m[1].partition("/")
            out.append(("gate", p, n or p, round(float(m[2]) * 1000) if m[2] else wn, round(float(m[3]) * 1000) if m[3] else wp))
        else:
            p, _, n = t.partition("/")
            n = n or p
            out.append(("tap", None if p == "-" else SUPPLY["P"] if p == "V" else p, None if n == "-" else SUPPLY["N"] if n == "V" else n))
    return out


class Cell:
    def __init__(self, name: str, stick: str, pins: dict, wn: float = 0.42, wp: float = 0.64, sites: int = 0, trunks: dict | None = None, seed: int = 1, iters: int = 80, dont: dict | None = None,
                 middle: tuple = (640, 1800), poly_cost: float = 1.4, press: tuple = (1.25, 1.0), note: str = ""):
        """pins：{名字: "in" | "out" | "tri"}；trunks：{网: y（nm）}，横贯整个单元的 met1；sites：给定宽度，0 就用最窄的；dont：{网: [不许用的层]}"""
        self.name, self.stick, self.pins, self.note = name, stick, dict(pins), note
        self.seed, self.iters, self.dont, self.middle, self.poly_cost = seed, iters, dont or {}, middle, poly_cost
        self.press = press
        self.trunks = dict(trunks or {})
        self.items = parse(stick, round(wn * 1000), round(wp * 1000))
        self.place(sites)
        self.wires: list[tuple] = []

    # ───────────── 摆 ─────────────
    def place(self, sites: int) -> None:
        x, last = 0, None
        self.gates, self.taps, strips, strip = [], [], [], []
        for it in self.items:
            if it[0] == "move":
                x += it[1]
                continue
            if it[0] == "gap":
                strips.append(strip)
                strip, last = [], "gap"
                continue
            if last is None:
                x += FIRST
            elif last == "gap":
                x += BREAK
            elif it[0] == "gate" and last == "tap" or it[0] == "tap" and last == "gate":
                x += SERIES // 2 if (it[0] == "tap" and it[1] is None and it[2] is None) or (last == "tap" and strip[-1][1] is None and strip[-1][2] is None) else TIGHT
            else:
                raise ValueError(f"{self.name}：{it} 前面应当是栅极和接触交替")
            last = it[0]
            strip.append((it[0], *it[1:], x))
        strips.append(strip)
        self.strips = strips
        self.least = x + FIRST
        self.sites = max(sites, -(-self.least // SITE))
        self.width = self.sites * SITE
        shift = (self.width - self.least) // 2 // 20 * 20             # 多出来的宽度两边平分，仍在格子上
        self.strips = [[(*t[:-1], t[-1] + shift) for t in s] for s in strips]
        self.devices, self.diff, self.contacts = [], [], []
        for s in self.strips:
            for side in "NP":
                have = lambda t: (t[2] if side == "N" else t[1]) != "."
                net_of = lambda q: q[2] if side == "N" else q[1]
                run: list = []
                for t in s + [None]:                                  # 一段连续的扩散区：中间没有缺管子的地方
                    if t is not None and (t[0] == "tap" or have(t)):
                        run.append(t)
                        continue
                    self.piece(side, run, net_of)
                    run = []
        self.nets = sorted({d[k] for d in self.devices for k in "gds"} | set(self.pins))

    def piece(self, side: str, run: list, net_of) -> None:
        g = [t for t in run if t[0] == "gate"]
        if not g:
            return
        while run[0][0] == "tap" and run[1][0] == "tap":
            run.pop(0)
        edge0, edge1 = run[0][-1] - CUT // 2 - 40, run[-1][-1] + CUT // 2 + 40
        wide = lambda t: t[3] if side == "N" else t[4]

        def step(a, b):
            """两只管子宽度不同，扩散区要在中间变宽：窄的那只栅极外面只留 75，宽的那边就有 250 可以伸出去（规则 poly.7）。所以这两根栅极至少要隔 0.48"""
            return (a[-1] + b[-1]) // 2 if wide(a) == wide(b) else a[-1] + 150 if wide(a) < wide(b) else b[-1] - 150
        cuts = [edge0] + [step(a, b) for a, b in zip(g, g[1:])] + [edge1]
        for k, t in enumerate(g):
            w = wide(t)
            i = run.index(t)
            y = (N0, N0 + w) if side == "N" else (P1 - w, P1)
            self.devices.append({"side": side, "g": net_of(t), "d": self.node(run[i - 1], side), "s": self.node(run[i + 1], side), "w": w, "x": t[-1], "y": y, "ends": (edge0, edge1)})
            self.diff.append((side, cuts[k], y[0], cuts[k + 1], y[1]))
        for q in run:
            if q[0] == "tap" and net_of(q) is not None:
                self.contacts.append((side, net_of(q), q[-1], min(t[3] if side == "N" else t[4] for t in (g[i] for i in sorted(range(len(g)), key=lambda i: abs(g[i][-1] - q[-1]))[:2]) if abs(t[-1] - q[-1]) < 600)))

    @staticmethod
    def node(tap: tuple, side: str) -> str:
        n = tap[1] if side == "P" else tap[2]
        return n if n is not None else f"{side.lower()}{tap[-1]}"

    # ───────────── 布 ─────────────
    def cuts_of(self, side: str, w: int) -> list[int]:
        """接触孔的下沿们。离轨道留够 li1 的间距，孔上下的扩散区至少包 60。"""
        ys, y = [], 335
        while y + CUT + 60 <= N0 + w:
            ys.append(y)
            y += 340
        return ys if side == "N" else [ROW - y - CUT for y in ys]

    def fixed(self) -> list[tuple]:
        """布线以前就有的图形：(层, 网, 端号, 矩形)"""
        out, term = [], {}

        def new(net):
            term[net] = term.get(net, -1) + 1
            return term[net]
        for net, y in (("VGND", 0), ("VPWR", ROW)):
            t = new(net)
            out += [("li1", net, t, (0, y - 85, self.width, y + 85)), ("met1", net, t, (0, y - 240, self.width, y + 240))]
        for d in self.devices:
            y0, y1 = d["y"]
            t = new(d["g"])
            out.append(("poly", d["g"], t, (d["x"] - 75, y0 - 130, d["x"] + 75, y1 + 130)))
        for side, net, x, w in self.contacts:
            ys = self.cuts_of(side, w)
            a, b = min(ys) - 80, max(ys) + CUT + 80
            if net in SUPPLY.values():
                a, b = (0, b) if side == "N" else (a, ROW)
                out.append(("li1", net, 0, (x - STRAP, a, x + STRAP, b)))
            else:
                out.append(("li1", net, new(net), (x - STRAP, a, x + STRAP, b)))
        for net, y in self.trunks.items():
            out.append(("met1", net, new(net), (70, y - 70, self.width - 70, y + 70)))
        return out

    def route(self, quiet: bool = True) -> bool:
        fixed = self.fixed()
        nets = sorted({f[1] for f in fixed})                          # 串联管子中间的节点没有图形，不用布
        num = {n: k for k, n in enumerate(nets)}
        lay = {"poly": 0, "li1": 1, "met1": 2}
        o = [f"size {self.width} {ROW}", f"nets {len(num)}", f"seed {self.seed}", f"iters {self.iters}", f"cost 0 {self.poly_cost}", f"press {self.press[0]} {self.press[1]}"]
        for layer, net, t, r in fixed:
            o.append(f"fix {lay[layer]} {num.get(net, -1)} {t} " + " ".join(map(str, r)))
        o += [f"diff {a} {b} {c} {d} {s.lower()}" for s, a, b, c, d in self.diff]
        for d in self.devices:
            y0, y1 = d["y"]
            o.append(f"free {num[d['g']]} {d['x'] - 75} {y0 - 130 - (240 if d['side'] == 'P' else 0)} {d['x'] + 75} {y1 + 130 + (240 if d['side'] == 'N' else 0)}")
        o += [f"pin {num[n]} {self.middle[0]} {self.middle[1]}" for n in self.pins if n not in self.trunks and n not in SUPPLY.values()]
        o += [f"dont {num[n]} {lay[x]}" for n, ls in self.dont.items() for x in ls]
        p = subprocess.run([binary()], input="\n".join(o), capture_output=True, text=True)
        rows = [x.split() for x in p.stdout.split("\n") if x]
        done = next((r for r in rows if r[0] == "done"), None)
        if not done or p.stderr:
            raise RuntimeError(f"{self.name}：布线程序出错 {p.stderr[:300]} {done and [n for n, k in num.items() if str(k) == done[2]]}")
        self.left, self.rounds, self.length = int(done[1]), int(done[2]), float(done[3])
        self.wires = [(r[1], nets[int(r[2])], tuple(map(int, r[3:]))) for r in rows if r[0] == "rect"]
        self.clash = [(int(r[1]), nets[int(r[2])], int(r[3]), int(r[4])) for r in rows if r[0] == "clash"]
        if not quiet:
            print(f"{self.name}：{self.sites} 格，还撞 {self.left} 处，{self.rounds} 轮，线长 {self.length} µm")
        return self.left == 0

    # ───────────── 收尾 ─────────────
    def finish(self) -> dict[str, list]:
        """全部图形：{层: [(矩形, 网或 None)]}"""
        s: dict[str, list] = {k: [] for k in LAYER}
        for layer, net, _, r in self.fixed():
            s[layer].append((r, net))
        for layer, net, r in self.wires:
            s[layer].append((r, net))
        for side, net, x, w in self.contacts:
            s["licon1"] += [((x - 85, y, x + 85, y + CUT), net) for y in self.cuts_of(side, w)]
        for x in range(230, self.width, SITE):
            s["mcon"] += [((x - 85, y - 85, x + 85, y + 85), n) for y, n in ((0, "VGND"), (ROW, "VPWR"))]
        s["diff"] = [((a, b, c, d), None) for _, a, b, c, d in self.diff]
        for layer, space in (("licon1", 170), ("mcon", 190)):               # 同一根网上挨得太近的两个孔只留一个
            keep = []
            for r, n in s[layer]:
                if (r, n) not in keep and not any(m == n and touches(r, q, space - 1) for q, m in keep):
                    keep.append((r, n))
            s[layer] = keep
        for layer, space in (("li1", 170), ("met1", 140), ("poly", 210)):
            s[layer] = tidy(s[layer], space)
        s["li1"] = fatten(s["li1"], 56100, 170, self.width)
        s["met1"] = fatten(s["met1"], 83000, 140, self.width)
        s["npc"] = [(r, None) for r in self.npc([r for r, _ in s["licon1"]])]
        s["nwell"] = [((-190, 1305, self.width + 190, ROW + 190), None)]
        s["hvtp"] = [((0, 1250, self.width, ROW), None)]
        s["nsdm"] = [((0, -190, self.width, 1015), None)]
        p = [(a, b, c) for side, a, b, c, _ in self.diff if side == "P"]     # P 型注入要离多晶硅接触 110，所以下沿跟着扩散区起伏
        s["psdm"] = [((0, max(b for _, b, _ in p) - 125, self.width, ROW + 190), None)] + [((a - 125, b - 125, c + 125, ROW + 190), None) for a, b, c in p]
        s["bound"] = s["sc"] = [((0, 0, self.width, ROW), None)]
        return s

    def npc(self, cuts: list[tuple]) -> list[tuple]:
        """npc：多晶硅上的接触孔要它盖住，四边各 100；有源区上的接触孔离它至少 90。"""
        if OLD_NPC:                                                      # 第一版。两只管子合用的接触孔正好骑在两块有源区矩形的缝上，不在任何一块里面，就被当成了多晶硅上的
            cuts = [r for r in cuts if not any(a <= r[0] and r[2] <= c and b <= r[1] and r[3] <= d for _, a, b, c, d in self.diff)]
            return close([(a - 100, b - 100, c + 100, d + 100) for a, b, c, d in cuts], 270)
        poly = [r for r in cuts if not any(touches(r, d[1:], -1) for d in self.diff)]
        out = [(0, NPC[0], self.width, NPC[1])]                           # 一条带子，不在带子里的孔各伸出一截
        for a, b, c, d in poly:                                          # 伸出的部分离左右边界不到 270，就一直画到边界：库里的单元也是要么到边，要么离得够远，挨着放才不会夹出窄缝
            out.append((0 if a - 100 < 270 else a - 100, min(b - 100, NPC[0]), self.width if c + 100 > self.width - 270 else c + 100, max(d + 100, NPC[1])))
        return close(out, 270)

    def spice(self) -> str:
        """画版图之前的网表（只有管子）。"""
        kind = {"N": ("VNB", "sky130_fd_pr__nfet_01v8"), "P": ("VPB", "sky130_fd_pr__pfet_01v8_hvt")}
        t = [f".subckt {self.name} {' '.join(self.ports())}"]
        for k, d in enumerate(self.devices):
            b, m = kind[d["side"]]
            if d["side"] == "N" and d["w"] < 420:
                m = "sky130_fd_pr__special_nfet_01v8"
            t.append(f"X{k} {d['d']} {d['g']} {d['s']} {b} {m} w={d['w'] / 1000:g} l=0.15")
        return "\n".join(t + [".ends", ""])

    def ports(self) -> list[str]:
        return [*self.pins, "VGND", "VNB", "VPB", "VPWR"]


# ───────────── 对矩形的几样操作 ─────────────
def touches(a, b, gap: int = 0) -> bool:
    return a[0] <= b[2] + gap and b[0] <= a[2] + gap and a[1] <= b[3] + gap and b[1] <= a[3] + gap


def merge_lines(rects: list[tuple]) -> list[tuple]:
    """把一串重叠的小方块并成长条：先横着并，再竖着并，最后去掉被别人盖住的。"""
    for a, b in ((0, 1), (1, 0)):
        rows: dict[tuple, list] = {}
        for r in set(rects):
            rows.setdefault((r[b], r[b + 2]), []).append((r[a], r[a + 2]))
        rects = []
        for (lo, hi), runs in rows.items():
            runs.sort()
            cur = list(runs[0])
            for x0, x1 in runs[1:] + [(1 << 30, 1 << 30)]:
                if x0 <= cur[1]:
                    cur[1] = max(cur[1], x1)
                else:
                    rects.append((cur[0], lo, cur[1], hi) if a == 0 else (lo, cur[0], hi, cur[1]))
                    cur = [x0, x1]
    rects = sorted(set(rects), key=lambda r: -(r[2] - r[0]) * (r[3] - r[1]))
    out = []
    for r in rects:
        if not any(q[0] <= r[0] and q[1] <= r[1] and q[2] >= r[2] and q[3] >= r[3] for q in out):
            out.append(r)
    return out


def close(rects: list[tuple], gap: int) -> list[tuple]:
    """两块之间的缝窄于 gap，就把缝填上。"""
    rects = merge_lines(rects)
    for _ in range(4):
        new = []
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                x0, x1, y0, y1 = max(a[0], b[0]), min(a[2], b[2]), max(a[1], b[1]), min(a[3], b[3])
                if x1 > x0 and 0 < y0 - y1 < gap:
                    new.append((x0, y1, x1, y0))
                elif y1 > y0 and 0 < x0 - x1 < gap:
                    new.append((x1, y0, x0, y1))
                elif 0 <= x0 - x1 < gap and 0 <= y0 - y1 < gap and (x0 - x1) ** 2 + (y0 - y1) ** 2 < gap * gap:
                    new.append((min(x1, x0), min(y1, y0), max(x1, x0), max(y1, y0)))
        new = [r for r in new if r[2] > r[0] and r[3] > r[1] and not any(q[0] <= r[0] and q[1] <= r[1] and q[2] >= r[2] and q[3] >= r[3] for q in rects)]
        if not new:
            break
        rects = merge_lines(rects + new)
    return rects


def tidy(shapes: list[tuple], space: int) -> list[tuple]:
    """同一根网自己的凹口也不许窄于最小间距：填平。"""
    nets: dict = {}
    for r, n in shapes:
        nets.setdefault(n, []).append(r)
    out = []
    for n, rs in nets.items():
        others = [r for r, m in shapes if m != n]
        good = close(rs, space)
        base = merge_lines(rs)
        for r in good:
            if r in base or not any(touches((r[0] - space + 1, r[1] - space + 1, r[2] + space - 1, r[3] + space - 1), q) for q in others):
                out.append((r, n))
    return out


def groups(rects: list[tuple]) -> list[list[tuple]]:
    left, out = list(rects), []
    while left:
        g, k = [left.pop()], 0
        while k < len(g):
            hit = [r for r in left if touches(g[k], r)]
            left = [r for r in left if r not in hit]
            g += hit
            k += 1
        out.append(g)
    return out


def area(rects: list[tuple]) -> int:
    ys = sorted({v for r in rects for v in (r[1], r[3])})
    total = 0
    for a, b in zip(ys, ys[1:]):
        end = None
        for x0, x1 in sorted((r[0], r[2]) for r in rects if r[1] <= a and r[3] >= b):
            total += (b - a) * (x1 - x0 if end is None or x0 > end else max(0, x1 - end))
            end = x1 if end is None else max(end, x1)
    return total


def fatten(shapes: list[tuple], least: int, space: int, width: int) -> list[tuple]:
    """面积不够最小面积的孤岛，朝有空的方向拉长。"""
    nets: dict = {}
    for r, n in shapes:
        nets.setdefault(n, []).append(r)
    out = list(shapes)
    for n, rs in nets.items():
        for g in groups(rs):
            short = least - area(g)
            if short <= 0:
                continue
            x0, y0, x1, y1 = min(r[0] for r in g), min(r[1] for r in g), max(r[2] for r in g), max(r[3] for r in g)
            others = [r for r, m in out if m != n]
            for box in ([(x0 - d, y0, x1 + e, y1) for d, e in _splits(short, y1 - y0)] + [(x0, y0 - d, x1, y1 + e) for d, e in _splits(short, x1 - x0)]):
                if box[0] >= space // 2 and box[2] <= width - space // 2 and not any(touches((box[0] - space + 1, box[1] - space + 1, box[2] + space - 1, box[3] + space - 1), q) for q in others):
                    out.append((box, n))
                    break
    return out


def _splits(short: int, side: int):
    need = -(-short // side // 5) * 5 + 5
    return [(need * k // 8 // 5 * 5, need - need * k // 8 // 5 * 5) for k in (4, 3, 5, 2, 6, 1, 7, 0, 8)]


_LOCK = threading.Lock()


def binary() -> str:
    """布线程序；源文件改过就重新编译。几个线程一起来时，只有一个去编译。"""
    src, exe = HERE / "route.cpp", BUILD / "route"
    with _LOCK:
        if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
            BUILD.mkdir(exist_ok=True)
            tmp = exe.with_name(f"route.{os.getpid()}")
            subprocess.run(["c++", "-O3", "-std=c++17", "-o", str(tmp), str(src)], check=True)
            tmp.replace(exe)
    return str(exe)


if __name__ == "__main__":
    c = Cell("nand2_try", " ".join(sys.argv[1:]) or "V [a] y/- [b] V/y", {"a": "in", "b": "in", "y": "out"}, 0.65, 1.0)
    c.route(quiet=False)
