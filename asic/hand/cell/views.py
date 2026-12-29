"""把画好的单元写成别的工具认识的几份文件：GDS（每层的图形）、LEF（外形和引脚）、SPICE（晶体管）。只用标准库。

GDS 是一串记录，每条记录开头四个字节：总长、种类、数据类型。写它只要这一个文件；读它在 tools/gds_read.py。
"""
from __future__ import annotations

import struct
from pathlib import Path

from stick import LAYER, ROW, Cell, merge_lines

LABEL = {"li1": (67, 5, 16), "met1": (68, 5, 16)}                 # 引脚的文字、引脚的图形各在哪一号


def _rec(kind: int, typ: int, data: bytes = b"") -> bytes:
    data += b"\0" * (len(data) % 2)
    return struct.pack(">HBB", len(data) + 4, kind, typ) + data


def _real8(v: float) -> bytes:
    """GDS 的浮点数：7 位指数，底是 16。"""
    e = 64
    while v >= 1:
        v, e = v / 16, e + 1
    while v < 1 / 16:
        v, e = v * 16, e - 1
    return bytes([e]) + int(v * (1 << 56)).to_bytes(7, "big")


def _box(layer: int, kind: int, r: tuple) -> bytes:
    x0, y0, x1, y1 = r
    pts = (x0, y0, x1, y0, x1, y1, x0, y1, x0, y0)
    return _rec(8, 0) + _rec(0x0D, 2, struct.pack(">h", layer)) + _rec(0x0E, 2, struct.pack(">h", kind)) + _rec(0x10, 3, struct.pack(">10i", *pts)) + _rec(0x11, 0)


def _text(layer: int, kind: int, s: str, x: int, y: int) -> bytes:
    return (_rec(0x0C, 0) + _rec(0x0D, 2, struct.pack(">h", layer)) + _rec(0x16, 2, struct.pack(">h", kind)) + _rec(0x10, 3, struct.pack(">2i", x, y))
            + _rec(0x19, 6, s.encode()) + _rec(0x11, 0))


def _ref(name: str, x: int, y: int, orient: str, w: int) -> bytes:
    """放一个别的单元。x、y 是它外框的左下角；方向的名字和 DEF 一样：MX 上下翻，MY 左右翻，R180 转半圈。"""
    flip, turn = orient in ("MX", "MY"), orient in ("MY", "R180")
    at = {"R0": (x, y), "MX": (x, y + ROW), "MY": (x + w, y), "R180": (x + w, y + ROW)}[orient]
    return (_rec(0x0A, 0) + _rec(0x12, 6, name.encode()) + (_rec(0x1A, 1, b"\x80\0") if flip else b"") + (_rec(0x1C, 5, _real8(180)) if turn else b"")
            + _rec(0x10, 3, struct.pack(">2i", *at)) + _rec(0x11, 0))


def gds_file(parts: dict[str, bytes]) -> bytes:
    """parts：{单元名: 里面的元素}。日期写死，同样的图形写出来的文件一个字节也不差。"""
    day = struct.pack(">12h", *(2026, 12, 28, 0, 0, 0) * 2)
    out = _rec(0, 2, struct.pack(">h", 600)) + _rec(1, 2, day) + _rec(2, 6, b"HAND") + _rec(3, 5, _real8(1e-3) + _real8(1e-9))
    for name, body in parts.items():
        out += _rec(5, 2, day) + _rec(6, 6, name.encode()) + body + _rec(7, 0)
    return out + _rec(4, 0)


def pin_shapes(c: Cell, s: dict) -> dict[str, dict[str, list]]:
    """每个引脚在 li1、met1 上的图形。met1 有的话就只交出 met1，布线工具从上面接。"""
    out = {}
    for p in c.pins:
        got = {k: [r for r, n in s[k] if n == p] for k in ("met1", "li1")}
        out[p] = {k: v for k, v in got.items() if v}
    return out


def body(c: Cell, s: dict) -> bytes:
    b = b""
    for name, (layer, kind) in LAYER.items():
        for r in merge_lines([r for r, _ in s[name]]):
            b += _box(layer, kind, r)
    b += _box(236, 0, (0, 0, c.width, ROW))
    for p, shapes in pin_shapes(c, s).items():
        k = next(iter(shapes))
        r = max(shapes[k], key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
        text, kind, pin = LABEL[k]
        x, y = (r[0] + r[2]) // 2, (r[1] + r[3]) // 2
        b += _box(text, pin, (x - 70, y - 70, x + 70, y + 70)) + _text(text, kind, p, x, y)
    for net, y, well, layer, kind in (("VGND", 0, "VNB", (122, 16), (64, 59)), ("VPWR", ROW, "VPB", (64, 16), (64, 5))):
        r = (145, y - 85, 315, y + 85)
        b += _box(68, 16, r) + _text(68, 5, net, 230, y) + _box(*layer, r) + _text(*kind, well, 230, y)
    return b


def lef(c: Cell, s: dict) -> str:
    um = lambda r: " ".join(f"{v / 1000:.3f}" for v in r)
    way = {"in": "INPUT", "out": "OUTPUT", "tri": "OUTPUT TRISTATE", "clock": "INPUT"}
    t = [f"MACRO {c.name}", "  CLASS CORE ;", f"  FOREIGN {c.name} ;", "  ORIGIN  0.000000  0.000000 ;", f"  SIZE  {c.width / 1000:.6f} BY  2.720000 ;", "  SYMMETRY X Y R90 ;", "  SITE unithd ;"]
    for p, shapes in pin_shapes(c, s).items():
        t += [f"  PIN {p}", f"    DIRECTION {way[c.pins[p]]} ;", f"    USE {'CLOCK' if c.pins[p] == 'clock' else 'SIGNAL'} ;", "    PORT"]
        for k, rs in shapes.items():
            t += [f"      LAYER {k} ;"] + [f"        RECT {um(r)} ;" for r in merge_lines(rs)]
        t += ["    END", f"  END {p}"]
    for p, use, y in (("VGND", "GROUND", 0), ("VPWR", "POWER", ROW)):
        t += [f"  PIN {p}", "    DIRECTION INOUT ;", "    SHAPE ABUTMENT ;", f"    USE {use} ;", "    PORT", "      LAYER met1 ;", f"        RECT {um((0, y - 240, c.width, y + 240))} ;", "    END", f"  END {p}"]
    for p, use, layer, r in (("VNB", "GROUND", "pwell", (145, -85, 315, 85)), ("VPB", "POWER", "nwell", (-190, 1305, c.width + 190, 2910))):
        t += [f"  PIN {p}", "    DIRECTION INOUT ;", f"    USE {use} ;", "    PORT", f"      LAYER {layer} ;", f"        RECT {um(r)} ;", "    END", f"  END {p}"]
    t += ["  OBS"]
    mine = set(c.pins)
    for k in ("li1", "met1"):
        rs = [r for r, n in s[k] if n not in mine and not (k == "met1" and n in ("VPWR", "VGND"))]
        if rs:
            t += [f"      LAYER {k} ;"] + [f"        RECT {um(r)} ;" for r in merge_lines(rs)]
    return "\n".join(t + ["  END", f"END {c.name}", ""])


LEF_HEAD = 'VERSION 5.7 ;\nBUSBITCHARS "[]" ;\nDIVIDERCHAR "/" ;\n'


def save(cells: list[Cell], folder: Path, stem: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    drawn = [(c, c.finish()) for c in cells]
    (folder / f"{stem}.gds").write_bytes(gds_file({c.name: body(c, s) for c, s in drawn}))
    (folder / f"{stem}.lef").write_text(LEF_HEAD + "".join(lef(c, s) for c, s in drawn) + "END LIBRARY\n", encoding="utf-8")
    (folder / f"{stem}.spice").write_text("".join(c.spice() for c in cells), encoding="utf-8")
