"""“布局布线”的数据图、部件的数据和正文里会变的数。全部来自 pcb/layout 里程序的真实运行，板子是 pcb/flow 和 pcb/g1 布好的。

整台电脑的板（pcb/g1）改一次，数就变一次，所以正文里关于它的数一个也不手写：@gen pcblayout_say real :: 一共 <<parts>> 个器件……
它的结果还没有放出来的时候，同样的图和句子换成四层板 core。
正文对图说的话，在这里顺手核对：数据变了、话不再成立，就报错。
"""
from __future__ import annotations

import csv
import functools
import json
import math
import re
import sys
import zlib
from pathlib import Path

import markup
import runner
from figlib import Fig
from genlib import GenError, chart_figure, data_block, escape, gen, table

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "asic" / "spice"))
from xyplot import xy  # noqa: E402

sys.path.remove(str(ROOT / "asic" / "spice"))
LAB = "pcb/layout"
FLOW = ["pcb/flow/lib/*.py", "pcb/flow/boards/*.py", "pcb/flow/view.py"]


def real() -> str:
    """整台电脑的板；没有布好就先用 core。"""
    out = ROOT / "pcb/g1/out"
    return "g1" if (out / "routes.json").exists() and (out / "board.json").exists() else "core"


def out(name: str) -> list[str]:
    d = "pcb/g1" if name == "g1" else "pcb/flow"
    o = f"{d}/out" if name == "g1" else f"{d}/out/{name}"
    return [f"{o}/board.json", f"{o}/routes.json", f"{o}/*.kicad_pcb", f"{o}/*.kicad_pro", *(["pcb/g1/*.py"] if name == "g1" else [])]


def lab(cmd: str, files: str, *boards: str) -> str:
    scope = [f"{LAB}/{f}" for f in files.split()] + [f"{LAB}/parts.py", *FLOW] + [p for b in boards for p in out(b)]
    r = runner.run(f"python3 -B {cmd}", LAB, save=[], scope=scope)
    if r.rc:
        raise GenError(f"{cmd} 返回 {r.rc}\n{r.out[-1500:]}")
    return r.out


ALL = "webdata.py control.py cut.py mini.py place.py rules.py data/mini.txt data/stress.csv"


def web(what: str, name: str = "count4"):
    return json.loads(lab(f"webdata.py {what} {name}", ALL, name))


@functools.lru_cache(None)
def places() -> list[dict]:
    return json.loads(lab("place.py all --json", "place.py", "count4"))


def expect(ok: bool, text: str) -> None:
    if not ok:
        raise GenError(f"正文的话不再成立：{text}")


def drawn(pg, name: str, f: Fig, cap: str, src: str = "") -> str:
    for w in f.lint():
        pg.warns.append(f"图 {name}：{w}")
    pg.stats["fig"] += 1
    return markup.figure(pg, f.svg(), cap, cls="draw", ident=name, src=src)


# ───────────────────────── 画一块板 ─────────────────────────
FRONT, BACK, GOLD = "var(--copper)", "var(--comb)", "var(--gold)"


def line(points) -> str:
    return "".join(f"M{a:g},{b:g}L{c:g},{d:g}" for a, b, c, d in points)


def shape(p: dict) -> str:
    if "ring" in p:
        return f'<polygon points="{" ".join(f"{x:g},{y:g}" for x, y in p["ring"])}"/>'
    (x, y), (w, h), r = p["at"], p["size"], p["r"]
    turn = f' transform="rotate({-p["a"]:g} {x:g} {y:g})"' if p["a"] % 180 else ""
    return f'<rect x="{x - w / 2:g}" y="{y - h / 2:g}" width="{w:g}" height="{h:g}" rx="{r:g}"{turn}/>'


class Sheet:
    """在 Fig 上按比例画板子的一块：box = (x0, y0, x1, y1) 毫米，左上角放在 (x, y)，每毫米 s 像素。"""

    def __init__(self, f: Fig, d: dict, x: float, y: float, s: float, box=None):
        self.f, self.d, self.x, self.y, self.s = f, d, x, y, s
        self.box = box or (0, 0, *d["size"])
        self.o: list[str] = []
        self.late: list[tuple] = []                    # 字最后写，不会被线盖住

    def at(self, x, y) -> tuple[float, float]:
        return self.x + (x - self.box[0]) * self.s, self.y + (y - self.box[1]) * self.s

    def add(self, s: str) -> None:
        self.o.append(s)

    def ground(self, fill="var(--paper2)") -> None:
        w, h = self.d["size"]
        self.add(f'<rect width="{w:g}" height="{h:g}" rx="{self.d["corner"]:g}" style="fill:{fill};stroke:var(--fig-wire);stroke-width:{1.4 / self.s:.3f}"/>')

    def courts(self, big=0.0) -> None:
        for x0, y0, x1, y1 in self.d["courts"].values():
            self.add(f'<rect x="{x0:g}" y="{y0:g}" width="{x1 - x0:g}" height="{y1 - y0:g}" style="fill:var(--io-bg);stroke:var(--io);stroke-width:{0.8 / self.s:.3f};fill-opacity:.75"/>')

    def pads(self, sides="FB", fill="var(--copper-line)", only=None, opacity=1.0) -> None:
        q = [shape(p) for p in self.d["pads"] if set(p["side"]) & set(sides) and (only is None or only(p))]
        self.add(f'<g style="fill:{fill};opacity:{opacity:g}">{"".join(q)}</g>')

    def tracks(self, side: str, color: str, only=None, opacity=0.9, wide=0.0) -> None:
        widths: dict = {}
        for t in self.d["tracks"]:
            if t["side"] == side and (only is None or only(t["net"])):
                widths.setdefault(t["width"], []).extend(t["at"])
        for w, q in sorted(widths.items()):
            self.add(f'<path d="{line(q)}" style="fill:none;stroke:{color};stroke-width:{max(w, wide):g};stroke-linecap:round;opacity:{opacity:g}"/>')

    def vias(self, only=None, fill=GOLD) -> None:
        for n, x, y, d, h in self.d["vias"]:
            if only is None or only(n):
                self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{(d + h) / 4:g}" style="fill:var(--fig-bg);stroke:{fill};stroke-width:{(d - h) / 2:g}"/>')

    def names(self, refs=None, size=11.0, least=0.0) -> None:
        for r, (x0, y0, x1, y1) in self.d["courts"].items():
            if refs is not None and r not in refs:
                continue
            w, h = (x1 - x0) * self.s, (y1 - y0) * self.s
            px = min(size, max(w, h) / (0.62 * len(r) + 0.5), min(w, h) * 0.86)
            x, y = self.at((x0 + x1) / 2, (y0 + y1) / 2)
            if px >= least and self.x - 1 <= x <= self.x + (self.box[2] - self.box[0]) * self.s + 1:
                spin = f'transform="rotate(-90 {x:.1f} {y:.1f})"' if h > 1.3 * w else ""
                self.late.append((x, y, r, px, spin))

    def done(self) -> None:
        x0, y0, x1, y1 = self.box
        w, h = (x1 - x0) * self.s, (y1 - y0) * self.s
        ident = f"cl{zlib.crc32(repr((self.x, self.y, self.s, self.d['name'])).encode()) % 10 ** 8}"
        self.f.raw(f'<clipPath id="{ident}"><rect x="{self.x - 1:g}" y="{self.y - 1:g}" width="{w + 2:.1f}" height="{h + 2:.1f}"/></clipPath>'
                   f'<g clip-path="url(#{ident})"><g transform="translate({self.x - x0 * self.s:.2f} {self.y - y0 * self.s:.2f}) scale({self.s:g})">{"".join(self.o)}</g></g>')
        for x, y, r, px, spin in self.late:
            self.f.text(x, y, r, round(px, 1), mono=True, weight=700, over=True,
                        extra=f'{spin} style="paint-order:stroke;stroke:var(--fig-bg);stroke-width:{px * 0.28:.1f}px;stroke-linejoin:round"')
        self.late = []


def key(f: Fig, x: float, y: float, items: list[tuple[str, str]]) -> None:
    """图例：一小段颜色，后面一个名字。"""
    for color, name in items:
        f.raw(f'<rect x="{x:g}" y="{y - 4:g}" width="20" height="8" rx="4" style="fill:{color}"/>')
        f.text(x + 27, y, name, 12.5, "f-ink2", anchor="start")
        x += 27 + 13 * len(name) + 22


# ───────────────────────── 部件的数据 ─────────────────────────
@gen("pcblayout_data")
def pcblayout_data(pg, pos, kw, cap):
    small, big = web("facts", "count4"), web("facts", "core")
    expect((small["parts"], small["nets"], small["w"], small["h"], small["layers"]) == (20, 14, 42, 28, 2), "count4 有 20 个器件、14 个网络，42 × 28 mm，两层")
    expect((big["nets"], big["layers"]) == (55, 4), "core 有 55 个网络，四层")
    d, rows = web("place"), {(q["how"], q["seed"]): q for q in places()}
    pick = {"hand": rows["hand", 0], "random": rows["random", 1], "anneal": rows["anneal", 1], "rules": rows["rules", 1]}
    d["at"] = {k: q["place"] for k, q in pick.items()}

    def say(q):
        return f"布完线：{q['mm']:.0f} mm，{q['vias']} 个过孔。"

    d["said"] = {"hand": "boards/count4.py 里写定的那一份。" + say(pick["hand"]) + "点一个器件看它的飞线，拖着走，或者按方向键，R 转 90 度。",
                 "random": "只要不重叠、不出界。" + say(pick["random"]),
                 "anneal": "三万次随便挪、转、对调，只看飞线短不短。" + say(pick["anneal"]) + "再看看插座、按键和灯。",
                 "rules": "插座、按键和灯钉住不动，三个电容离它们的脚每远 1 mm，当作飞线长了 5 mm。" + say(pick["rules"])}
    return data_block("pcblayout-place", d) + data_block("pcblayout-mini", web("mini"))


# ───────────────────────── 四种摆法 ─────────────────────────
@gen("pcblayout_places")
def pcblayout_places(pg, pos, kw, cap):
    base, rows = web("board"), {(q["how"], q["seed"]): q for q in places()}
    parts = {p["ref"]: p for p in web("place")["parts"]}
    f, s = Fig(860, 660), 10.0
    picks = [("random", 1, "随便摆"), ("anneal", 1, "退火，只看飞线"), ("rules", 1, "退火，再加几条规矩"), ("hand", 0, "逐个摆")]
    for k, (how, seed, name) in enumerate(picks):
        q, x, y = rows[how, seed], 5 + k % 2 * 430, 4 + k // 2 * 330
        d = {**base, "name": how, "tracks": [], "vias": [[v["net"], *v["at"], v["size"], v["drill"]] for v in q["via_list"]], "courts": {}, "pads": []}
        for ref, (px, py, a) in q["place"].items():
            c, t = round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
            corner = [(u * c + v * t + px, -u * t + v * c + py) for u, v in ((parts[ref]["box"][0], parts[ref]["box"][1]), (parts[ref]["box"][2], parts[ref]["box"][3]))]
            d["courts"][ref] = [min(p[0] for p in corner), min(p[1] for p in corner), max(p[0] for p in corner), max(p[1] for p in corner)]
            for u, v, w, h, net, rnd in parts[ref]["pads"]:
                w, h = (h, w) if a % 180 else (w, h)
                d["pads"].append({"at": [u * c + v * t + px, -u * t + v * c + py], "size": [w, h], "r": min(w, h) / 2 if rnd else 0.12, "a": 0, "side": "F", "net": net})
        lines: dict = {}
        for t in q["tracks"]:
            lines.setdefault((t["net"], t["side"], t["width"]), []).append([*t["a"], *t["b"]])
        d["tracks"] = [{"net": n, "side": side, "width": w, "at": v} for (n, side, w), v in lines.items()]
        b = Sheet(f, d, x, y, s)
        b.ground()
        b.courts()
        b.tracks("B", BACK)
        b.pads()
        b.tracks("F", FRONT)
        b.vias()
        b.names(size=12.5)
        if how == "anneal":
            j = d["courts"]["J1"]
            expect(min(j[0], j[1], 42 - j[2], 28 - j[3]) > 5, "退火把插座摆到了板子中间")
            b.add(f'<rect x="{j[0] - 0.25:g}" y="{j[1] - 0.25:g}" width="{j[2] - j[0] + 0.5:g}" height="{j[3] - j[1] + 0.5:g}" rx="0.4" style="fill:none;stroke:var(--hot);stroke-width:.32"/>')
            hint = b.at((j[0] + j[2]) / 2, j[3] + 0.4)
        b.done()
        if how == "anneal":
            f.text(x + 330, y + 214, "插座 J1 夹在中间", 13.5, "t-hot", weight=700)
            f.wire((x + 312, y + 203), "to", *hint, role="hot")
        f.text(x + 2, y + 294, name, 14, anchor="start", weight=700)
        f.text(x + 418, y + 294, f"飞线 {q['rats']:.0f} mm，布好 {q['mm']:.0f} mm，{q['vias']} 个过孔", 12.5, "f-ink2", anchor="end")
    r = {q["how"]: q for q in places() if q["seed"] < 2}
    expect(r["anneal"]["mm"] < r["rules"]["mm"] < r["hand"]["mm"] < r["random"]["mm"], "退火最短，加规矩次之，逐个摆再次，随便摆最长")
    return drawn(pg, "pcblayout_places", f, cap, "place.py")


# ───────────────────────── 每一轮还在抢多少 ─────────────────────────
@functools.lru_cache(None)
def stored(name: str) -> list[dict]:
    with open(ROOT / LAB / "data" / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@gen("pcblayout_rounds")
def pcblayout_rounds(pg, pos, kw, cap):
    got = {(q["板"], q["规矩"]): [int(v) for v in q["每一轮还在抢的格点"].split()] for q in stored("rounds.csv") if q["挪法"] == "0"}
    big, bare, small = got["core", "老"], got["core", "不记账"], got["count4", "老"]
    expect(big[-1] == 0 and bare[-1] > 10 and small[-1] == 0, "记账的谈拢了，不记账的到最后还在抢")

    def curve(p):
        return [k for k, v in enumerate(p, 1) if v], [v for v in p if v]
    svg = xy([("core，记账", *curve(big), {"color": 1}), ("core，不记账", *curve(bare), {"color": 2}), ("count4，记账", *curve(small), {"color": 3, "dots": True})],
             title="每一轮以后，还有几个格点被两根以上的线占着", xlabel="第几轮", w=840, h=330, ylog=True, ylim=(1, 2000), xlim=(1, 150),
             yname="{} 个格点", xname="第 {} 轮", notes=[(len(big) + 2, 1.6, f"第 {len(big)} 轮谈拢")])
    rows = [[str(k), str(big[k - 1]) if k <= len(big) else "", str(bare[k - 1]) if k <= len(bare) else "", str(small[k - 1]) if k <= len(small) else ""]
            for k in (*range(1, 11), 20, 30, 40, 50, 60, 70, 72, 100, 150)]
    return chart_figure(pg, [svg], cap, ["第几轮", "core，记账", "core，不记账", "count4，记账"], rows, ident="pcblayout_rounds", src="data/rounds.csv")


# ───────────────────────── 十五块板 ─────────────────────────
@gen("pcblayout_stress")
def pcblayout_stress(pg, pos, kw, cap):
    rows = web("control")
    f = Fig(860, 92 + 24 * len(rows) + 26)
    x0, x1, y0 = 250, 836, 62
    top = y0 + 24 * len(rows)

    def X(v):
        return x0 + (x1 - x0) * v / 110
    for v in range(0, 111, 20):
        f.raw(f'<line x1="{X(v):.1f}" y1="{y0 - 14}" x2="{X(v):.1f}" y2="{top}" style="stroke:var(--fig-grid);stroke-width:1.4"/>')
        f.text(X(v), top + 14, str(v), 11, "f-ink2")
    f.text((x0 + x1) / 2, top + 32, "谈了几轮才全部布通", 12, "f-ink2")
    f.raw(f'<line x1="{X(60):.1f}" y1="{y0 - 22}" x2="{X(60):.1f}" y2="{top}" style="stroke:var(--fig-ink2);stroke-width:1.5;stroke-dasharray:6 4"/>')
    f.text(X(60), y0 - 32, "当初的上限：60 轮", 12.5, weight=650)
    for k, (name, a, b) in enumerate(rows):
        y = y0 + 24 * k
        if not k:
            f.raw(f'<rect x="4" y="{y - 11}" width="852" height="22" rx="5" style="fill:var(--gold-bg)"/>')
        f.text(238, y, name.replace("，线和间距放大 1.2 倍", "，更挤"), 12.5, anchor="end", weight=700 if not k else None)
        f.raw(f'<line x1="{X(a):.1f}" y1="{y}" x2="{X(b):.1f}" y2="{y}" style="stroke:var(--fig-ink2);stroke-width:1.6"/>')
        for v, c in ((a, 1), (b, 2)):
            f.raw(f'<circle class="c-dot c-f{c}" cx="{X(v):.1f}" cy="{y}" r="5.5" tabindex="0" data-tip="{escape(name)}　{"老规矩" if c == 1 else "新规矩"} {v} 轮"/>')
    for x, c, name in ((250, 1, "老规矩"), (340, 2, "新规矩：附近的线一起拆")):
        f.raw(f'<circle class="c-dot c-f{c}" cx="{x + 6}" cy="14" r="5.5"/>')
        f.text(x + 18, 14, name, 12.5, "f-ink2", anchor="start")
    worse, better = sum(b > a for _, a, b in rows), sum(b < a for _, a, b in rows)
    expect(rows[0][1] > 60 >= rows[0][2] and worse > better, "只看原样那一块，新规矩救了它；看全部，变差的比变好的多")
    expect(better == 3, "十五块里它只帮上了三块")
    expect((sum(a > 60 >= b for _, a, b in rows), sum(a <= 60 < b for _, a, b in rows)) == (1, 3), "拉进来一块，推出去三块")
    plain = [a for n, a, _ in rows if "放大" not in n]
    expect((min(plain), max(plain)) == (14, 99), "电阻和电容挪动零点几毫米，轮数就从 14 跳到 99")
    fig = drawn(pg, "pcblayout_stress", f, cap, "data/stress.csv")
    return fig + ('<details class="datatable"><summary>这张图的数据表</summary>' + table(["四层板 core", "老规矩", "新规矩", "差"], [[escape(n), str(a), str(b), f"{b - a:+d}"] for n, a, b in rows], ".rrr") + "</details>")


# ───────────────────────── 岛和跨过它的线 ─────────────────────────
@gen("pcblayout_cut")
def pcblayout_cut(pg, pos, kw, cap):
    d = web("board", "core")
    box, s = (5.5, 16.7, 42.0, 28.6), 23.2
    f = Fig(860, 346)
    b = Sheet(f, d, 6, 24, s, box)
    ring = d["islands"][0][1]
    b.ground("var(--io-bg)")
    pts = " ".join(f"{x:g},{y:g}" for x, y in ring)
    b.add(f'<polygon points="{pts}" style="fill:var(--gold-bg);stroke:var(--fig-bg);stroke-width:.5"/><polygon points="{pts}" style="fill:none;stroke:var(--gold);stroke-width:.1"/>')
    nets = {n for n, *_ in d["cuts"]}
    quick = {n for n, *_, q in d["cuts"] if q}
    expect(quick == {"/QSPI_IO2"}, "跨过岛的快信号只有 QSPI_IO2 一根")
    power = set(d["planes"])
    b.tracks("B", "var(--io)", lambda n: n not in nets and n not in power, 0.5)
    b.tracks("B", BACK, lambda n: n in nets and n not in quick)
    b.tracks("B", "var(--hot)", lambda n: n in quick, 1.0, 0.22)
    b.vias(lambda n: n in nets)
    b.done()
    x0, y0, x1, y1 = d["courts"]["U1"]
    (ux, uy), (vx, vy) = b.at(x0, y0), b.at(x1, y1)
    f.raw(f'<rect x="{ux:.1f}" y="{uy:.1f}" width="{vx - ux:.1f}" height="{vy - uy:.1f}" class="b-none s-ink" stroke-width="1.2" stroke-dasharray="6 4"/>')
    f.text(ux + 4, uy - 11, "芯片 U1 在它正上方", 12.5, "f-ink2", anchor="start", extra='style="paint-order:stroke;stroke:var(--io-bg);stroke-width:4px"')
    f.text(*b.at(12.6, 24.6), "1.2 V 的岛", 14, "t-gold", weight=700)
    f.text(*b.at(11.4, 27.6), "四周是 3.3 V", 14, "f-ink2", weight=700)
    n, cx, cy, _ = next(q for q in d["cuts"] if q[3])
    hx, hy = b.at(cx, cy)
    f.raw(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="11" class="b-none s-hot" stroke-width="2.4"/>')
    f.wire((hx - 96, 320), "to", hx - 9, hy + 9, role="hot")
    f.text(hx - 102, 324, "QSPI_IO2", 13, "t-hot", anchor="end", weight=700)
    for m, cx, cy, q in d["cuts"]:
        if not q:
            px, py = b.at(cx, cy)
            f.raw(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" class="b-none s-comb" stroke-width="1.7"/>')
    key(f, 8, 10, [("var(--hot)", "跨过边界的快信号"), (BACK, "跨过边界的慢信号"), ("var(--io)", "别的反面走线")])
    return drawn(pg, "pcblayout_cut", f, cap, "cut.py")


# ───────────────────────── 去的路和回来的路 ─────────────────────────
@gen("pcblayout_loop")
def pcblayout_loop(pg, pos, kw, cap):
    d, q = web("board", "core"), json.loads(lab("planes.py --json", "planes.py rules.py data/noplanes.txt", "core"))
    f, s = Fig(860, 470), 19.0
    a, b = q["with"], q["without"]
    pts = a["go"] + b["go"] + b["home"]
    x0, y0 = min(p[0] for p in pts) - 2.5, min(p[1] for p in pts) - 3
    chips = {r: d["courts"][r] for r in ("U1", "U2", "U3")}
    box = (x0, y0, x0 + 410 / s, y0 + 388 / s)
    d = {**d, "tracks": [], "vias": [], "courts": chips}
    for k, (one, title, sub) in enumerate(((a, "中间有一整片地", "回来的路就在线的正下方"), (b, "没有平面，地也用线连", "回来的路跟着地线走"))):
        x = 6 + k * 438
        b2 = Sheet(f, {**d, "name": f"loop{k}"}, x, 44, s, box)
        b2.ground()
        b2.courts()
        b2.pads("F", opacity=0.7)
        ring = one["go"] + one.get("home", one["go"][::-1])
        poly = " ".join(f"{u:g},{v:g}" for u, v in ring)
        if k:
            b2.add(f'<polygon points="{poly}" style="fill:var(--hot);opacity:.22"/>')
            home = " ".join(f"{u:g},{v:g}" for u, v in one["home"])
            b2.add(f'<polyline points="{home}" style="fill:none;stroke:var(--mem);stroke-width:.3;stroke-linecap:round;stroke-linejoin:round"/>')
        else:
            go = " ".join(f"{u:g},{v:g}" for u, v in one["go"])
            b2.add(f'<polyline points="{go}" style="fill:none;stroke:var(--mem);stroke-width:.95;stroke-linecap:round;stroke-linejoin:round;opacity:.45"/>')
        go = " ".join(f"{u:g},{v:g}" for u, v in one["go"])
        b2.add(f'<polyline points="{go}" style="fill:none;stroke:var(--copper);stroke-width:.3;stroke-linecap:round;stroke-linejoin:round"/>')
        b2.names(size=17)
        b2.done()
        f.text(x, 12, title, 14.5, anchor="start", weight=700)
        f.text(x, 31, sub, 12.5, "f-ink2", anchor="start")
        f.text(x + 410, 20, f"围出 {one['area']:.1f} mm²" if one["area"] < 10 else f"围出 {one['area']:.0f} mm²", 16, "t-hot" if k else "t-mem", anchor="end", weight=700)
    expect(b["area"] > 12 * a["area"], "没有平面，回路的面积大十几倍")
    key(f, 8, 456, [("var(--copper)", "去：QSPI_SCK"), ("var(--mem)", "回来：地")])
    return drawn(pg, "pcblayout_loop", f, cap, "planes.py")


# ───────────────────────── 从芯片里逃出来 ─────────────────────────
@gen("pcblayout_escape")
def pcblayout_escape(pg, pos, kw, cap):
    d = web("board", "core")
    x0, y0, x1, y1 = d["courts"]["U1"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    f, s = Fig(860, 470), 34.0
    b = Sheet(f, d, 6, 6, s, (cx - 7.6, cy - 6.7, cx + 7.6, cy + 6.7))
    power = set(d["planes"])
    pins = [p for p in d["pads"] if p["ref"] == "U1" and min(p["size"]) < 1]
    down = {p["pad"] for p in pins if any(v[0] == p["net"] and math.dist(v[1:3], p["at"]) < 4 for v in d["vias"])}
    b.ground()
    b.tracks("B", BACK, None, 0.55)
    b.pads("F", "var(--copper-line)")
    b.tracks("F", FRONT, lambda n: n not in power)
    b.tracks("F", "var(--mem)", lambda n: n in power)
    b.pads("F", "var(--copper-ink)", lambda p: p["ref"] == "U1" and p["pad"] in down)
    b.vias()
    b.done()
    f.text(*b.at(cx, cy + 0.8), "U1", 20, "f-ink2", weight=700, over=True)
    x = 548
    f.text(x, 30, "48 只脚，脚距 0.5 mm", 15, anchor="start", weight=700)
    for k, (n, t, sub) in enumerate(((48 - len(down), "只在正面一直走到头", "图里浅色的脚"), (len(down), "只先往外走，再打过孔", "图里深色的脚"))):
        f.text(x, 70 + 54 * k, str(n), 26, "t-comb" if k else "f-ink", anchor="start", weight=700, mono=True)
        f.text(x + 46, 64 + 54 * k, t, 13.5, anchor="start")
        f.text(x + 46, 83 + 54 * k, sub, 12, "f-ink2", anchor="start")
    f.text(x, 196, "肚子底下九个孔", 13.5, anchor="start", weight=650)
    f.text(x, 216, "地，也是热往下走的路", 12, "f-ink2", anchor="start")
    f.text(x, 252, "绿色：1.2 V、3.3 V 和地", 13.5, anchor="start", weight=650)
    f.text(x, 272, "一出来就近打孔，接到内层的铜", 12, "f-ink2", anchor="start")
    y = 322
    for color, name in ((FRONT, "正面的信号"), ("var(--mem)", "正面的电源和地"), (BACK, "反面的线"), (GOLD, "过孔")):
        key(f, x, y, [(color, name)])
        y += 24
    expect(len(down) == 27, "27 只脚就近打过孔")
    return drawn(pg, "pcblayout_escape", f, cap, "core 的真实布线")


# ───────────────────────── 整块板 ─────────────────────────
@gen("pcblayout_real")
def pcblayout_real(pg, pos, kw, cap):
    d = web("board", real())
    w, h = d["size"]
    s = 848 / w
    f = Fig(860, h * s + 40)
    b = Sheet(f, d, 6, 6, s)
    b.ground()
    b.courts()
    b.tracks("B", BACK, None, 0.8)
    b.pads()
    b.tracks("F", FRONT, None, 0.92)
    b.vias()
    big = [r for r, (x0, y0, x1, y1) in d["courts"].items() if min(x1 - x0, y1 - y0) * s > 13]
    b.names(big, 14, 8.0)
    b.done()
    key(f, 8, h * s + 25, [(FRONT, "正面的线"), (BACK, "反面的线"), (GOLD, "过孔"), ("var(--copper-line)", "焊盘")])
    return drawn(pg, "pcblayout_real", f, cap, f"{'pcb/g1' if d['name'] == 'g1' else 'pcb/flow'} 布好的板")


# ───────────────────────── 句子里的数 ─────────────────────────
KIND = {"R": "电阻", "C": "电容", "U": "芯片", "J": "插座", "SW": "按键", "D": "灯和二极管", "Q": "晶体管", "TP": "测试点", "Y": "晶振", "FB": "磁珠", "H": "螺丝孔", "F": "保险丝", "L": "电感"}


@functools.lru_cache(None)
def facts(which: str) -> dict[str, str]:
    if which == "real":
        d = web("facts", real())
        kinds = sorted(d["kinds"].items(), key=lambda q: -q[1])
        some = [f"{v} 个{KIND.get(k, k)}" for k, v in kinds if k in KIND][:4]
        return {"name": d["name"], "size": f"{d['w']:g} × {d['h']:g}", "layers": str(d["layers"]), "parts": str(d["parts"]), "nets": str(d["nets"]), "pads": str(d["pads"]),
                "mm": f"{d['mm'] / 1000:.1f}", "vias": str(d["vias"]), "rounds": str(d["rounds"]), "kinds": "、".join(some), "area": str(d["area"]), "back": str(d["back"]),
                "looked": f"{d['looked'] / 1e4:.0f}", "hand_mm": str(d["hand_mm"]), "hand_share": f"{100 * d['hand_mm'] / d['mm']:.0f}", "hand_vias": str(d["hand_vias"])}
    if which == "place":
        q = {(r["how"], r["seed"]): r for r in places()}
        rnd = [q["random", k] for k in (1, 2, 3)]
        a, u, m = q["anneal", 1], q["rules", 1], q["hand", 0]
        expect(a["mm"] < 0.75 * m["mm"] and min(r["mm"] for r in rnd) > 1.5 * m["mm"], "退火比逐个摆短四分之一以上，随便摆的长一半以上")
        expect(all(0.85 < r["mm"] / r["rats"] < 1.02 for r in q.values()), "布好的线和飞线差不多长")
        return {"rnd_lo": f"{min(r['mm'] for r in rnd):.0f}", "rnd_hi": f"{max(r['mm'] for r in rnd):.0f}", "rnd_v": f"{min(r['vias'] for r in rnd)} – {max(r['vias'] for r in rnd)}",
                "a_mm": f"{a['mm']:.0f}", "u_mm": f"{u['mm']:.0f}", "h_mm": f"{m['mm']:.0f}", "a_far": f"{a['far']:.0f}", "u_far": f"{u['far']:.0f}", "h_far": f"{m['far']:.0f}",
                "a_less": f"{100 - 100 * a['mm'] / m['mm']:.0f}", "u_less": f"{100 - 100 * u['mm'] / m['mm']:.0f}", "a_x": str(a["cross"]), "u_x": str(u["cross"]), "h_x": str(m["cross"]),
                "a_rats": f"{a['rats']:.0f}", "h_rats": f"{m['rats']:.0f}"}
    if which == "move":
        d = json.loads(lab("move.py --json", "move.py planes.py rules.py data/move.txt", "g1"))
        o, n = d["old"], d["now"]
        expect(o["mm"] < o["rats"], "从半路上分叉，布好的线比飞线还短")
        expect(o["mm"] > 1.3 * n["mm"] and o["branch"] > 2 * n["branch"] and o["rats"] > 1.2 * n["rats"], "挪了 U9 以后，时钟线短三成，分叉短一半以上")
        return {f"{k}_{m}": f"{q[m]:.0f}" for k, q in d.items() for m in q}
    if which == "cut":
        d = json.loads(lab(f"cut.py {real()} --json", "cut.py rules.py", real()))
        fast = "、".join(f"`{n}`" for n in d["fast"])
        rare = "，只在烧写闪存或者调试的时候才动" if all(n.startswith("A_") for n in d["fast"]) else ""       # USB 桥的那个口
        return {"back": str(d["back"]), "cross": str(d["cross"]),
                "fast": f"其中快的有 {len(d['fast'])} 个：{fast}{rare}。这块板照样能做，可是这一条该写进下一版要改的单子里" if fast else "没有一个是快的"}
    raise GenError(f"没有这一组数：{which}")


@gen("pcblayout_say")
def pcblayout_say(pg, pos, kw, cap):
    """@gen pcblayout_say real :: 正文，<<名字>> 换成数"""
    d = facts(pos[0])

    def put(m):
        if m[1] not in d:
            raise GenError(f"没有 <<{m[1]}>>，有的是：{' '.join(d)}")
        return d[m[1]]
    text = re.sub(r"<<(\w+)>>", put, cap)
    return f"<p>{markup.inline(text, pg)}</p>"
