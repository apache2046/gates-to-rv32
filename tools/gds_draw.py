"""把版图画成图片：只用标准库的光栅画布（PNG）和矢量画布（SVG）。tools/gds_pics.py 用它。

光栅画布的做法：
  · 每一层各有一张“覆盖率”图，每个像素一个字节，0 = 没盖到，255 = 盖满。细到不足一个像素的线，覆盖率就是它占的面积，
    所以缩得很小时线条变淡，而不是时有时无。
  · 一个矩形按行或按列用切片一次写一串字节，不逐个像素循环，纯 Python 也够快。
  · 最后把各层的覆盖率压成几档，合成一个字节的调色板下标。五层各三档，3^5 = 243 种颜色，正好放进 256 色的 PNG，文件很小。
"""
from __future__ import annotations

import base64
import struct
import zlib
from html import escape
from pathlib import Path

BG = "#10151c"                                       # 版图图片一律深色底，浅色和深色页面上都看得清
FONT = "'PingFang SC','Noto Sans SC','Microsoft YaHei','Helvetica Neue',Arial,sans-serif"
MONO = "'SF Mono',Menlo,Consolas,'DejaVu Sans Mono',monospace"

# 每一层用一种固定的颜色，全章一致。五层金属相邻两层之间、扩散区和多晶硅之间，色觉异常的读者也分得开（用脚本算过）
LAYER_COLOR = {
    "nwell": "#3b4a63", "diff": "#5cc97a", "tap": "#8a9a4a", "poly": "#d8413c", "licon1": "#f2f2f2", "li1": "#9887ef", "mcon": "#dfe6f0",
    "met1": "#338ced", "via": "#dfe6f0", "met2": "#e76624", "via2": "#dfe6f0", "met3": "#00a888", "via3": "#dfe6f0",
    "met4": "#d28e05", "via4": "#dfe6f0", "met5": "#e24d8b",
}
# sky130 的 GDS 层号（层/数据类型）
SKY130 = {
    (64, 20): "nwell", (65, 20): "diff", (65, 44): "tap", (66, 20): "poly", (66, 44): "licon1", (67, 20): "li1", (67, 44): "mcon",
    (68, 20): "met1", (68, 44): "via", (69, 20): "met2", (69, 44): "via2", (70, 20): "met3", (70, 44): "via3",
    (71, 20): "met4", (71, 44): "via4", (72, 20): "met5",
}


def rgb(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(a: str | tuple, b: str | tuple, t: float) -> tuple[int, int, int]:
    """a 和 b 之间的颜色，t = 0 是 a，t = 1 是 b。"""
    a, b = (rgb(x) if isinstance(x, str) else x for x in (a, b))
    return tuple(round(p + (q - p) * t) for p, q in zip(a, b))


def hexc(c: tuple) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def ramp(stops: list[str], t: float) -> str:
    """一串颜色组成的渐变里 t（0 到 1）处的颜色。"""
    t = max(0.0, min(1.0, t)) * (len(stops) - 1)
    k = min(int(t), len(stops) - 2)
    return hexc(mix(stops[k], stops[k + 1], t - k))


# ───────────────────────────────── PNG ─────────────────────────────────
def png_bytes(w: int, h: int, idx: bytes, palette: list[tuple[int, int, int]]) -> bytes:
    """8 位调色板 PNG。每行前面的 0 表示这一行不做预测（调色板图像做预测反而更大）。"""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    rows = b"".join(b"\0" + idx[y * w: (y + 1) * w] for y in range(h))
    pal = b"".join(bytes(c) for c in palette)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)) + chunk(b"PLTE", pal)
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


_ADD = [bytes(min(255, v + c) for v in range(256)) for c in range(256)]      # 饱和加法：translate 一次处理一串像素


class Plane:
    """一层的覆盖率图。坐标是像素，y 向下。"""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.buf = bytearray(w * h)

    def _run(self, start: int, stop: int, step: int, c: int) -> None:
        if c >= 255:
            n = len(range(start, stop, step))
            self.buf[start:stop:step] = b"\xff" * n
        elif c > 0:
            self.buf[start:stop:step] = self.buf[start:stop:step].translate(_ADD[c])

    def rect(self, x0: float, y0: float, x1: float, y1: float) -> None:
        w, h = self.w, self.h
        x0, x1 = max(0.0, min(x0, x1)), min(float(w), max(x0, x1))
        y0, y1 = max(0.0, min(y0, y1)), min(float(h), max(y0, y1))
        if x1 <= x0 or y1 <= y0:
            return
        ax, bx = int(x0), min(w - 1, int(x1 - 1e-9))
        ay, by = int(y0), min(h - 1, int(y1 - 1e-9))

        def cov(k: int, a: float, b: float) -> float:
            return min(b, k + 1) - max(a, k)
        if bx - ax <= by - ay:                       # 高大于宽：一列一列写
            for x in range(ax, bx + 1):
                c = cov(x, x0, x1)
                if ay == by:
                    self._run(ay * w + x, ay * w + x + 1, 1, int(255 * c * cov(ay, y0, y1) + 0.5))
                    continue
                self._run(ay * w + x, ay * w + x + 1, 1, int(255 * c * cov(ay, y0, y1) + 0.5))
                self._run(by * w + x, by * w + x + 1, 1, int(255 * c * cov(by, y0, y1) + 0.5))
                if by - ay > 1:
                    self._run((ay + 1) * w + x, by * w + x, w, int(255 * c + 0.5))
        else:
            for y in range(ay, by + 1):
                c, r = cov(y, y0, y1), y * w
                self._run(r + ax, r + ax + 1, 1, int(255 * c * cov(ax, x0, x1) + 0.5))
                self._run(r + bx, r + bx + 1, 1, int(255 * c * cov(bx, x0, x1) + 0.5))
                if bx - ax > 1:
                    self._run(r + ax + 1, r + bx, 1, int(255 * c + 0.5))

    def poly(self, pts: list[tuple[float, float]]) -> None:
        """横平竖直的多边形：按 y 切成若干条，每条里再配对 x。标准单元里的图形都是这样。"""
        if len(pts) == 4:
            xs, ys = {p[0] for p in pts}, {p[1] for p in pts}
            if len(xs) == 2 and len(ys) == 2:
                self.rect(min(xs), min(ys), max(xs), max(ys))
                return
        ys = sorted({p[1] for p in pts})
        edges = [(a, b) for a, b in zip(pts, pts[1:] + pts[:1]) if a[1] != b[1]]
        for y0, y1 in zip(ys, ys[1:]):
            m = (y0 + y1) / 2
            xs = []
            for (ax, ay), (bx, by) in edges:
                if min(ay, by) < m < max(ay, by):
                    xs.append(ax + (bx - ax) * (m - ay) / (by - ay))
            xs.sort()
            for x0, x1 in zip(xs[0::2], xs[1::2]):
                self.rect(x0, y0, x1, y1)

    def line(self, x0: float, y0: float, x1: float, y1: float, width: float = 1.5) -> None:
        """斜线：沿着线一小段一小段地盖方点。只用来画少量的线。"""
        n = max(1, int(max(abs(x1 - x0), abs(y1 - y0))))
        r = width / 2
        for k in range(n + 1):
            x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            self.rect(x - r, y - r, x + r, y + r)


def compose(planes: list[tuple[Plane, str, float]], bg: str = BG, levels: int | None = None) -> tuple[bytes, list]:
    """把几层覆盖率合成一张调色板图。planes：从下往上 (覆盖率图, 颜色, 不透明度)。返回（下标, 调色板）。"""
    n = len(planes)
    if levels is None:
        levels = next(q for q in (16, 8, 6, 5, 4, 3, 2) if q ** n <= 256)
    size = len(planes[0][0].buf)
    total, base = 0, 1
    for pl, _, _ in planes:                          # 覆盖率 → 0 … levels-1 档，乘上这一位的权，再整条相加（不会进位）
        table = bytes(min(levels - 1, int(v / 255 * (levels - 1) + 0.5) if v < 250 else levels - 1) * base for v in range(256))
        total += int.from_bytes(bytes(pl.buf).translate(table), "little")
        base *= levels
    idx = total.to_bytes(size, "little")
    pal = []
    for code in range(levels ** n):
        c: tuple = rgb(bg)
        for _, color, alpha in planes:
            code, d = divmod(code, levels)
            c = mix(c, color, alpha * d / (levels - 1))
        pal.append(c)
    used = sorted(set(idx))                          # 没用到的颜色去掉，下标重排
    remap = bytearray(256)
    for k, u in enumerate(used):
        remap[u] = k
    return idx.translate(bytes(remap)), [pal[u] for u in used]


# ───────────────────────────────── 图纸 ─────────────────────────────────
class View:
    """版图坐标（微米，y 向上）到画面坐标（像素，y 向下）的换算。"""

    def __init__(self, box: tuple[float, float, float, float], w: float, h: float | None = None, ox: float = 0, oy: float = 0):
        self.box = box
        self.s = w / (box[2] - box[0])
        self.w, self.h = w, h if h is not None else (box[3] - box[1]) * self.s
        self.ox, self.oy = ox, oy

    def x(self, v: float) -> float:
        return self.ox + (v - self.box[0]) * self.s

    def y(self, v: float) -> float:
        return self.oy + (self.box[3] - v) * self.s

    def rect(self, r: tuple) -> tuple[float, float, float, float]:
        """(x0, y0, x1, y1) 微米 → (左, 上, 右, 下) 像素。"""
        return self.x(r[0]), self.y(r[3]), self.x(r[2]), self.y(r[1])


class Sheet:
    """一张 SVG：可以在里面放光栅底图，也可以直接画矢量图形和文字。"""

    def __init__(self, w: float, h: float, bg: str = BG, title: str = ""):
        self.w, self.h, self.title = w, h, title
        self.out: list[str] = [f'<rect width="{w:g}" height="{h:g}" fill="{bg}"/>'] if bg else []

    def add(self, s: str) -> None:
        self.out.append(s)

    def image(self, png: bytes, x: float, y: float, w: float, h: float) -> None:
        """preserveAspectRatio="none"：照给定的长宽拉伸。不写的话，浏览器会保持原图的长宽比，图就对不上坐标了。"""
        self.out.append(f'<image x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" preserveAspectRatio="none" href="data:image/png;base64,{base64.b64encode(png).decode()}"/>')

    def rect(self, x0: float, y0: float, x1: float, y1: float, fill: str = "none", stroke: str = "", sw: float = 1, op: float = 1, extra: str = "", tip: str = "") -> None:
        s = f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="{fill}"'
        if stroke:
            s += f' stroke="{stroke}" stroke-width="{sw:g}"'
        if op != 1:
            s += f' opacity="{op:g}"'
        self.out.append(s + (f" {extra}" if extra else "") + (f"><title>{escape(tip)}</title></rect>" if tip else "/>"))

    def poly(self, pts: list, fill: str, op: float = 1, stroke: str = "", sw: float = 1) -> None:
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        self.out.append(f'<polygon points="{d}" fill="{fill}"' + (f' opacity="{op:g}"' if op != 1 else "")
                        + (f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke else "") + "/>")

    def path(self, d: str, stroke: str, sw: float = 1.5, op: float = 1, extra: str = "") -> None:
        self.out.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw:g}"' + (f' opacity="{op:g}"' if op != 1 else "") + f" {extra}/>")

    def circle(self, x: float, y: float, r: float, fill: str, stroke: str = "", sw: float = 1) -> None:
        self.out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:g}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{sw:g}"' if stroke else "") + "/>")

    def text(self, x: float, y: float, s: str, size: float = 14, fill: str = "#dfe6f0", anchor: str = "start", mono: bool = False, bold: bool = False,
             halo: bool = False, rot: float = 0) -> None:
        a = f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}" fill="{fill}" font-family="{MONO if mono else FONT}"'
        if anchor != "start":
            a += f' text-anchor="{anchor}"'
        if bold:
            a += ' font-weight="600"'
        if halo:                                     # 字的外面描一圈底色，压在花花绿绿的底图上也看得清
            a += f' stroke="{BG}" stroke-width="{size * 0.28:.1f}" paint-order="stroke" stroke-linejoin="round"'
        if rot:
            a += f' transform="rotate({rot:g} {x:.1f} {y:.1f})"'
        self.out.append(a + f">{escape(s)}</text>")

    def legend(self, x: float, y: float, items: list[tuple[str, str]], size: float = 14, gap: float = 24, box: float = 13) -> float:
        """竖排图例，返回最后一行下面的 y。items：[(颜色, 文字)]"""
        for color, label in items:
            self.rect(x, y, x + box, y + box, fill=color)
            self.text(x + box + 8, y + box - 1.5, label, size)
            y += gap
        return y

    def scalebar(self, view: View, um: float, x: float | None = None, y: float | None = None, color: str = "#dfe6f0") -> None:
        """比例尺：um 微米画多长。默认放在这个视图的左下角外面一点。"""
        x = view.ox + 10 if x is None else x
        y = view.oy + view.h - 14 if y is None else y
        w = um * view.s
        self.rect(x - 6, y - 24, x + w + 6, y + 10, fill=BG, op=0.8)
        self.path(f"M{x:.1f} {y - 5:.1f}V{y:.1f}H{x + w:.1f}V{y - 5:.1f}", color, 2)
        self.text(x + w / 2, y - 8, f"{um:g} µm" if um >= 1 else f"{um * 1000:g} nm", 13, color, "middle")

    def save(self, path: str | Path) -> int:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        t = f"<title>{escape(self.title)}</title>" if self.title else ""
        p.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:g} {self.h:g}" width="{self.w:g}" height="{self.h:g}">{t}'
                     + "\n".join(self.out) + "</svg>\n", encoding="utf-8")
        return p.stat().st_size
