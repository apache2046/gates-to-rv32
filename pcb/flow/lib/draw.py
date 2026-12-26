"""用 Python 描述一张原理图，写成 KiCad 10 认得的 .kicad_sch。

描述里有三样东西：器件（放在哪里）、每只引脚接哪个网络、想亲手画的连线。
没有亲手画的引脚自动收尾：电源网络接一个电源符号，不用的打叉，其余拉一小段线，写上网络名。

画和意图是分开的两件事。画完以后由 KiCad 导出网表，再和描述里的网络逐只引脚对照
（netlist.compare）：线差一格没有碰到引脚，眼睛看不出来，对照看得出来。

单位：1 格 = 2.54 mm，y 朝下。引脚都落在格点或半格上。
"""
from __future__ import annotations

import math
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import symbols as sym
from .part import G, GROUND, Part, stored
from .sexp import S, dumps, prop

SPACE = uuid.UUID("6b1f6c1e-0c1a-5a52-9d6e-2f3f0d3a7c10")          # 编号由它和名字算出来：同样的描述，同样的文件
NARROW = {"i": .45, "l": .5, "j": .55, "I": .5, ".": .5, "|": .5, " ": .75, "_": .85,
          "W": 1.15, "M": 1.15, "-": 1.15, "w": 1.1, "m": 1.4}     # 不按平均宽度的字母
LABEL = {"right": (0, "left"), "left": (180, "right"), "up": (90, "left"), "down": (270, "right")}


def text_width(t: str, size: float = 1.27) -> float:
    """KiCad 的字大概多宽。只用来决定线头拉多长；真正占的地方由 figure.py 在导出的图里量。"""
    return sum(NARROW.get(c, 0.95) for c in t) * size


class Sheet:
    """一张图纸。"""

    def __init__(self, name: str, title: str, paper: str = "A4", date: str = "", rails=None):
        self.name, self.title, self.paper, self.date = name, title, paper, date
        self.rails = {"GND": "power:GND", "+5V": "power:+5V", "+3V3": "power:+3V3",
                      "+1V2": "power:+1V2", **(rails or {})}       # 网络名 -> 电源符号
        self.parts: list[Part] = []
        self.wires: list[tuple] = []                               # ((x0, y0), (x1, y1))，毫米
        self.labels: list[tuple] = []                              # (网络名, x, y, 往哪边写)
        self.crosses: list[tuple] = []                             # 不接的引脚打的叉
        self.notes: list[tuple] = []
        self.frames: dict[str, tuple] = {}
        self.views: dict[str, tuple] = {}
        self.hidden: dict[str, tuple] = {}
        self.done: set[tuple[str, str]] = set()                    # 已经亲手接好的引脚
        self.origin = 0.0, 0.0

    @contextmanager
    def at(self, x, y):
        """with s.at(118, 4): 里面的坐标都从 (118, 4) 算起。整块搬家只改这一处。"""
        old, self.origin = self.origin, (self.origin[0] + x, self.origin[1] + y)
        yield
        self.origin = old

    def _mm(self, x, y) -> tuple[float, float]:
        return (x + self.origin[0]) * G, (y + self.origin[1]) * G

    # ---- 放器件 ------------------------------------------------------------------------------
    def part(self, ref, lib_id, x, y, **kw) -> Part:
        """放一个器件。kw 见 Part。"""
        p = Part(ref, lib_id, x + self.origin[0], y + self.origin[1], **kw)
        self.parts.append(p)
        return p

    def r(self, ref, value, x, y, a, b, rot=0, lib="Device:R",
          fp="Resistor_SMD:R_0603_1608Metric", **kw) -> Part:
        """两只脚的器件。竖放：a 在上，b 在下；横放（rot=90）：a 在左，b 在右。"""
        return self.part(ref, lib, x, y, rot=rot, value=value, fp=fp, nets={1: a, 2: b}, **kw)

    def c(self, ref, value, x, y, a, b="GND", rot=0, lib="Device:C",
          fp="Capacitor_SMD:C_0603_1608Metric", **kw) -> Part:
        return self.part(ref, lib, x, y, rot=rot, value=value, fp=fp, nets={1: a, 2: b}, **kw)

    def caps(self, items, x, y, top, bottom="GND", step=4) -> None:
        """一排并联的去耦电容，上下各一根母线，左端接电源符号；不是电源的网络，写上名字。

        items = [(位号, 值[, 封装]), …]。
        """
        xs = [x + i * step for i in range(len(items))]
        for (ref, value, *fp), xi in zip(items, xs):
            own = {"fp": fp[0]} if fp else {}
            self.c(ref, value, xi, y, top, bottom, lib="Device:C_Small", **own)
        for num, net, line in (("1", top, y - 2), ("2", bottom, y + 2)):
            for (ref, *_), xi in zip(items, xs):
                self.wire(f"{ref}.{num}", (xi, line))
            if len(items) > 1:
                self.wire((xs[0], line), (xs[-1], line))
            if net in self.rails:
                self.rail(net, x, line)
            else:
                long = math.ceil((text_width(net) / G + 0.4) * 2) / 2
                self.wire((x - long, line), (x, line))
                self.label(net, x - long, line)

    def rail(self, net: str, x, y, way: str = "") -> None:
        """在 (x, y) 放一个电源符号：正电源朝上，地朝下；way 是 left 或 right 就横着放。"""
        rot = {"": 0, "left": 90, "right": 270}[way]
        if net in GROUND:
            rot = -rot % 360
        self._mark("#PWR", self.rails[net], net, x, y, value=net, rot=rot)

    def flag(self, net: str, x, y, down: bool = False) -> None:
        """告诉 ERC：这个网络确实有人供电，比如从插座进来的。画在这个网络的一根线上。"""
        self._mark("#FLG", "power:PWR_FLAG", net, x, y, value="PWR_FLAG", rot=180 if down else 0,
                   value_at=(0, 1.6 if down else -1.6))

    def _mark(self, kind, lib_id, net, x, y, **kw) -> None:
        n = 1 + sum(p.ref.startswith("#") for p in self.parts)
        p = self.part(f"{kind}{n:03d}", lib_id, x, y, fp="", nets={1: net}, **kw)
        self.done.add((p.ref, "1"))

    # ---- 写字、画框 --------------------------------------------------------------------------
    def label(self, net: str, x, y, way: str = "right") -> None:
        """在线上写网络名。way：字从锚点往哪边写。"""
        self.labels.append((net, *self._mm(x, y), way))

    def text(self, t: str, x, y, size=1.27) -> None:
        self.notes.append((t, *self._mm(x, y), size))

    def frame(self, name: str, x0, y0, x1, y1, title: str = "") -> None:
        """一块功能的框和标题。每个框会单独做成一张插图。"""
        self.frames[name] = (*self._mm(x0, y0), *self._mm(x1, y1), title)

    def view(self, name: str, x0, y0, x1, y1, title: str = "", hide: tuple = ()) -> None:
        """只给网页用：大框里的一块另外剪成一张插图，图纸上什么也不画。

        hide 也是 (x0, y0, x1, y1)：隔壁的电路伸进来的一角，碰到它的东西插图里都不画。
        """
        self.views[name] = (*self._mm(x0, y0), *self._mm(x1, y1), title)
        if hide:
            self.hidden[name] = (*self._mm(*hide[:2]), *self._mm(*hide[2:]))

    # ---- 连线 --------------------------------------------------------------------------------
    def wire(self, *way) -> None:
        """依次经过各点画线。点写成 "U1.3"（引脚）或 (x, y)。

        两点不在一条横线或竖线上时，先横后竖；中间写一个 "v"，就先竖后横。
        """
        pts: list[tuple[float, float]] = []
        vertical = False
        for w in way:
            if w == "v":
                vertical = True
                continue
            q = self._pin(w) if isinstance(w, str) else self._mm(*w)
            if pts and all(abs(a - b) > 1e-6 for a, b in zip(pts[-1], q)):
                pts.append((pts[-1][0], q[1]) if vertical else (q[0], pts[-1][1]))
            pts.append(q)
            vertical = False
        self.wires += [(a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) > 1e-6]

    def _pin(self, name: str) -> tuple[float, float]:
        ref, num = name.split(".", 1)
        for p in self.parts:
            if p.ref == ref and num in p.pins:
                self.done.add((ref, num))
                return p.at(num)
        raise KeyError(f"没有引脚 {name}")

    # ---- 自动收尾 ----------------------------------------------------------------------------
    def finish(self) -> None:
        """每只还没有画完的引脚：电源符号、网络名，或者叉。"""
        for p in [q for q in self.parts if not q.is_power]:
            seen: dict[tuple, str] = {}
            sides: dict[tuple[int, int], list] = {}
            for num, pin in p.pins.items():
                net = p.nets.get(num)
                if net is None and (p.ref, num) not in self.done:
                    raise ValueError(f"{p.ref}.{num}（{pin.name}）接到哪里没有写")
                spot = tuple(round(v, 3) for v in p.at(num))
                if spot in seen:                                   # 好几只电源脚常叠着画在同一点
                    if seen[spot] != net:
                        raise ValueError(f"{p.ref}.{num} 和它叠着的引脚不在同一个网络")
                    continue
                seen[spot] = net
                if pin.hidden and pin.kind == "no_connect":        # 看不见的空脚，不用打叉
                    continue
                if (p.ref, num) not in self.done:
                    sides.setdefault(p.out(num), []).append((num, net))
            for way, items in sides.items():                       # 同一边的线头一样长
                names = [n for _, n in items if n != "NC" and n not in self.rails]
                long = max(map(text_width, names), default=0)
                length = math.ceil((long + 1.0) / 1.27) * 1.27 if p.stub is None else p.stub * G
                rows = [p.at(num)[1] for num, _ in items]
                for num, net in items:
                    near = any(0 < abs(y - p.at(num)[1]) < 1.6 * G for y in rows)
                    self._end(p.at(num), way, net, length, near)

    def _end(self, at, way, net, length, near) -> None:
        """near：上下一格就有别的引脚。"""
        (x, y), (dx, dy) = at, way
        if net == "NC":
            self.crosses.append((x, y))
        elif net in self.rails and dx and near:                    # 竖着画会压住邻居，横着画
            self.rail(net, x / G, y / G, "left" if dx < 0 else "right")
        elif net in self.rails:
            if (dx, dy) != ((0, 1) if net in GROUND else (0, -1)):  # 引脚没有朝着该去的方向
                self.wires.append(((x, y), (x + dx * G, y + dy * G)))
                x, y = x + dx * G, y + dy * G
            self.rail(net, x / G, y / G)
        else:                                                      # 名字从线头外端往回写，骑在线上
            end = (x + dx * length, y + dy * length)
            back = {(1, 0): "left", (-1, 0): "right", (0, -1): "down", (0, 1): "up"}[(dx, dy)]
            self.wires.append(((x, y), end))
            self.labels.append((net, *end, back))

    def tidy(self) -> tuple[list, list]:
        """(线段, 连接点)。线在相遇的地方断开，重复的去掉；三头相遇的地方加一个圆点。

        两根线只是交叉、没有哪一根的端点在交点上，就不相连。
        """
        def key(q):
            return round(q[0], 3), round(q[1], 3)

        pins = {key(p.at(n)) for p in self.parts for n in p.pins}
        stops = {key(q) for w in self.wires for q in w} | {key(t[1:3]) for t in self.labels} | pins
        out = set()
        for w in self.wires:
            a, b = sorted(map(key, w))
            k = 0 if a[1] == b[1] else 1                           # 沿着哪个坐标走
            on = [q for q in stops if q[1 - k] == a[1 - k] and a[k] <= q[k] <= b[k]]
            out |= set(zip(sorted(on), sorted(on)[1:]))
        ends = [q for w in out for q in w] + list(pins)
        return sorted(out), sorted(q for q in set(ends) if ends.count(q) >= 3)

    # ---- 写文件 ------------------------------------------------------------------------------
    def uid(self, *what) -> str:
        return str(uuid.uuid5(SPACE, "/".join(map(str, (self.name, *what)))))

    def dump(self) -> str:
        wires, dots = self.tidy()
        libs = dict.fromkeys(p.lib_id for p in self.parts)
        n = S("kicad_sch", S("version", 20260306), S("generator", "eeschema"),
              S("generator_version", "10.0"), S("uuid", self.uid("sheet")), S("paper", self.paper),
              S("title_block", S("title", self.title), S("date", self.date), S("rev", "1")),
              S("lib_symbols", *map(sym.symbol, libs)))
        for name, box in self.frames.items():
            n += self._frame(name, box)
        for i, (t, x, y, size) in enumerate(self.notes):
            n.append(self._text(t, x, y, size, False, "text", i))
        n += [S("junction", S("at", *q), S("diameter", 0), S("color", 0, 0, 0, 0),
                S("uuid", self.uid("dot", *q))) for q in dots]
        n += [S("no_connect", S("at", *q), S("uuid", self.uid("nc", *q))) for q in self.crosses]
        n += [S("wire", S("pts", S("xy", *a), S("xy", *b)), _stroke(0, "default"),
                S("uuid", self.uid("wire", a, b))) for a, b in wires]
        for i, (t, x, y, way) in enumerate(self.labels):
            angle, side = LABEL[way]
            n.append(S("label", t, S("at", x, y, angle), _effects((side, "bottom")),
                       S("uuid", self.uid("label", t, i))))
        n += [self._symbol(p) for p in self.parts]
        n += [S("sheet_instances", S("path", "/", S("page", "1"))), S("embedded_fonts", False)]
        return dumps(n) + "\n"

    def _frame(self, name, box) -> list:
        x0, y0, x1, y1, title = box
        n = [S("rectangle", S("start", x0, y0), S("end", x1, y1),
               _stroke(0.12, "dash", S("color", 140, 140, 140, 1)),
               S("fill", S("type", S("none")[0])), S("uuid", self.uid("frame", name)))]
        if title:
            n.append(self._text(title, x0 + 1.5, y0 + 1.5, 2.0, True, "title", name))
        return n

    def _text(self, t, x, y, size, bold, *what) -> list:
        return S("text", t, S("exclude_from_sim", False), S("at", x, y, 0),
                 _effects(("left", "top"), size, bold), S("uuid", self.uid(*what)))

    def _symbol(self, p: Part) -> list:
        n = S("symbol", S("lib_id", p.lib_id), S("at", p.x, p.y, p.rot))
        if p.mirror:
            n.append(S("mirror", S(p.mirror)[0]))
        n += [S("unit", p.unit), S("body_style", 1), S("exclude_from_sim", False),
              S("in_bom", p.bom and not p.ref.startswith("#")), S("on_board", True),
              S("in_pos_files", True),
              S("dnp", p.dnp), S("uuid", self.uid("part", p.ref, p.unit))]
        n += self._fields(p)
        n += [S("pin", num, S("uuid", self.uid("pin", p.ref, p.unit, num))) for num in p.pins]
        here = S("path", "/" + self.uid("sheet"), S("reference", p.ref), S("unit", p.unit))
        n.append(S("instances", S("project", self.name, here)))
        return n

    def _fields(self, p: Part) -> list:
        """位号和值写在图上，其余的属性跟着器件走，但不显示。"""
        def field(name, text, at, just=(), hide=False):
            f = S("property", name, text, S("at", *at))
            return f + ([S("hide", True)] if hide else []) + [
                S("show_name", False), S("do_not_autoplace", False), _effects(just)]

        out = []
        for name, (x, y, way) in p.texts().items():
            angle, just = stored(p.rot, p.mirror, way)
            is_ref = name == "Reference"
            out.append(field(name, p.ref if is_ref else p.value, (x, y, angle), just,
                             hide=p.is_power if is_ref else not p.show_value))
        lib = sym.symbol(p.lib_id)
        rest = {"Footprint": p.fp, "Datasheet": prop(lib, "Datasheet"),
                "Description": prop(lib, "Description"), **p.fields}
        return out + [field(k, v, (p.x, p.y, 0), hide=True) for k, v in rest.items()]

    # ---- 意图 --------------------------------------------------------------------------------
    def intent(self) -> dict[str, set[str]]:
        """描述里的网络：网络名 -> {"U1.3", …}。电源符号和打叉的引脚不算。"""
        nets: dict[str, set[str]] = {}
        for p in self.parts:
            for num, net in p.nets.items():
                if net != "NC" and not p.ref.startswith("#"):
                    nets.setdefault(net, set()).add(f"{p.ref}.{num}")
        return nets

    def save(self, folder: Path) -> Path:
        self.finish()
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / f"{self.name}.kicad_sch"
        f.write_text(self.dump(), encoding="utf-8")
        return f


def _effects(just: tuple = (), size: float = 1.27, bold: bool = False) -> list:
    font = S("font", S("size", size, size), *([S("bold", True)] if bold else []))
    return S("effects", font, *([S("justify", *[S(j)[0] for j in just])] if just else []))


def _stroke(width: float, kind: str, *color) -> list:
    return S("stroke", S("width", width), S("type", S(kind)[0]), *color)
