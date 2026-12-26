#!/usr/bin/env python3
"""读 Gerber 文件：把一行行命令变成一张图形的清单，再涂进一张黑白图。

    python3 gerber.py 文件                     里面有几种图形，各多少
    python3 gerber.py 文件 --text 4            用字符画在终端里，每毫米 4 个字符
    python3 gerber.py 文件 -o build/x.png      画成图片（--res 每毫米几个像素）
    python3 gerber.py 文件 --only flash,draw   只画这几种图形

认得 KiCad 会写出来的全部命令；没有实现的（AB、SR）碰到了会停下来说，不会悄悄画错。
"""
from __future__ import annotations

import math
import re
from collections import namedtuple

from bitmap import Bitmap, capsule, circle

# 一个图形。kind：flash 盖章、draw 画线、region 填满；dark 为假表示擦掉；parts 是几个多边形；net 是它属于哪个网络；pin 是哪只脚；size 是线有多粗
Shape = namedtuple("Shape", "kind dark parts net pin func size at")


def commands(text: str):
    """命令以 * 结尾；放在一对 % 中间的是设置，一条设置可以有几段。每次给出一条命令的各段。"""
    for m in re.finditer(r"%([^%]*)%|([^%*]*)\*", re.sub(r"[\r\n]", "", text)):
        yield m.group(1).rstrip("*").split("*") if m.group(1) is not None else [m.group(2)]


def read(text: str) -> list[Shape]:
    shapes, unit, digits = [], 1.0, 6
    holes, macros, now = {}, {}, None           # 光圈表，光圈的模板，手里拿着的光圈
    x = y = 0.0
    mode, dark, contour = "G01", True, None     # contour 不是 None，说明正在描一块区域的边
    attr = {"net": "", "pin": "", "func": ""}
    for cmd, *more in commands(text):
        if cmd.startswith("G04") or not cmd:                         # 注释
            continue
        # ── 设置 ──
        if cmd.startswith("FS"):                                     # FSLAX46Y46：小数点后 6 位
            digits = int(re.search(r"X\d(\d)", cmd).group(1))
        elif cmd.startswith("MO"):
            unit = {"MOMM": 1.0, "MOIN": 25.4}[cmd]
        elif cmd.startswith("AM"):                                   # 自己定义一种光圈的模板
            macros[cmd[2:]] = more
        elif cmd.startswith("AD"):                                   # ADD10C,0.6：10 号光圈，圆，直径 0.6
            no, kind, args = re.fullmatch(r"ADD(\d+)([^,]+),?(.*)", cmd).groups()
            args = [float(v) for v in args.split("X") if v]
            size = args[0] * unit if kind == "C" else 0.0
            holes[int(no)] = (aperture(kind, args, macros, unit), size, attr["func"])
        elif cmd.startswith("LP"):
            dark = cmd == "LPD"
        elif cmd.startswith("TO.N,"):                                # 往下的图形属于哪个网络、哪只脚
            attr["net"] = cmd[5:]
        elif cmd.startswith("TO.P,"):
            attr["pin"] = cmd[5:].replace(",", ".")
        elif cmd.startswith("TA.AperFunction,"):
            attr["func"] = cmd.split(",")[1]
        elif cmd == "TD":
            attr = {"net": "", "pin": "", "func": ""}
        elif cmd[:2] in ("TF", "TO", "TA", "TD") or cmd in ("G75", "M02"):
            continue
        # ── 换笔、换画法 ──
        elif re.fullmatch(r"D\d\d+", cmd):
            now = holes[int(cmd[1:])]
        elif cmd in ("G01", "G02", "G03"):                           # 直线，顺时针的弧，逆时针的弧
            mode = cmd
        elif cmd == "G36":
            contour = [[]]
        elif cmd == "G37":
            shapes += [Shape("region", dark, [c], attr["net"], "", attr["func"], 0.0, c[0]) for c in contour if len(c) > 2]
            contour = None
        # ── 动笔 ──
        elif re.fullmatch(r"[XYIJ\d+-]*D0[123]", cmd):
            num = {k: int(v) / 10 ** digits * unit for k, v in re.findall(r"([XYIJ])([+-]?\d+)", cmd)}
            x0, y0, x, y = x, y, num.get("X", x), num.get("Y", y)    # 没有写的那一个，和上次一样
            i, j = num.get("I", 0.0), num.get("J", 0.0)
            path = [(x0, y0), (x, y)] if mode == "G01" else arc(x0, y0, x, y, i, j, mode == "G02")
            if cmd.endswith("D02"):                                  # 抬笔走过去
                if contour and contour[-1]:
                    contour.append([])
            elif contour is not None:                                # 描边
                contour[-1] += path if not contour[-1] else path[1:]
            elif cmd.endswith("D01"):                                # 落笔画过去
                parts = [capsule(*a, *b, now[1]) for a, b in zip(path, path[1:])]
                shapes.append(Shape("draw", dark, parts, attr["net"], "", now[2], now[1], path))
            else:                                                    # D03：盖一个章
                parts = [(on, [(x + u, y + v) for u, v in p]) for on, p in now[0]]
                if all(on for on, _ in parts):
                    parts = [p for _, p in parts]
                else:
                    raise SystemExit("光圈里带洞：还没有实现")
                shapes.append(Shape("flash", dark, parts, attr["net"], attr["pin"],
                                    now[2], now[1], (x, y)))
        else:
            raise SystemExit(f"没有实现的命令：{cmd[:40]}")
    return shapes


def arc(x0, y0, x1, y1, i, j, clockwise) -> list[tuple[float, float]]:
    """从 (x0, y0) 到 (x1, y1) 的一段圆弧，圆心在起点加 (i, j)。切成很短的直线。"""
    cx, cy, r = x0 + i, y0 + j, math.hypot(i, j)
    a, b = math.atan2(y0 - cy, x0 - cx), math.atan2(y1 - cy, x1 - cx)
    turn = b - a
    if clockwise and turn >= -1e-9:
        turn -= 2 * math.pi
    if not clockwise and turn <= 1e-9:
        turn += 2 * math.pi
    n = max(2, math.ceil(abs(turn) * 40))
    return [(x0, y0)] + [(cx + r * math.cos(a + turn * k / n), cy + r * math.sin(a + turn * k / n)) for k in range(1, n)] + [(x1, y1)]


def aperture(kind: str, a: list[float], macros: dict, unit: float) -> list[tuple[bool, list]]:
    """光圈的形状，圆心在原点。标准的有四种：C 圆，R 长方形，O 两头圆的长条，P 正多边形；其余按模板 AM 算。"""
    if kind == "C":
        parts = [(True, circle(0, 0, a[0]))]
    elif kind == "R":
        w, h = a[0] / 2, a[1] / 2
        parts = [(True, [(-w, -h), (w, -h), (w, h), (-w, h)])]
    elif kind == "O":
        d, ox, oy = min(a[:2]), max(0, a[0] - a[1]) / 2, max(0, a[1] - a[0]) / 2
        parts = [(True, capsule(-ox, -oy, ox, oy, d))]
    elif kind == "P":
        turn = math.radians(a[2]) if len(a) > 2 else 0
        parts = [(True, [(a[0] / 2 * math.cos(turn + 2 * math.pi * k / a[1]), a[0] / 2 * math.sin(turn + 2 * math.pi * k / a[1])) for k in range(int(a[1]))])]
    else:
        parts = macro(macros[kind], a)
    return [(on, [(u * unit, v * unit) for u, v in p]) for on, p in parts]


def macro(blocks: list[str], a: list[float]) -> list[tuple[bool, list]]:
    """模板由几样基本图形叠成：1 圆，4 任意多边形，5 正多边形，20 从一点到另一点的粗线，21 长方形。$1、$2 …… 换成 AD 给的数。"""
    var, parts = {k + 1: v for k, v in enumerate(a)}, []
    for b in blocks:
        if b.startswith("0"):                                        # 注释
            continue
        m = re.fullmatch(r"\$(\d+)=(.*)", b)
        if m:
            var[int(m.group(1))] = value(m.group(2), var)
            continue
        code, *v = (value(t, var) for t in b.split(","))
        on, turn = v[0] != 0, 0.0
        if code == 1:
            p, turn = circle(v[2], v[3], v[1]), v[4] if len(v) > 4 else 0.0
        elif code == 4:
            n = int(v[1])
            p, turn = [(v[2 + 2 * k], v[3 + 2 * k]) for k in range(n)], v[4 + 2 * n]
        elif code == 5:
            p, turn = [(v[2] + v[4] / 2 * math.cos(2 * math.pi * k / v[1]), v[3] + v[4] / 2 * math.sin(2 * math.pi * k / v[1])) for k in range(int(v[1]))], v[5]
        elif code == 20:
            (w, xs, ys, xe, ye), turn = v[1:6], v[6]
            k = w / 2 / (math.hypot(xe - xs, ye - ys) or 1)
            nx, ny = -(ye - ys) * k, (xe - xs) * k
            p = [(xs + nx, ys + ny), (xs - nx, ys - ny), (xe - nx, ye - ny), (xe + nx, ye + ny)]
        elif code == 21:
            (w, h, cx, cy), turn = v[1:5], v[5]
            p = [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]
        else:
            raise SystemExit(f"没有实现的基本图形：{code:g}")
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        parts.append((on, [(u * c - w * s, u * s + w * c) for u, w in p]))
    return parts


def value(expr: str, var: dict[int, float]) -> float:
    """算一个像 $1+$1、2x$3 这样的式子。只放行数字和四则运算，别的一律不算。"""
    s = re.sub(r"\$(\d+)", lambda m: f"({var.get(int(m.group(1)), 0.0)!r})", expr).replace("x", "*").replace("X", "*")
    if not re.fullmatch(r"[-+*/().\de ]+", s) or "**" in s:
        raise SystemExit(f"看不懂的式子：{expr}")
    return float(eval(s, {"__builtins__": {}}))


def paint(shapes: list[Shape], bmp: Bitmap) -> Bitmap:
    """按次序一个个涂上去，后来的盖住先来的。"""
    for s in shapes:
        for p in s.parts:
            bmp.fill(p, s.dark)
    return bmp


def main() -> None:
    import argparse
    from pathlib import Path
    from bitmap import save_png
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--text", type=int, default=0)
    ap.add_argument("--res", type=int, default=40)
    ap.add_argument("--only", default="flash,draw,region")
    ap.add_argument("-o", dest="out", default="")
    a = ap.parse_args()
    text = Path(a.file).read_text(encoding="utf-8")
    shapes = read(text)
    names = {"flash": "盖章（D03）", "draw": "画线（D01）", "region": "填满（G36）"}
    func = re.search(r"%TF\.FileFunction,([^*]*)", text)
    print(f"{Path(a.file).name}：{len(text):,} 个字符，{func.group(1) if func else '没有写是哪一层'}")
    print("　".join(f"{names[k]}{sum(s.kind == k for s in shapes)} 个" for k in names))
    pts = [q for s in shapes for p in s.parts for q in p]
    x0, y0, x1, y1 = min(q[0] for q in pts), min(q[1] for q in pts), max(q[0] for q in pts), max(q[1] for q in pts)
    print(f"占的范围：x {x0:.2f} – {x1:.2f}，y {y0:.2f} – {y1:.2f} mm")
    keep = [s for s in shapes if s.kind in a.only.split(",")]
    if a.text:
        print(paint(keep, Bitmap(math.ceil(x1 + 0.5), math.ceil(y1 + 0.5), a.text)).text())
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        save_png(a.out, [paint(keep, Bitmap(math.ceil(x1), math.ceil(y1), a.res))], ["#ffffff", "#b8682f"])
        print("画在", a.out)


if __name__ == "__main__":
    main()
