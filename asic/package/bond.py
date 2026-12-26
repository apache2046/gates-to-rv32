#!/usr/bin/env python3
"""打线图：裸片上的每个焊盘，用一根线接到封装的哪只脚。排一张、检查一张、弄错一张都在这里。

    python3 -B bond.py plan                 读 asic/chip/pads.csv 和 computer/pins.csv，排出打线表 build/bonds.csv
    python3 -B bond.py check build/bonds.csv     检查一张打线表。只看几何和网络，不管它是谁排的
    python3 -B bond.py break mirror         把排好的表照 bugs/diagrams.py 里的一种弄错，写到 build/bad_mirror.csv，再检查
    python3 -B bond.py breaks               八种都试一遍：每一种都必须被抓住，而且是被该抓它的那条规则抓住
    python3 -B bond.py sizes                同一圈焊盘，间距从 80 µm（引脚单元一个挨一个）放宽到现在这样：裸片多大，最窄的空隙多少
    python3 -B bond.py ring QFN-48 2.4 0.122     不读文件，自己造一圈焊盘（封装、裸片边长、焊盘间距，mm）；检查，打印 JSON
    python3 -B bond.py numbers              自己那张图的各项数字，JSON；网页上的数从这里来

打线表的每一行：焊盘的名字、网络、位置、开口，接到第几脚（EP 是底部焊盘），落点。单位 mm，原点在封装正中，从上往下看。
第一行 die 是裸片：线径（µm）、中心的位置、装进哪种封装，最后两列是宽和高。
"""
from __future__ import annotations

import copy
import csv
import json
import math
import sys
from dataclasses import dataclass, field

import shapes
from shapes import BALL, HERE, OUT, PACKAGES, QFN48, WIRE, B, Package

# 规则里用到的数。出处见 data/SOURCE.txt
GAP = 2.0            # 两根线之间的空隙，至少几倍线径                     [MIL2010] 3.2.2 a，S 级
NEAR = 0.127         # 离球这么近的一段（5 mil），另有一条宽一些的规定      [MIL2010] 3.2.2 a 的注
NEAR_GAP = 0.0254    #   那里只要 1 mil
AIM = 0.0025         # 打线机的落点误差                                   [UW-EQ]
LONGEST = 6.0        # 再长就要加价三成                                   [EP]
CLEAR = 0.50         # 打到底部焊盘上的线，落点离裸片的边至少这么远          [EPFL]
RIM = 0.15           # 离底部焊盘的边至少这么远，取
DOWN = 0.55          # 我们排的时候用的落点距离

RULES = {
    "网络": "每根线两头是同一个网络；每个焊盘、每只信号脚都有线",
    "交叉": "从上往下看，没有两根线交叉",
    "间距": "不同网络的两根线之间留出两倍线径；球的旁边留出 25.4 µm",
    "球": "球连同落点误差整个在开口里；两个球之间留出 25.4 µm",
    "长度": "一根线不超过 6 mm",
    "落点": "打到底部焊盘上的线，落点离裸片的边 0.5 mm 以上，也不能太靠焊盘的边",
}


@dataclass
class Wire:
    pad: str
    net: str
    x: float
    y: float
    open: float
    to: str = ""                                    # "12" 第 12 脚；"EP" 底部焊盘；"" 没有线
    tx: float = 0.0
    ty: float = 0.0
    side: str = ""                                  # 在裸片的哪一边：W S E N；不知道就空着

    @property
    def flat(self) -> float:                        # 俯视图上的长度
        return math.hypot(self.tx - self.x, self.ty - self.y)

    @property
    def length(self) -> float:                      # 连线弧一起算的长度
        return shapes.length(shapes.loop(self.x, self.y, self.tx, self.ty))

    @property
    def label(self) -> str:
        return f"{self.pad} → {'底部焊盘' if self.to == 'EP' else self.to + ' 脚' if self.to else '（没有线）'}"


@dataclass
class Diagram:
    wires: list[Wire]
    die: tuple[float, float]                        # 裸片的宽、高
    at: tuple[float, float] = (0.0, 0.0)            # 裸片中心在封装里的位置
    pkg: Package = QFN48
    d: float = WIRE                                 # 线径
    nets: dict[str, str] = field(default_factory=dict)      # 第几脚应当是哪个网络

    def side(self, w: Wire) -> str:
        """焊盘在裸片的哪一边。焊盘表里写着；没有写，就看离哪条边最近。"""
        if w.side:
            return w.side
        u, v = w.x - self.at[0], w.y - self.at[1]
        room = {"W": u + self.die[0] / 2, "E": self.die[0] / 2 - u, "S": v + self.die[1] / 2, "N": self.die[1] / 2 - v}
        return min(room, key=room.get)

    def angle(self, w: Wire) -> float:
        """和裸片边的垂直方向差多少度。0 度是直着出去。"""
        nx, ny = OUT[self.side(w)]
        return math.degrees(math.acos(max(-1.0, min(1.0, ((w.tx - w.x) * nx + (w.ty - w.y) * ny) / w.flat))))

    @property
    def bonded(self) -> list[Wire]:
        return [w for w in self.wires if w.to]


def role(net: str) -> str:
    """一根线的差事。29 脚的 +1V2_PLL 在板上隔着 100 Ω，给不了电流：画出来，但不算电源。"""
    return {"GND": "地", "+3V3": "引脚电源", "+1V2": "内核电源", "+1V2_PLL": "不算电源"}.get(net, "信号")


# ───────────────────────── 几何 ─────────────────────────
def point_line(p, a, b) -> float:
    """点到线段的距离。"""
    ux, uy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / (ux * ux + uy * uy)))
    return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)


def crossing(a, b, c, d) -> bool:
    def turn(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    return turn(a, b, c) * turn(a, b, d) < 0 and turn(c, d, a) * turn(c, d, b) < 0


def apart(a, b, c, d) -> float:
    """两条不相交的线段隔多远：最近的地方总在某一个端点上。"""
    return min(point_line(a, c, d), point_line(b, c, d), point_line(c, a, b), point_line(d, a, b))


def beyond(w: Wire, ball: float):
    """离开球 0.127 mm 以后的那一段（线很短时，从四成的地方算起）。"""
    t = min((ball / 2 + NEAR) / w.flat, 0.4)
    return (w.x + t * (w.tx - w.x), w.y + t * (w.ty - w.y)), (w.tx, w.ty)


# ───────────────────────── 排线 ─────────────────────────
def ring(pkg: Package, die: float, pitch: float, open_: float = 0.0658, edge: float = 0.105) -> list[dict]:
    """自己造一圈焊盘：每边和封装的脚一样多，再插进两个地。格式和 pads.csv 一样（µm，原点在裸片左下角）。"""
    nets = pin_nets(pkg)
    out, n = [dict(n=0, side="die", pin="", net="", board="", x=1000 * die, y=1000 * die, open="", cell="")], pkg.side
    for s, name in enumerate(("west", "south", "east", "north")):
        pins = [str(s * n + k + 1) for k in range(n)]
        pins = [p for p in pins if not (pkg is QFN48 and p == "24")]                         # 24 脚在芯片里是空的
        for g in (n // 4, 3 * n // 4 + 1):
            pins.insert(g, "EP")
        for k, p in enumerate(pins):
            a, m = ((len(pins) - 1) / 2 - k) * pitch, die / 2 - edge
            x, y = ((-m, a), (-a, -m), (m, -a), (a, m))[s]
            net = nets[p]
            out.append(dict(n=len(out), side=name, pin=p, net="VSS" if net == "GND" else net, board=net, x=1000 * (x + die / 2), y=1000 * (y + die / 2), open=1000 * open_, cell=""))
    return out


CORNER = 360.0                                       # µm：四角要放角单元和封口环，头一个焊盘的中心离角至少这么远（“整颗芯片”那一章的试验芯片就是这样）


def squeeze(rows: list[dict], pitch: float) -> list[dict]:
    """同一圈焊盘，间距换成 pitch（µm）：每一边的次序不变，裸片缩到刚好放得下。"""
    out = [dict(r) for r in rows]
    old = float(next(r for r in out if r["side"] == "die")["x"])
    size = 2 * CORNER + pitch * (max(sum(r["side"] == s for r in out) for s in ("west", "south", "east", "north")) - 1)
    for s, along, across in (("west", "y", "x"), ("south", "x", "y"), ("east", "y", "x"), ("north", "x", "y")):
        side = sorted((r for r in out if r["side"] == s), key=lambda r: float(r[along]))
        for k, r in enumerate(side):
            r[along] = CORNER + k * pitch
            if s in ("east", "north"):
                r[across] = size - (old - float(r[across]))
    for r in out:
        if r["side"] == "die":
            r["x"] = r["y"] = size
    return out


def pin_nets(pkg: Package = QFN48) -> dict[str, str]:
    """第几脚应当是哪个网络，"EP" 是底部焊盘。小电脑的 48 脚照 pins.csv（那里把底部焊盘记作 49）；别的封装是造出来的例子，第 3 脚就叫 P3。"""
    if pkg is QFN48:
        return {"EP" if r["pin"] == "49" else r["pin"]: r["net"] for r in shapes.rows(shapes.PINS)}
    return {"EP": "GND", **{str(n): f"P{n}" for n in range(1, pkg.leads + 1)}}


def plan(rows: list[dict], pkg: Package = QFN48, d: float = WIRE, nets: dict | None = None) -> Diagram:
    """焊盘表 → 打线图。信号和电源：直接拉到 pin 一列写的那只脚。地：打到底部焊盘上，方向挑离两边的线最远的那个。"""
    size = next(r for r in rows if r["side"] == "die")
    w, h = float(size["x"]) / 1000, float(size["y"]) / 1000
    dia = Diagram([], (w, h), pkg=pkg, d=d, nets=pin_nets(pkg) if nets is None else nets)
    for r in rows:
        if r["side"] != "die":
            ground = r["board"] == "GND"
            dia.wires.append(Wire(f"{r['net']}#{r['n']}" if ground else r["net"], r["board"], float(r["x"]) / 1000 - w / 2, float(r["y"]) / 1000 - h / 2, float(r["open"]) / 1000, side=r["side"][0].upper()))
            if not ground:
                x, y, _ = pkg.lead(int(r["pin"]))
                dia.wires[-1].to, dia.wires[-1].tx, dia.wires[-1].ty = r["pin"], x, y
    for p in dia.wires:
        if p.net == "GND":
            lean(dia, p)
    return dia


def lean(dia: Diagram, p: Wire) -> None:
    """给一个地焊盘找方向：从直着出去开始，每次偏一度，两边都试到 50 度，留下离别的线最远的那个。"""
    nx, ny = OUT[dia.side(p)]
    others = [beyond(w, BALL * dia.d) for w in dia.wires if w is not p and w.to]
    out = dia.die[0] / 2 + DOWN - abs(p.x) if nx else dia.die[1] / 2 + DOWN - abs(p.y)       # 往外走这么远
    best = -1.0
    for step in range(101):
        a = math.radians((step + 1) // 2 * (1 if step % 2 else -1))
        x, y = p.x + out * (nx - ny * math.tan(a)), p.y + out * (ny + nx * math.tan(a))
        me = beyond(Wire("", "", p.x, p.y, 0, "EP", x, y), BALL * dia.d)
        room = min((0.0 if crossing(*me, *o) else apart(*me, *o) for o in others), default=9.0)
        if room > best + 1e-9:
            best, p.to, p.tx, p.ty = room, "EP", x, y


# ───────────────────────── 检查 ─────────────────────────
@dataclass
class Fault:
    rule: str
    text: str
    wires: tuple                                    # 牵涉到哪几根线，画图时标红


@dataclass
class Report:
    faults: list[Fault]
    gap: float                                      # 最窄的空隙，mm
    gap_at: str
    ball_gap: float                                 # 最近的两个球之间

    def count(self) -> dict[str, int]:
        return {k: sum(f.rule == k for f in self.faults) for k in RULES}


def check(dia: Diagram) -> Report:
    bad, wires, ball = [], dia.bonded, BALL * dia.d
    # 网络
    for w in dia.wires:
        if not w.to:
            bad.append(Fault("网络", f"焊盘 {w.pad} 没有线", (w,)))
        elif dia.nets[w.to] != w.net:
            bad.append(Fault("网络", f"{w.label}：焊盘是 {w.net}，脚是 {dia.nets[w.to]}", (w,)))
    used = {w.to for w in wires}
    bad += [Fault("网络", f"第 {n} 脚（{net}）没有线", ()) for n, net in dia.nets.items() if n not in used and role(net) == "信号"]
    # 两根线之间
    worst, balls = (9.0, ""), 9.0
    for i, a in enumerate(wires):
        for b in wires[i + 1:]:
            near = math.hypot(a.x - b.x, a.y - b.y) - ball
            balls = min(balls, near)
            if near < NEAR_GAP:
                bad.append(Fault("球", f"{a.pad} 和 {b.pad} 的球只隔 {1000 * near:.0f} µm", (a, b)))
            if a.net == b.net:                                                               # 同一个网络的线碰上也不短路
                continue
            pa, qa, pb, qb = (a.x, a.y), (a.tx, a.ty), (b.x, b.y), (b.tx, b.ty)
            if crossing(pa, qa, pb, qb):
                bad.append(Fault("交叉", f"{a.label} 和 {b.label}", (a, b)))
                continue
            far = apart(*beyond(a, ball), *beyond(b, ball)) - dia.d
            side = min(point_line(pa, pb, qb), point_line(pb, pa, qa)) - ball / 2 - dia.d / 2        # 一根线从另一个球旁边过
            if far < worst[0]:
                worst = far, f"{a.label} 和 {b.label}"
            if far < GAP * dia.d or side < NEAR_GAP:
                bad.append(Fault("间距", f"{a.label} 和 {b.label} 只隔 {1000 * min(far, side):.0f} µm", (a, b)))
    # 一根线自己
    (cx, cy), (w2, h2), ep = dia.at, (dia.die[0] / 2, dia.die[1] / 2), dia.pkg.pad / 2
    for w in wires:
        if ball + 2 * AIM > w.open + 1e-9:
            bad.append(Fault("球", f"{w.pad}：开口 {1000 * w.open:.0f} µm，放不下 {1000 * ball:.0f} µm 的球", (w,)))
        if w.length > LONGEST:
            bad.append(Fault("长度", f"{w.label}：{w.length:.2f} mm", (w,)))
        if w.to == "EP":
            if max(abs(w.tx - cx) - w2, abs(w.ty - cy) - h2) < CLEAR - 1e-9:
                bad.append(Fault("落点", f"{w.pad} 的落点离裸片太近", (w,)))
            if max(abs(w.tx), abs(w.ty)) > ep - RIM:
                bad.append(Fault("落点", f"{w.pad} 的落点出了底部焊盘", (w,)))
    return Report(bad, worst[0], worst[1], balls)


def numbers(dia: Diagram, r: Report) -> dict:
    """正文、插图和网页部件都要用的几个数。"""
    leads, down = [w for w in dia.bonded if w.to != "EP"], [w for w in dia.bonded if w.to == "EP"]
    total = sum(w.length for w in dia.bonded)
    return dict(die=dia.die, wires=len(dia.bonded), leads=len(leads), down=len(down), lo=min(w.length for w in leads), hi=max(w.length for w in leads), mean=sum(w.length for w in leads) / len(leads),
                steep=max(dia.angle(w) for w in leads), down_lo=min((w.length for w in down), default=0), down_hi=max((w.length for w in down), default=0), total=total,
                mg=total * math.pi / 4 * dia.d ** 2 * 8.96, gap=1000 * r.gap, gap_at=r.gap_at, need=1000 * GAP * dia.d, ball_gap=1000 * r.ball_gap, faults=r.count(),
                pads=len(dia.wires), empty=sorted(int(n) for n in dia.nets if n != "EP" and n not in {w.to for w in dia.bonded}))


def show(dia: Diagram, r: Report, most: int = 4) -> None:
    v = numbers(dia, r)
    print(f"{dia.pkg.name}，裸片 {dia.die[0]:.2f} × {dia.die[1]:.2f} mm，{v['wires']} 根线，线径 {1000 * dia.d:.1f} µm" + (f"；空着的脚：{'、'.join(map(str, v['empty']))}" if v["empty"] else ""))
    print(f"  接到脚上　{v['leads']:3d} 根　{v['lo']:.2f} – {v['hi']:.2f} mm，最斜的 {v['steep']:.0f} 度")
    if v["down"]:
        print(f"  打到底下　{v['down']:3d} 根　{v['down_lo']:.2f} – {v['down_hi']:.2f} mm")
    idle = [w.to for w in dia.bonded if role(w.net) == "不算电源"]
    if idle:
        print(f"  第 {'、'.join(idle)} 脚打了线，但板上隔着 100 Ω，不算电源；内核靠第 {'、'.join(w.to for w in dia.bonded if role(w.net) == '内核电源')} 脚")
    print(f"  总共 {v['total']:.0f} mm 长，重 {v['mg']:.2f} mg；最窄的空隙 {v['gap']:.0f} µm，要 {v['need']:.0f}（{v['gap_at']}）")
    for k, text in RULES.items():
        mine = [f.text for f in r.faults if f.rule == k]
        print(f"{'FAIL' if mine else 'ok  '}  {k}　" + (f"{len(mine)} 处：" + "；".join(mine[:most]) + ("；……" if len(mine) > most else "") if mine else text))


# ───────────────────────── 文件 ─────────────────────────
HEAD = ["pad", "net", "x", "y", "open", "to", "tx", "ty"]


def save(dia: Diagram, name: str):
    B.mkdir(exist_ok=True)
    f = B / name
    with open(f, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n")
        w.writerow(HEAD)
        w.writerow(["die", f"{1000 * dia.d:.4g}", f"{dia.at[0]:.4f}", f"{dia.at[1]:.4f}", "", dia.pkg.name, f"{dia.die[0]:.4f}", f"{dia.die[1]:.4f}"])
        w.writerows([p.pad, p.net, f"{p.x:.4f}", f"{p.y:.4f}", f"{p.open:.4f}", p.to, *((f"{p.tx:.4f}", f"{p.ty:.4f}") if p.to else ("", ""))] for p in dia.wires)
    return f


def load(path) -> Diagram:
    """读一张打线表。没写落点的，接到脚上就落在脚的正中。"""
    rows = shapes.rows(path)
    head = rows[0]
    pkg = PACKAGES[head["to"]]
    dia = Diagram([], (float(head["tx"]), float(head["ty"])), (float(head["x"]), float(head["y"])), pkg, float(head["net"]) / 1000, pin_nets(pkg))
    for r in rows[1:]:
        to = r["to"].strip()
        tx, ty = (float(r["tx"]), float(r["ty"])) if r["tx"] else pkg.lead(int(to))[:2] if to.isdigit() else (0.0, 0.0)
        dia.wires.append(Wire(r["pad"], r["net"], float(r["x"]), float(r["y"]), float(r["open"]), to, tx, ty))
    return dia


def our_pads() -> tuple[list[dict], str]:
    """自己那颗芯片的焊盘；“整颗芯片”那一章的文件不在，就造一圈差不多的。"""
    if shapes.PADS.exists():
        return shapes.rows(shapes.PADS), "asic/chip/pads.csv"
    return ring(QFN48, 2.4, 0.122), "没有 asic/chip/pads.csv，用一圈造出来的焊盘"


def ours() -> Diagram:
    return plan(our_pads()[0])


def broken(name: str) -> tuple[Diagram, str]:
    """弄错一处。返回打线图，和应当抓住它的规则。"""
    sys.path.insert(0, str(HERE / "bugs"))
    import diagrams
    sys.path.pop(0)
    fn, rule = diagrams.ALL[name]
    dia = copy.deepcopy(ours())
    fn(dia)
    return dia, rule


def main(argv: list[str]) -> int:
    what, rest = (argv or [""])[0], argv[1:]
    if what == "plan":
        rows, src = our_pads()
        dia = plan(rows)
        print(f"{src} → {save(dia, 'bonds.csv').relative_to(HERE)}")
    elif what == "check" and rest:
        dia = load(HERE / rest[0])
    elif what == "break" and rest:
        dia, _ = broken(rest[0])
        print(f"弄错的打线表 → {save(dia, f'bad_{rest[0]}.csv').relative_to(HERE)}")
    elif what == "breaks":
        sys.path.insert(0, str(HERE / "bugs"))
        import diagrams
        good, ok = check(ours()), True
        ok &= not good.faults
        print(f"{'ok  ' if not good.faults else 'FAIL'}  排好的那张：{len(good.faults)} 处不对")
        for name in diagrams.ALL:
            dia, rule = broken(name)
            n = check(dia).count()
            ok &= n[rule] > 0
            print(f"{'ok  ' if n[rule] else 'FAIL'}  {name:<9}" + "　".join(f"{k} {v}" for k, v in n.items() if v) + f"　（该抓住它的：{rule}）")
        print("PASS  好的放行，八种错的都抓住了" if ok else "FAIL  有放错的")
        return 0 if ok else 1
    elif what == "numbers":
        dia = ours()
        v = numbers(dia, check(dia))
        core, idle = [[w.to for w in dia.bonded if role(w.net) == k] for k in ("内核电源", "不算电源")]
        pitch = min(math.hypot(a.x - b.x, a.y - b.y) for a, b in zip(dia.wires, dia.wires[1:]))
        print(json.dumps(dict(v, pitch=pitch, open=dia.wires[0].open, core=core, idle=idle, signals=sum(role(w.net) == "信号" for w in dia.bonded)), ensure_ascii=False))
        return 0
    elif what == "sizes":
        rows = our_pads()[0]
        now = numbers(ours(), check(ours()))
        print(f"同样 {now['wires']} 根线，焊盘排得密一点，裸片就能小一点。空隙至少要 {now['need']:.0f} µm")
        for p in (80, 90, 100, 110, 0):
            v = numbers(d := plan(squeeze(rows, p)), check(d)) if p else now
            gap = p or 1000 * min(math.hypot(a.x - b.x, a.y - b.y) for a, b in zip(ours().wires, ours().wires[1:]))
            print(f"间距 {gap:4.0f} µm  裸片 {v['die'][0]:.2f} mm  {v['die'][0] * v['die'][1]:4.1f} mm²  最窄的空隙 {v['gap']:3.0f} µm  最长的线 {v['hi']:.2f} mm  " + ("引脚单元挨上了" if p == 80 else "" if p else "我们的芯片"))
        return 0
    elif what == "ring" and len(rest) >= 3:
        pkg = PACKAGES[rest[0]]
        d = float(rest[3]) if len(rest) > 3 else WIRE
        off = (float(rest[4]), float(rest[5])) if len(rest) > 5 else (0.0, 0.0)
        dia = plan(ring(pkg, float(rest[1]), float(rest[2])), pkg, d)
        move(dia, *off)
        print(json.dumps(numbers(dia, check(dia)), ensure_ascii=False))
        return 0
    else:
        sys.exit(__doc__)
    r = check(dia)
    show(dia, r)
    print("PASS  六条规则都过" if not r.faults else f"FAIL  {len(r.faults)} 处不对")
    return 1 if r.faults else 0


def move(dia: Diagram, dx: float, dy: float) -> None:
    """裸片粘偏了：焊盘和裸片一起挪，脚不动；打到底下的线跟着裸片走。"""
    dia.at = (dia.at[0] + dx, dia.at[1] + dy)
    for w in dia.wires:
        w.x, w.y = w.x + dx, w.y + dy
        if w.to == "EP":
            w.tx, w.ty = w.tx + dx, w.ty + dy


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
