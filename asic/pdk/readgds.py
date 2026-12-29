"""读 GDS：一个文件里全部的图形。八十行，只用标准库。

    python3 readgds.py                      单元库里有哪些单元（没装全套工艺库时，只有 data/ 里的几个）
    python3 readgds.py records inv_1        头二十几条记录，一个字节一个字节地认
    python3 readgds.py layers inv_1         这个单元用了哪些层，各有几个图形、多大面积
    python3 readgds.py layers 文件.gds      换一个文件，看它的顶层单元（连同它引用的单元）

GDSII 是 1978 年前后定下来的格式，写磁带用的。整个文件是一串记录，每条记录：两个字节的总长，一个字节说这是什么，一个字节说
数据是什么类型，然后是数据。整数的高位在前。看懂十种记录，就能读任何一份版图。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

NAMES = {0x00: "HEADER", 0x01: "BGNLIB", 0x02: "LIBNAME", 0x03: "UNITS", 0x04: "ENDLIB", 0x05: "BGNSTR", 0x06: "STRNAME", 0x07: "ENDSTR", 0x08: "BOUNDARY", 0x09: "PATH",
         0x0A: "SREF", 0x0B: "AREF", 0x0C: "TEXT", 0x0D: "LAYER", 0x0E: "DATATYPE", 0x0F: "WIDTH", 0x10: "XY", 0x11: "ENDEL", 0x12: "SNAME", 0x13: "COLROW", 0x16: "TEXTTYPE",
         0x17: "PRESENTATION", 0x19: "STRING", 0x1A: "STRANS", 0x1B: "MAG", 0x1C: "ANGLE", 0x21: "PATHTYPE", 0x2B: "PROPATTR", 0x2C: "PROPVALUE"}


def real8(b: bytes) -> float:
    """八个字节的浮点数，比 IEEE 754 还早：一位符号，七位指数（底数是 16，减去 64），五十六位小数。"""
    return (-1 if b[0] & 0x80 else 1) * int.from_bytes(b[1:], "big") / 2 ** 56 * 16.0 ** ((b[0] & 0x7F) - 64)


def records(data: bytes):
    """一条一条地给出：(在文件里的位置, 名字, 解开的数据)。"""
    p = 0
    while p < len(data):
        n, what, kind = struct.unpack_from(">HBB", data, p)      # 长度、种类、类型
        body = data[p + 4: p + n]
        if kind in (1, 2):
            v = struct.unpack(f">{len(body) // 2}h", body)       # 两个字节的整数
        elif kind == 3:
            v = struct.unpack(f">{len(body) // 4}i", body)       # 四个字节的整数，坐标
        elif kind == 5:
            v = tuple(real8(body[k:k + 8]) for k in range(0, len(body), 8))
        elif kind == 6:
            v = body.rstrip(b"\0").decode("ascii", "replace")
        else:
            v = ()
        yield p, NAMES.get(what, f"0x{what:02X}"), v
        if what == 0x04:                         # ENDLIB：后面全是填空的 0
            return
        p += n


def cells(file: Path) -> dict[str, dict]:
    """{单元名: {"polys": [(层, 类型, [(x, y) …])], "refs": [(单元, x, y, 上下翻转, 角度)], "texts": [(层, 类型, x, y, 字)]}}，坐标都是微米。"""
    out, cur, el, um = {}, None, {}, 0.001
    for _, name, v in records(Path(file).read_bytes()):
        if name == "UNITS":
            um = v[1] * 1e6                                              # 一格是多少米
        elif name == "STRNAME":
            cur = out[v] = {"polys": [], "refs": [], "texts": []}
        elif name in ("BOUNDARY", "PATH", "SREF", "AREF", "TEXT"):
            el = {"kind": name}
        elif name == "ENDEL" and cur is not None:
            pts = [(x * um, y * um) for x, y in zip(el["XY"][0::2], el["XY"][1::2])]
            if el["kind"] == "BOUNDARY":
                cur["polys"].append((el["LAYER"][0], el["DATATYPE"][0], pts[:-1]))      # 最后一点又回到第一点，不要
            elif el["kind"] == "PATH":                                   # 一条折线加一个宽度：一段一段换成矩形
                r, tip = el["WIDTH"][0] * um / 2, el.get("PATHTYPE", (0,))[0] == 2       # 类型 2：两头各多出半个宽度
                for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                    dx, dy = (r if y0 != y1 or tip else 0), (r if x0 != x1 or tip else 0)
                    a, b, c, d = min(x0, x1) - dx, min(y0, y1) - dy, max(x0, x1) + dx, max(y0, y1) + dy
                    cur["polys"].append((el["LAYER"][0], el["DATATYPE"][0], [(a, b), (c, b), (c, d), (a, d)]))
            elif el["kind"] == "SREF":
                cur["refs"].append((el["SNAME"], *pts[0], bool(el.get("STRANS", (0,))[0] & 0x8000), el.get("ANGLE", (0,))[0]))
            elif el["kind"] == "TEXT":
                cur["texts"].append((el["LAYER"][0], el["TEXTTYPE"][0], *pts[0], el["STRING"]))
            else:
                raise SystemExit(f"这个小程序不认识 {el['kind']}，用 tools/gds_read.py")
        else:
            el[name] = v
    return out


def flat(lib: dict, top: str) -> list[tuple[int, int, list]]:
    """把引用的单元一层一层展开，全部换成顶层的坐标。"""
    out = list(lib[top]["polys"])
    for name, x, y, flip, angle in lib[top]["refs"]:
        c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[round(angle) % 360]
        for layer, typ, pts in flat(lib, name):
            pts = [(px, -py if flip else py) for px, py in pts]
            out.append((layer, typ, [(x + c * px - s * py, y + s * px + c * py) for px, py in pts]))
    return out


def area(pts: list) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


# ───────────────────────── 命令 ─────────────────────────
def show_records(file: Path, cell: str, n: int = 27) -> None:
    """文件开头的几条，和这个单元里的头两个图形。"""
    data, on, k = file.read_bytes(), True, 0
    print("  位置      字节                      种类        内容")
    for p, name, v in records(data):
        if name == "BGNSTR":
            on = False
        if name == "STRNAME" and v.endswith("__" + cell):
            on, k = True, max(k, 6)
        if not on:
            continue
        size = struct.unpack_from(">H", data, p)[0]
        raw = data[p:p + min(size, 8)].hex(" ")
        text = v if isinstance(v, str) else " ".join(f"{x:g}" for x in v)
        print(f"{p:>8}  {raw + (' …' if size > 8 else ''):<26}{name:<12}{text[:64]}")
        k += 1
        if k == n:
            return


def main(argv: list[str]) -> int:
    from kit import CELL_GDS, DATA, pad, path
    what, name = (argv + ["", ""])[:2] if argv else ("", "")
    file = Path(name) if name.endswith(".gds") else path(CELL_GDS)
    if what == "records":
        show_records(file, name or "inv_1")
        return 0
    lib = cells(file)
    if not what:
        print(f"{file.name}：{file.stat().st_size:,} 字节，{len(lib)} 个单元，{sum(len(c['polys']) for c in lib.values()):,} 个多边形")
        print("  " + "  ".join(n.split("__")[-1] for n in list(lib)[:12]) + " …")
        return 0
    used = {r[0] for c in lib.values() for r in c["refs"]}
    top = next((n for n in lib if n not in used and (n.endswith("__" + name) or name.endswith(".gds"))), None)
    if top is None:
        sys.exit(f"没有这个单元：{name}")
    zh = {(int(a), int(b)): (n, t) for a, b, n, t, *_ in (x.split(",") for x in (DATA / "layers.csv").read_text(encoding="utf-8").splitlines()[1:])}
    count: dict = {}
    for layer, typ, pts in flat(lib, top):
        n, s = count.get((layer, typ), (0, 0.0))
        count[layer, typ] = (n + 1, s + area(pts))
    print(f"{top}：{len(count)} 种层")
    print("   层号      图形   面积 µm²   名字        是什么")
    for key, (n, s) in sorted(count.items()):
        a, b = zh.get(key, ("?", "这里没有收"))
        print(f"  {key[0]:>3}/{key[1]:<4}{n:>8,}{s:>11.3f}   {pad(a, 12)}{b}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
