"""读版图用的三种文件：GDSII、DEF、LEF。只用标准库，供 tools/gds_*.py 画图和统计。

三种文件各管一段：
    LEF     工艺的金属层和通孔，以及每个标准单元的外形、引脚、禁止布线区（没有晶体管）
    DEF     一个设计的布局布线：单元放在哪、每条线走哪几段、电源条在哪
    GDSII   最后交给工厂的几何图形：每一层上的多边形，一直到晶体管

单独运行，看一个文件里有什么：
    python3 tools/gds_read.py asic/gds/build/counter/run/final/gds/counter.gds
    python3 tools/gds_read.py asic/gds/build/counter/run/final/def/counter.def
    python3 tools/gds_read.py asic/gds/build/counter/run/final/def/counter.def --net _02_      一条线的原文和长度
文件可以一次写好几个。
"""
from __future__ import annotations

import gzip
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ───────────────────────────────── GDSII ─────────────────────────────────
# 一个 GDSII 文件是一串“记录”。每条记录：2 字节总长、1 字节记录类型、1 字节数据类型，后面是数据（大端）。
# 只处理画图要用的那些类型，别的一概跳过。
GDS_UNITS, GDS_ENDLIB, GDS_BGNSTR, GDS_STRNAME, GDS_ENDSTR = 0x03, 0x04, 0x05, 0x06, 0x07
GDS_BOUNDARY, GDS_PATH, GDS_SREF, GDS_AREF, GDS_TEXT, GDS_BOX = 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x2D
GDS_LAYER, GDS_DATATYPE, GDS_WIDTH, GDS_XY, GDS_ENDEL, GDS_SNAME, GDS_COLROW = 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13
GDS_TEXTTYPE, GDS_STRING, GDS_STRANS, GDS_MAG, GDS_ANGLE, GDS_PATHTYPE, GDS_BOXTYPE = 0x16, 0x19, 0x1A, 0x1B, 0x1C, 0x21, 0x2E


def real8(b: bytes) -> float:
    """GDSII 的 8 字节浮点数：1 位符号，7 位以 16 为底、偏移 64 的指数，56 位小数。和 IEEE 754 不是一回事。"""
    sign = -1.0 if b[0] & 0x80 else 1.0
    exp = (b[0] & 0x7F) - 64
    return sign * int.from_bytes(b[1:8], "big") / (1 << 56) * 16.0 ** exp


@dataclass
class Ref:
    """对另一个单元的引用（SREF），或者一个阵列（AREF，cols × rows 份）。"""
    name: str
    x: int = 0
    y: int = 0
    mirror: bool = False           # 先沿 x 轴翻转，再旋转
    angle: float = 0.0
    mag: float = 1.0
    cols: int = 1
    rows: int = 1
    dcol: tuple[float, float] = (0.0, 0.0)
    drow: tuple[float, float] = (0.0, 0.0)


@dataclass
class Cell:
    name: str
    polys: list = field(default_factory=list)      # (层, 数据类型, [(x, y), …])，坐标是数据库单位
    refs: list = field(default_factory=list)
    texts: list = field(default_factory=list)      # (层, 类型, x, y, 文字)


@dataclass
class Gds:
    dbu: float                                     # 一个数据库单位是多少微米
    cells: dict[str, Cell]

    def tops(self) -> list[str]:
        used = {r.name for c in self.cells.values() for r in c.refs}
        return [n for n in self.cells if n not in used]


def path_to_poly(pts: list[tuple[int, int]], w: int, ptype: int) -> list[list[tuple[int, int]]]:
    """把一条有宽度的折线拆成矩形（只有横平竖直的线才精确，标准单元和布线都是这样）。"""
    out, h = [], w // 2
    ext = h if ptype == 2 else 0
    for k, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        a = ext if k == 0 else h                   # 中间的拐角补上半个线宽
        b = ext if k == len(pts) - 2 else h
        if y0 == y1:
            s = 1 if x1 >= x0 else -1
            xs = sorted((x0 - s * a, x1 + s * b))
            out.append([(xs[0], y0 - h), (xs[1], y0 - h), (xs[1], y0 + h), (xs[0], y0 + h)])
        elif x0 == x1:
            s = 1 if y1 >= y0 else -1
            ys = sorted((y0 - s * a, y1 + s * b))
            out.append([(x0 - h, ys[0]), (x0 + h, ys[0]), (x0 + h, ys[1]), (x0 - h, ys[1])])
        else:                                      # 斜线：用一个平行四边形近似
            n = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
            dx, dy = -(y1 - y0) / n * h, (x1 - x0) / n * h
            out.append([(int(x0 + dx), int(y0 + dy)), (int(x1 + dx), int(y1 + dy)), (int(x1 - dx), int(y1 - dy)), (int(x0 - dx), int(y0 - dy))])
    return out


def read_gds(path: str | Path) -> Gds:
    data = gzip.open(path, "rb").read() if str(path).endswith(".gz") else Path(path).read_bytes()
    cells: dict[str, Cell] = {}
    cell: Cell | None = None
    dbu = 0.001
    pos, end = 0, len(data)
    kind = 0
    layer = dtype = width = ptype = 0
    pts: list[tuple[int, int]] = []
    ref: Ref | None = None
    text = ""
    while pos + 4 <= end:
        length, rec = struct.unpack_from(">HB", data, pos)
        if length < 4:
            break
        body = data[pos + 4: pos + length]
        pos += length
        if rec == GDS_XY:
            v = struct.unpack(f">{len(body) // 4}i", body)
            pts = list(zip(v[0::2], v[1::2]))
        elif rec == GDS_LAYER:
            layer = struct.unpack(">h", body)[0]
        elif rec in (GDS_DATATYPE, GDS_TEXTTYPE, GDS_BOXTYPE):
            dtype = struct.unpack(">h", body)[0]
        elif rec in (GDS_BOUNDARY, GDS_PATH, GDS_SREF, GDS_AREF, GDS_TEXT, GDS_BOX):
            kind, width, ptype, pts, text = rec, 0, 0, [], ""
            ref = Ref("") if rec in (GDS_SREF, GDS_AREF) else None
        elif rec == GDS_WIDTH:
            width = struct.unpack(">i", body)[0]
        elif rec == GDS_PATHTYPE:
            ptype = struct.unpack(">h", body)[0]
        elif rec == GDS_SNAME and ref is not None:
            ref.name = body.rstrip(b"\0").decode("ascii", "replace")
        elif rec == GDS_STRANS and ref is not None:
            ref.mirror = bool(body[0] & 0x80)
        elif rec == GDS_ANGLE and ref is not None:
            ref.angle = real8(body)
        elif rec == GDS_MAG and ref is not None:
            ref.mag = real8(body)
        elif rec == GDS_COLROW and ref is not None:
            ref.cols, ref.rows = struct.unpack(">2h", body)
        elif rec == GDS_STRING:
            text = body.rstrip(b"\0").decode("utf-8", "replace")
        elif rec == GDS_ENDEL and cell is not None:
            if kind in (GDS_BOUNDARY, GDS_BOX):
                cell.polys.append((layer, dtype, pts[:-1]))          # 最后一个点和第一个重合
            elif kind == GDS_PATH:
                for p in path_to_poly(pts, abs(width), ptype):
                    cell.polys.append((layer, dtype, p))
            elif kind == GDS_TEXT and pts:
                cell.texts.append((layer, dtype, pts[0][0], pts[0][1], text))
            elif ref is not None and pts:
                ref.x, ref.y = pts[0]
                if kind == GDS_AREF and len(pts) >= 3:
                    ref.dcol = ((pts[1][0] - pts[0][0]) / ref.cols, (pts[1][1] - pts[0][1]) / ref.cols)
                    ref.drow = ((pts[2][0] - pts[0][0]) / ref.rows, (pts[2][1] - pts[0][1]) / ref.rows)
                cell.refs.append(ref)
            kind = 0
        elif rec == GDS_STRNAME:
            cell = Cell(body.rstrip(b"\0").decode("ascii", "replace"))
            cells[cell.name] = cell
        elif rec == GDS_ENDSTR:
            cell = None
        elif rec == GDS_UNITS:
            dbu = real8(body[8:16]) * 1e6
        elif rec == GDS_ENDLIB:
            break
    return Gds(dbu, cells)


def _compose(t: tuple, r: Ref, i: int, j: int) -> tuple:
    """把“引用里的变换”接到外层变换 t 后面。变换写成 (a, b, c, d, e, f)：x' = a·x + b·y + e，y' = c·x + d·y + f。"""
    import math
    ang = round(r.angle) % 360
    co, si = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}.get(ang, (math.cos(math.radians(r.angle)), math.sin(math.radians(r.angle))))
    m = -1 if r.mirror else 1
    a, b, c, d = co * r.mag, -si * m * r.mag, si * r.mag, co * m * r.mag
    e = r.x + i * r.dcol[0] + j * r.drow[0]
    f = r.y + i * r.dcol[1] + j * r.drow[1]
    A, B, C, D, E, F = t
    return (A * a + B * c, A * b + B * d, C * a + D * c, C * b + D * d, A * e + B * f + E, C * e + D * f + F)


def flatten(gds: Gds, top: str, want=None, box=None, depth: int = 99, t: tuple = (1, 0, 0, 1, 0, 0), inst: str = ""):
    """逐个产出顶层坐标下的图形：(层, 类型, 点列表, 所在单元名)。
    want：只要这些 (层, 类型)；box：只要和这个矩形（数据库单位）相交的图形。"""
    c = gds.cells[top]
    a, b, cc, d, e, f = t
    ident = t[:4] == (1, 0, 0, 1)
    for layer, dt, pts in c.polys:
        if want is not None and (layer, dt) not in want:
            continue
        q = [(x + e, y + f) for x, y in pts] if ident else [(a * x + b * y + e, cc * x + d * y + f) for x, y in pts]
        if box is not None:
            xs, ys = [p[0] for p in q], [p[1] for p in q]
            if max(xs) < box[0] or min(xs) > box[2] or max(ys) < box[1] or min(ys) > box[3]:
                continue
        yield layer, dt, q, top
    if depth <= 0:
        return
    for r in c.refs:
        if r.name not in gds.cells:
            continue
        for i in range(r.cols):
            for j in range(r.rows):
                nt = _compose(t, r, i, j)
                if box is not None:
                    bb = cell_bbox(gds, r.name)
                    if bb is None:
                        continue
                    cx = [nt[0] * x + nt[1] * y + nt[4] for x in (bb[0], bb[2]) for y in (bb[1], bb[3])]
                    cy = [nt[2] * x + nt[3] * y + nt[5] for x in (bb[0], bb[2]) for y in (bb[1], bb[3])]
                    if max(cx) < box[0] or min(cx) > box[2] or max(cy) < box[1] or min(cy) > box[3]:
                        continue
                yield from flatten(gds, r.name, want, box, depth - 1, nt)


_BBOX: dict[tuple[int, str], tuple | None] = {}


def cell_bbox(gds: Gds, name: str) -> tuple | None:
    """一个单元（连同它引用的单元）的外框，数据库单位。"""
    key = (id(gds), name)
    if key in _BBOX:
        return _BBOX[key]
    _BBOX[key] = None
    c = gds.cells[name]
    xs: list[float] = []
    ys: list[float] = []
    for _, _, pts in c.polys:
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    for r in c.refs:
        if r.name not in gds.cells:
            continue
        bb = cell_bbox(gds, r.name)
        if bb is None:
            continue
        for i, j in ((0, 0), (r.cols - 1, r.rows - 1)):
            t = _compose((1, 0, 0, 1, 0, 0), r, i, j)
            xs += [t[0] * x + t[1] * y + t[4] for x in (bb[0], bb[2]) for y in (bb[1], bb[3])]
            ys += [t[2] * x + t[3] * y + t[5] for x in (bb[0], bb[2]) for y in (bb[1], bb[3])]
    _BBOX[key] = (min(xs), min(ys), max(xs), max(ys)) if xs else None
    return _BBOX[key]


# ───────────────────────────────── LEF ─────────────────────────────────
@dataclass
class Macro:
    """标准单元（或硬宏）的外形。坐标是微米，原点在左下角。"""
    name: str
    w: float = 0.0
    h: float = 0.0
    cls: str = ""
    pins: dict = field(default_factory=dict)       # 引脚名 → {"dir", "use", "rects": [(层, x0, y0, x1, y1)]}
    obs: list = field(default_factory=list)        # [(层, x0, y0, x1, y1)]


@dataclass
class Lef:
    macros: dict[str, Macro] = field(default_factory=dict)
    layers: dict[str, dict] = field(default_factory=dict)       # 层名 → {"type", "dir", "width", "pitch", …}
    vias: dict[str, list] = field(default_factory=dict)         # 通孔名 → [(层, x0, y0, x1, y1)]


def read_lef(path: str | Path, into: Lef | None = None) -> Lef:
    """读工艺 LEF 或单元 LEF。只取画图和统计要用的字段。"""
    lef = into or Lef()
    macro: Macro | None = None
    pin: str | None = None
    layer = ""                                     # 当前图形所在的层
    tech_layer: str | None = None
    via: str | None = None
    in_obs = False
    for line in open(path, encoding="utf-8", errors="replace"):
        t = line.replace(";", " ").split()
        if not t or t[0].startswith("#"):
            continue
        k = t[0]
        if macro is None and via is None and tech_layer is None:
            if k == "MACRO":
                macro = Macro(t[1])
                pin, in_obs = None, False
            elif k == "LAYER" and len(t) == 2:
                tech_layer = t[1]
                lef.layers.setdefault(tech_layer, {"order": len(lef.layers)})
            elif k == "VIA" and len(t) >= 2:
                via = t[1]
                lef.vias[via] = []
            elif k == "VIARULE":
                tech_layer = t[1]                  # 跳过整段（以 END 名字 结束）
                lef.layers.pop(tech_layer, None)
            continue
        if tech_layer is not None:
            if k == "END" and len(t) > 1 and t[1] == tech_layer:
                tech_layer = None
            elif tech_layer in lef.layers:
                d = lef.layers[tech_layer]
                if k == "TYPE":
                    d["type"] = t[1]
                elif k == "DIRECTION":
                    d["dir"] = t[1]
                elif k in ("WIDTH", "PITCH", "SPACING", "THICKNESS", "HEIGHT") and len(t) > 1:
                    d.setdefault(k.lower(), float(t[1]))
                elif k == "RESISTANCE" and len(t) > 1:
                    d.setdefault("res", float(t[-1]))
            continue
        if via is not None:
            if k == "END" and len(t) > 1 and t[1] == via:
                via = None
            elif k == "LAYER":
                layer = t[1]
            elif k == "RECT":
                lef.vias[via].append((layer, *map(float, t[1:5])))
            continue
        assert macro is not None
        if k == "END" and len(t) > 1 and t[1] == macro.name:
            lef.macros[macro.name] = macro
            macro = None
        elif k == "PIN":
            pin = t[1]
            macro.pins[pin] = {"dir": "", "use": "", "rects": []}
        elif k == "END" and pin is not None and len(t) > 1 and t[1] == pin:
            pin = None
        elif k == "OBS":
            in_obs = True
        elif k == "END" and len(t) == 1 and in_obs and pin is None:
            in_obs = False
        elif k == "SIZE":
            macro.w, macro.h = float(t[1]), float(t[3])
        elif k == "CLASS" and pin is None:
            macro.cls = " ".join(t[1:])
        elif k == "DIRECTION" and pin is not None:
            macro.pins[pin]["dir"] = t[1]
        elif k == "USE" and pin is not None:
            macro.pins[pin]["use"] = t[1]
        elif k == "LAYER":
            layer = t[1]
        elif k == "RECT":
            v = [float(x) for x in t[1:] if re.fullmatch(r"-?[\d.]+(e-?\d+)?", x)][:4]
            if len(v) == 4:
                (macro.pins[pin]["rects"] if pin is not None else macro.obs).append((layer, *v))
    return lef


# ───────────────────────────────── DEF ─────────────────────────────────
@dataclass
class Inst:
    name: str
    cell: str
    x: int                                          # 放好以后左下角的坐标（数据库单位）
    y: int
    orient: str                                     # N S FN FS（行里的单元只有这四种），硬宏还可能是 E W FE FW
    fixed: bool = False
    source: str = ""                                # TIMING = 流程自己加的缓冲器等，DIST = 填充，空 = 网表里原来就有


@dataclass
class Seg:
    """一段连线（或一个通孔）。通孔时 x0, y0 == x1, y1，via 是通孔名。"""
    layer: str
    x0: int
    y0: int
    x1: int
    y1: int
    w: int = 0                                      # 0 = 用这一层的默认线宽
    via: str = ""
    shape: str = ""                                 # 电源网络：STRIPE / FOLLOWPIN / RING …


@dataclass
class Net:
    name: str
    pins: list = field(default_factory=list)        # [(单元名或 PIN, 引脚)]
    segs: list = field(default_factory=list)
    use: str = "SIGNAL"


@dataclass
class Def:
    design: str = ""
    unit: int = 1000                                # 每微米多少个数据库单位
    die: tuple[int, int, int, int] = (0, 0, 0, 0)
    rows: list = field(default_factory=list)        # (名字, x, y, 方向, 个数, 步长)
    tracks: list = field(default_factory=list)      # (X/Y, 起点, 个数, 步长, 层)
    insts: dict[str, Inst] = field(default_factory=dict)
    ports: dict[str, dict] = field(default_factory=dict)        # 端口名 → {"dir", "use", "net", "rects"}
    nets: dict[str, Net] = field(default_factory=dict)
    snets: dict[str, Net] = field(default_factory=dict)
    vias: dict[str, dict] = field(default_factory=dict)

    @property
    def core(self) -> tuple[int, int, int, int]:
        """摆单元的区域：所有行的外框。"""
        xs = [r[1] for r in self.rows] + [r[1] + r[4] * r[5] for r in self.rows]
        ys = [r[2] for r in self.rows]
        return (min(xs), min(ys), max(xs), max(ys) + 2720)      # sky130_fd_sc_hd 的行高 2.72 µm

    def um(self, v: float) -> float:
        return v / self.unit


def _route(tokens: list[str], special: bool) -> list[Seg]:
    """解析 + ROUTED / NEW 后面的一串：层名、（线宽）、点、通孔。点里的 * 表示和前一个点相同。"""
    segs: list[Seg] = []
    i, n = 0, len(tokens)
    layer, width, shape = "", 0, ""
    last: tuple[int, int] | None = None
    fresh = True                                    # 下一个记号是层名
    while i < n:
        t = tokens[i]
        if t in ("ROUTED", "FIXED", "COVER", "NEW"):
            fresh = True
            last = None
            shape = ""
            i += 1
            continue
        if fresh:
            layer, fresh = t, False
            width = 0
            i += 1
            if special and i < n and re.fullmatch(r"\d+", tokens[i]):
                width = int(tokens[i])
                i += 1
            continue
        if t == "SHAPE":
            shape = tokens[i + 1]
            i += 2
            continue
        if t in ("TAPER", "+", "STYLE"):
            i += 1
            continue
        if t == "TAPERRULE":
            i += 2
            continue
        if t == "RECT":                             # RECT ( dx0 dy0 dx1 dy1 )：在当前点旁边补一小块金属
            j = tokens.index(")", i)
            v = [int(x) for x in tokens[i + 2: j]]
            if last is not None and len(v) == 4:
                segs.append(Seg(layer, last[0] + v[0], last[1] + v[1], last[0] + v[2], last[1] + v[3], -1))
            i = j + 1
            continue
        if t == "(":
            j = tokens.index(")", i)
            p = tokens[i + 1: j]
            x = last[0] if p[0] == "*" and last else int(p[0])
            y = last[1] if p[1] == "*" and last else int(p[1])
            if last is not None:
                segs.append(Seg(layer, last[0], last[1], x, y, width, shape=shape))
            last = (x, y)
            i = j + 1
            continue
        if last is not None and re.match(r"[A-Za-z_]", t):       # 通孔：放在当前点上
            segs.append(Seg(layer, last[0], last[1], last[0], last[1], 0, via=t, shape=shape))
        i += 1
    return segs


def read_def(path: str | Path) -> Def:
    d = Def()
    text = gzip.open(path, "rt").read() if str(path).endswith(".gz") else Path(path).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^DESIGN\s+(\S+)", text, re.M)
    d.design = m.group(1) if m else ""
    m = re.search(r"UNITS DISTANCE MICRONS (\d+)", text)
    d.unit = int(m.group(1)) if m else 1000
    m = re.search(r"DIEAREA((?:\s*\(\s*-?\d+\s+-?\d+\s*\))+)", text)
    if m:
        v = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
        d.die = (min(v[0::2]), min(v[1::2]), max(v[0::2]), max(v[1::2]))
    for m in re.finditer(r"^ROW\s+(\S+)\s+\S+\s+(-?\d+)\s+(-?\d+)\s+(\S+)\s+DO\s+(\d+)\s+BY\s+\d+\s+STEP\s+(\d+)", text, re.M):
        d.rows.append((m[1], int(m[2]), int(m[3]), m[4], int(m[5]), int(m[6])))
    for m in re.finditer(r"^TRACKS\s+([XY])\s+(-?\d+)\s+DO\s+(\d+)\s+STEP\s+(\d+)\s+LAYER\s+(\S+)", text, re.M):
        d.tracks.append((m[1], int(m[2]), int(m[3]), int(m[4]), m[5]))

    def section(name: str) -> list[str]:
        """取出 “NAME n ;” 到 “END NAME” 之间的内容，按分号切成一条一条。"""
        a = re.search(rf"^{name}\s+\d+\s*;", text, re.M)
        if not a:
            return []
        b = text.find(f"\nEND {name}", a.end())
        return [s for s in re.split(r"\s;\s*(?=-|$)", text[a.end(): b].strip() + "\n") if s.strip().startswith("-")]

    for s in section("VIAS"):
        t = s.split()
        v: dict = {"layers": [], "rects": []}
        if "LAYERS" in t:
            k = t.index("LAYERS")
            v["layers"] = t[k + 1: k + 4]
        for key, cnt in (("CUTSIZE", 2), ("CUTSPACING", 2), ("ENCLOSURE", 4), ("ROWCOL", 2)):
            if key in t:
                k = t.index(key)
                v[key.lower()] = [int(x) for x in t[k + 1: k + 1 + cnt]]
        d.vias[t[1]] = v
    for s in section("COMPONENTS"):
        t = s.split()
        inst = Inst(t[1].replace("\\", ""), t[2], 0, 0, "N")
        for k, w in enumerate(t):
            if w in ("PLACED", "FIXED", "COVER"):
                inst.x, inst.y, inst.orient = int(t[k + 2]), int(t[k + 3]), t[k + 5]
                inst.fixed = w != "PLACED"
            elif w == "SOURCE":
                inst.source = t[k + 1]
        d.insts[inst.name] = inst
    for s in section("PINS"):
        t = s.split()
        p: dict = {"dir": "", "use": "", "net": t[t.index("NET") + 1].replace("\\", "") if "NET" in t else "", "rects": []}
        rects: list = []
        for k, w in enumerate(t):
            if w == "DIRECTION":
                p["dir"] = t[k + 1]
            elif w == "USE":
                p["use"] = t[k + 1]
            elif w == "LAYER":
                nums = [int(x) for x in re.findall(r"-?\d+", " ".join(t[k + 2: k + 14]))][:4]
                rects.append((t[k + 1], *nums))
            elif w in ("PLACED", "FIXED", "COVER"):
                x, y, o = int(t[k + 2]), int(t[k + 3]), t[k + 5]
                for ly, x0, y0, x1, y1 in rects:
                    if o in ("S", "FS"):
                        x0, y0, x1, y1 = -x1, -y1, -x0, -y0
                    p["rects"].append((ly, x + x0, y + y0, x + x1, y + y1))
                rects = []
        d.ports[t[1].replace("\\", "")] = p
    for name, dest in (("SPECIALNETS", d.snets), ("NETS", d.nets)):
        for s in section(name):
            head, *rest = re.split(r"\s\+\s(?=ROUTED|FIXED|COVER|USE|SOURCE|PROPERTY|WEIGHT|NONDEFAULTRULE)", s)
            t = head.split()
            net = Net(t[1].replace("\\", ""))
            net.pins = [(a.replace("\\", ""), b) for a, b in re.findall(r"\(\s*(\S+)\s+(\S+)[^)]*\)", head)]
            for part in rest:
                w = part.split()
                if w[0] == "USE":
                    net.use = w[1]
                elif w[0] in ("ROUTED", "FIXED", "COVER"):
                    net.segs += _route(w, name == "SPECIALNETS")
            dest[net.name] = net
    return d


# ───────────────────────────────── 命令行 ─────────────────────────────────
LAYER_NAMES = {    # sky130 的（层号，类型）：画晶体管和连线的那些
    (64, 20): "N 阱", (65, 20): "扩散区", (65, 44): "接阱的扩散区", (66, 20): "多晶硅（栅极）", (66, 44): "接触孔：扩散区或多晶硅到局部互连", (67, 20): "局部互连",
    (67, 44): "接触孔：局部互连到第 1 层金属", (68, 20): "第 1 层金属", (68, 44): "通孔：第 1 层到第 2 层", (69, 20): "第 2 层金属", (69, 44): "通孔：第 2 层到第 3 层",
    (70, 20): "第 3 层金属", (70, 44): "通孔：第 3 层到第 4 层", (71, 20): "第 4 层金属", (71, 44): "通孔：第 4 层到第 5 层", (72, 20): "第 5 层金属"}


def show_net(path: Path, d: Def, name: str) -> int:
    """DEF 里一条线的原文；每一段多长，一共多长，换了几次层。"""
    m = re.search(rf"^\s*- {re.escape(name)} [^;]*;", path.read_text(encoding="utf-8"), re.M)
    if name not in d.nets or not m:
        print("没有这条线：", name)
        return 1
    print(m[0].strip("\n"))
    by, vias = {}, 0
    for s in d.nets[name].segs:
        vias += bool(s.via)
        if not s.via and s.w >= 0:
            by[s.layer] = by.get(s.layer, 0) + abs(s.x1 - s.x0) + abs(s.y1 - s.y0)
    print(f"  连着 {len(d.nets[name].pins)} 个引脚；" + " + ".join(f"{ly} {d.um(v):.3f}" for ly, v in sorted(by.items())) + (f" = {d.um(sum(by.values())):.3f} µm" if len(by) > 1 else " µm") + f"；通孔 {vias} 个")
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    net = argv[argv.index("--net") + 1] if "--net" in argv else ""
    return max(look(Path(x), net) for x in argv if x not in ("--net", net))


def look(p: Path, net: str) -> int:
    if not p.is_file():
        from gds import no_file
        no_file(str(p))
    name = p.name[:-3] if p.name.endswith(".gz") else p.name
    if name.endswith(".gds"):
        g = read_gds(p)
        n = sum(len(c.polys) for c in g.cells.values())
        print(f"{p.name}：{p.stat().st_size:,} 字节，坐标单位 {g.dbu * 1000:g} nm，{len(g.cells)} 种单元，{n:,} 个多边形，顶层 {', '.join(g.tops())}")
        for top in g.tops()[:1]:
            bb = cell_bbox(g, top)
            if bb:
                print(f"  {top}：{(bb[2] - bb[0]) * g.dbu:.2f} × {(bb[3] - bb[1]) * g.dbu:.2f} µm，引用了 {len(g.cells[top].refs):,} 次别的单元")
            count: dict = {}
            for ly, dt, _, _ in flatten(g, top):
                count[(ly, dt)] = count.get((ly, dt), 0) + 1
            print(f"  展平之后 {sum(count.values()):,} 个多边形，{len(count)} 种（层/类型）")
            for key, v in sorted(count.items()):
                if key in LAYER_NAMES:
                    print(f"    {key[0]:>4}/{key[1]:<3} {v:>9,}  {LAYER_NAMES[key]}")
            rest = [v for k, v in count.items() if k not in LAYER_NAMES]
            print(f"    其余 {len(rest)} 种 {sum(rest):,} 个：注入区、引脚的标记、单元的边界")
    elif name.endswith(".def"):
        d = read_def(p)
        if net:
            return show_net(p, d, net)
        print(f"{p.name}：设计 {d.design}，芯片 {d.um(d.die[2] - d.die[0]):g} × {d.um(d.die[3] - d.die[1]):g} µm，{len(d.rows)} 行")
        print(f"  单元 {len(d.insts):,} 个，端口 {len(d.ports)} 个，信号线 {len(d.nets):,} 条，电源线 {len(d.snets)} 条")
    elif name.endswith((".lef", ".tlef")):
        lf = read_lef(p)
        print(f"{p.name}：{len(lf.macros)} 个单元，{len(lf.layers)} 层，{len(lf.vias)} 种通孔")
    else:
        print("认不出的文件类型：", p)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
