"""小版图：用文字写，变成 GDS。只用标准库。

    python3 draw.py broken/width.txt            看有哪些图形
    python3 draw.py broken/width.txt out.gds    写成 GDS，Magic、KLayout 都能打开

一行一个矩形：  层  左 下 右 上     （µm，0.005 的整数倍）      # 后面是说明，行尾一个 ! 表示不许动
一行一个名字：  name 层 x y 名字     （写在这一层的图形上，提取工具用它给线起名字）
"""
from __future__ import annotations

import csv
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUM = {r["name"]: (int(r["layer"]), int(r["datatype"])) for r in csv.DictReader(open(HERE / "data" / "layers.csv", encoding="utf-8")) if r["kind"] != "label"}
GRID = 0.005


class Bad(ValueError):
    pass


def parse(text: str) -> tuple[list, list]:
    """（[(层, x0, y0, x1, y1, 不许动)]，[(层, x, y, 名字)]）"""
    rects, names = [], []
    for n, line in enumerate(text.splitlines(), 1):
        w = line.split("#")[0].split()
        if not w:
            continue
        try:
            if w[0] == "name":
                names.append((w[1], float(w[2]), float(w[3]), w[4]))
                continue
            x0, y0, x1, y1 = map(float, w[1:5])
        except (ValueError, IndexError):
            raise Bad(f"第 {n} 行看不懂：{line.strip()}。应当是：层 左 下 右 上") from None
        if w[0] not in NUM:
            raise Bad(f"第 {n} 行：没有 {w[0]} 这一层")
        if x0 >= x1 or y0 >= y1:
            raise Bad(f"第 {n} 行：右要比左大，上要比下大")
        for v in (x0, y0, x1, y1):
            if abs(v / GRID - round(v / GRID)) > 1e-6:
                raise Bad(f"第 {n} 行：{v} 不是 0.005 的整数倍")
        rects.append((w[0], *(round(v, 4) for v in (x0, y0, x1, y1)), w[5:6] == ["!"]))
    return rects, names


def load(path) -> tuple[list, list]:
    return parse(Path(path).read_text(encoding="utf-8"))


def rec(what: int, kind: int, body: bytes = b"") -> bytes:
    body += b"\0" * (len(body) % 2)
    return struct.pack(">HBB", len(body) + 4, what, kind) + body


def real8(v: float) -> bytes:
    e = 64
    while v < 1 / 16:
        v, e = v * 16, e - 1
    while v >= 1:
        v, e = v / 16, e + 1
    return bytes([e]) + round(v * 2 ** 56).to_bytes(7, "big")


def gds(rects: list, names: list, path: Path, top: str = "small") -> None:
    """十几种记录就够写出一份完整的 GDS。"""
    date = struct.pack(">12h", *([2026, 12, 28, 0, 0, 0] * 2))
    out = rec(0, 2, struct.pack(">h", 600)) + rec(1, 2, date) + rec(2, 6, b"small") + rec(3, 5, real8(0.001) + real8(1e-9)) + rec(5, 2, date) + rec(6, 6, top.encode())
    u = lambda v: round(v * 1000)                                        # noqa: E731  微米 → 0.001 µm 一格
    for layer, x0, y0, x1, y1, *_ in rects:
        xy = [u(v) for v in (x0, y0, x1, y0, x1, y1, x0, y1, x0, y0)]
        out += rec(8, 0) + rec(13, 2, struct.pack(">h", NUM[layer][0])) + rec(14, 2, struct.pack(">h", NUM[layer][1])) + rec(16, 3, struct.pack(">10i", *xy)) + rec(17, 0)
    for layer, x, y, s in names:
        out += rec(12, 0) + rec(13, 2, struct.pack(">h", NUM[layer][0])) + rec(22, 2, struct.pack(">h", 5)) + rec(16, 3, struct.pack(">2i", u(x), u(y))) + rec(25, 6, s.encode()) + rec(17, 0)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(out + rec(7, 0) + rec(4, 0))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        r, n = load(sys.argv[1])
    except Bad as e:
        sys.exit(f"FAIL  {e}")
    for layer, x0, y0, x1, y1, fixed in r:
        print(f"  {layer:<8}{x0:8.3f}{y0:8.3f}{x1:8.3f}{y1:8.3f}   {x1 - x0:.3f} × {y1 - y0:.3f}{'   不许动' if fixed else ''}")
    if len(sys.argv) > 2:
        gds(r, n, Path(sys.argv[2]))
        print(f"写好了 {sys.argv[2]}：{len(r)} 个矩形，{len(n)} 个名字")
