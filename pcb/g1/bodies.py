#!/usr/bin/env python3
"""给每个器件一个简单的身体：几个长方体、几个圆柱。画三维图用，不需要 KiCad，也不需要 Blender。

    bodies.py            写 out/bodies.json

外壳占多大，看封装的制造层（F.Fab），那上面画的就是外壳的轮廓；引脚从焊盘算；高度是这种封装通常的值，写在下面
的表里。KiCad 没有三维模型的几个插座也在这里，只求认得出是什么，不求每个倒角都对。
坐标和 board.json 一样：毫米，从板子左上角算起，y 朝下；z 从板面往上。每一块是
    ["box", 材料, 颜色, x0, y0, z0, x1, y1, z1]      ["cyl", 材料, 颜色, x, y, 半径, z0, z1]
    ["rod", 材料, 颜色, 轴（x 或 y）, 另一个坐标, z, 半径, 从, 到]        躺着的圆柱：插座的圆口
材料是 tools/blend/kit.py 里的名字，颜色空着就用材料自己的。
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "flow"))
from lib import board  # noqa: E402
from lib.check import ORIGIN  # noqa: E402
from lib.sexp import kid, kids, loads, val  # noqa: E402

# 封装名字的开头 -> (种类, 高度)
KINDS = [("C_0603", "cap", 0.8), ("C_0805", "cap", 1.25), ("R_0603", "res", 0.45),
         ("L_0603", "bead", 0.8), ("Fuse_1206", "fuse", 0.8), ("LED_0603", "led", 0.7),
         ("LED_RGB", "rgb", 1.6), ("SOT-23", "chip", 1.1), ("SOIC-8_5.3", "chip", 1.9),
         ("SOIC-8_3.9", "chip", 1.5), ("TSSOP", "chip", 1.0), ("LQFP", "chip", 1.4),
         ("QFN", "flat", 0.85), ("WSON", "flat", 0.75), ("Crystal", "can", 0.7),
         ("Oscillator", "can", 1.2), ("SW_Push", "button", 1.5), ("PinHeader", "pins", 2.54),
         ("USB_C", "usb", 3.2), ("DSUB", "vga", 12.5), ("MiniDIN", "ps2", 13.0),
         ("microSD", "card", 1.45), ("Jack", "jack", 5.0)]


def outlines(pcb: Path) -> dict[str, tuple]:
    """{位号: (封装, 外壳的方框)}，从电路板文件的 F.Fab 层读。"""
    out = {}
    for fp in kids(loads(pcb.read_text(encoding="utf-8")), "footprint"):
        ref = next(p[2] for p in kids(fp, "property") if p[1] == "Reference")
        x, y, *turn = [float(v) for v in kid(fp, "at")[1:]]
        a, pts = math.radians(turn[0] if turn else 0), []
        for k in fp:
            if not isinstance(k, list) or not k[0].startswith("fp_") or val(k, "layer") != "F.Fab":
                continue
            if k[0] in ("fp_line", "fp_rect", "fp_arc"):
                pts += [tuple(map(float, kid(k, end)[1:])) for end in ("start", "end")]
            elif k[0] == "fp_poly":
                pts += [tuple(map(float, p[1:])) for p in kids(kid(k, "pts"), "xy")]
            elif k[0] == "fp_circle":
                c, e = (tuple(map(float, kid(k, w)[1:])) for w in ("center", "end"))
                r = math.dist(c, e)
                pts += [(c[0] - r, c[1] - r), (c[0] + r, c[1] + r)]
        if pts:
            q = [(x - ORIGIN[0] + u * math.cos(a) + v * math.sin(a),
                  y - ORIGIN[1] - u * math.sin(a) + v * math.cos(a)) for u, v in pts]
            xs, ys = zip(*q)
            out[ref] = fp[1].split(":")[-1], (min(xs), min(ys), max(xs), max(ys))
    return out


def ends(box, h, wide, body, tint, lid=None) -> list:
    """两头有电极的小长方体：电阻、电容、磁珠。wide 是电极占全长的几成。"""
    x0, y0, x1, y1 = box
    long_x = x1 - x0 > y1 - y0
    e = wide * max(x1 - x0, y1 - y0)
    if long_x:
        mid, caps = (x0 + e, y0, x1 - e, y1), [(x0, y0, x0 + e, y1), (x1 - e, y0, x1, y1)]
    else:
        mid, caps = (x0, y0 + e, x1, y1 - e), [(x0, y0, x1, y0 + e), (x0, y1 - e, x1, y1)]
    top = h - 0.06 if lid else h - 0.02
    out = [["box", body, tint, mid[0], mid[1], 0.0, mid[2], mid[3], top]]
    if lid:
        out.append(["box", *lid, mid[0], mid[1], top, mid[2], mid[3], h - 0.01])
    return out + [["box", "tin", "", c[0], c[1], 0.0, c[2], c[3], h] for c in caps]


def legs(box, h, pads) -> list:
    """海鸥翼的引脚：从外壳半高处伸出来，拐下去，平踩在焊盘上。"""
    x0, y0, x1, y1 = box
    out = []
    for p in pads:
        (px, py), (w, d) = p["at"], p["size"]
        if round(p["angle"]) % 180 == 90:
            w, d = d, w
        side = [px - x1, x0 - px, py - y1, y0 - py]            # 右、左、下、上，哪边出去得最远
        k = max(range(4), key=side.__getitem__)
        if side[k] <= 0:                                       # 在外壳底下：散热焊盘
            continue
        sign, half = (1, -1, 1, -1)[k], 0.36 * (d if k < 2 else w)
        edge, tip = (x1, x0, y1, y0)[k], (px if k < 2 else py) + sign * 0.35 * (w if k < 2 else d)
        knee = edge + sign * 0.35 * abs(tip - edge)
        for a, b, z0, z1 in ((edge, knee, h * 0.45, h * 0.45 + 0.15),
                             (knee - sign * 0.15, knee, 0.02, h * 0.45 + 0.15),
                             (knee - sign * 0.15, tip, 0.02, 0.17)):
            a, b = min(a, b), max(a, b)
            across = (a, py - half, b, py + half) if k < 2 else (px - half, a, px + half, b)
            out.append(["box", "tin", "", across[0], across[1], z0, across[2], across[3], z1])
    return out


def body(kind: str, box, h: float, pads: list) -> list:
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if kind == "cap":
        return ends(box, h, 0.2, "ceramic", "#b08f63")
    if kind == "res":
        return ends(box, h, 0.18, "ceramic", "", ("mold", "#2a2d33"))
    if kind == "bead":
        return ends(box, h, 0.2, "mold", "#4b5058")
    if kind == "fuse":
        return ends(box, h, 0.16, "mold", "#3f7a4d")
    if kind == "led":
        return ends(box, h - 0.35, 0.2, "whiteplastic", "") + [
            ["box", "yellow", "#cfe07a", x0 + 0.1, y0 + 0.1, h - 0.35, x1 - 0.1, y1 - 0.1, h]]
    if kind == "rgb":
        return [["box", "whiteplastic", "", x0, y0, 0.0, x1, y1, h],
                ["cyl", "yellow", "#f4ecc6", cx, cy, 1.75, h - 0.2, h + 0.02]] + legs(box, h * 0.4,
                                                                                      pads)
    if kind in ("chip", "flat"):
        out = [["box", "mold", "", x0, y0, 0.1 if kind == "chip" else 0.0, x1, y1, h]]
        if x1 - x0 > 3 and y1 - y0 > 3:                        # 1 号脚旁边的小圆点，真的芯片上也有
            px, py = next(p["at"] for p in pads if p["pad"] == "1")
            r = 0.05 * min(x1 - x0, y1 - y0) + 0.12
            dot = [min(max(v, lo + 2.6 * r), hi - 2.6 * r) for v, lo,
                   hi in ((px, x0, x1), (py, y0, y1))]
            out.append(["cyl", "grey", "#7d838c", *dot, r, h - 0.05, h + 0.01])
        return out + (legs(box, h, pads) if kind == "chip" else [])
    if kind == "can":
        return [["box", "ceramic", "", x0, y0, 0.0, x1, y1, h * 0.4],
                ["box", "steel", "", x0 + 0.12, y0 + 0.12, h * 0.4, x1 - 0.12, y1 - 0.12, h]]
    if kind == "button":
        a = 2.55                                               # 外壳 5.1 mm 见方，F.Fab 里连引脚一起画了
        return [["box", "blackplastic", "", cx - a, cy - a, 0.0, cx + a, cy + a, 0.7],
                ["box", "steel", "", cx - a + 0.1, cy - a + 0.1, 0.7, cx + a - 0.1, cy + a - 0.1,
                 0.95],
                ["cyl", "blackplastic", "", cx, cy, 1.5, 0.95, h]]
    if kind == "pins":
        r = 0.32
        return [["box", "blackplastic", "", x0, y0, 0.0, x1, y1, h]] + [
            ["box", "gold", "", px - r, py - r, h, px + r, py + r, 8.6] for px,
            py in {tuple(p["at"]) for p in pads}]
    return SOCKETS[kind](box, h)


# ---- 插座：口朝着板边 ------------------------------------------------------------------------
def usb(b, h):
    x0, y0, x1, y1 = b                                         # 口朝左
    return [["box", "steel", "", x0, y0, 0.0, x1, y1, h],
            ["box", "dark", "#15181c", x0 - 0.02, y0 + 0.45, 0.45, x0 + 0.02, y1 - 0.45, h - 0.45],
            ["box", "blackplastic", "#3a3f47", x0 - 0.04, y0 + 1.1, h / 2 - 0.35, x0, y1 - 1.1,
             h / 2 + 0.35]]


def vga(b, h):
    x0, _, x1, y1 = b                               # 口朝上边，铁板齐着板边，D 形的壳伸出去 5.9 mm
    cx = (x0 + x1) / 2
    return [["box", "blackplastic", "", x0, 0.8, 0.0, x1, y1, 4.0],
            ["box", "blackplastic", "", cx - 9.6, 0.8, 4.0, cx + 9.6, y1, 11.6],
            ["box", "steel", "", x0, 0.0, 0.0, x1, 0.8, h],
            ["box", "steel", "", cx - 8.17, -5.9, 2.3, cx + 8.17, 0.0, 10.2],
            ["box", "blue", "#2b55b8", cx - 7.7, -5.95, 2.8, cx + 7.7, -5.5, 9.7],
            ["cyl", "steel", "", cx - 12.5, 2.0, 1.6, 4.0, 5.2],
            ["cyl", "steel", "", cx + 12.5, 2.0, 1.6, 4.0, 5.2]]


def ps2(b, h):
    x0, y0, x1, y1 = b                                         # 口朝上边
    cx = (x0 + x1) / 2
    return [["box", "blackplastic", "#5b4a86", x0, y0 + 0.2, 0.0, x1, y1, h],
            ["rod", "steel", "", "y", cx, h / 2, 4.9, y0 - 0.1, y0 + 0.2],
            ["rod", "dark", "#15181c", "y", cx, h / 2, 4.4, y0 - 0.15, y0 + 0.2]]


def card(b, h):
    x0, y0, x1, y1 = b                                         # 卡从下边插进来，露出 4 mm
    return [["box", "steel", "#767d87", x0, y0, 0.0, x1, y0 + 11.4, h],
            ["box", "blackplastic", "", x0 + 0.36, y1 - 4.6, 0.3, x1 - 0.59, y1, 1.0]]


def jack(b, h):
    x0, y0, x1, y1 = b                                         # 圆口朝右，伸出板外 2 mm
    cy = (y0 + y1) / 2
    return [["box", "blackplastic", "", x0, y0, 0.0, x1 - 2.0, y1, h],
            ["rod", "blackplastic", "", "x", cy, h / 2, 2.45, x1 - 2.0, x1],
            ["rod", "dark", "#5a616b", "x", cy, h / 2, 1.8, x1 - 0.02, x1 + 0.03]]


SOCKETS = {"usb": usb, "vga": vga, "ps2": ps2, "card": card, "jack": jack}


def main() -> None:
    b = board.load(str(HERE / "g1.py"))
    pads: dict[str, list] = {}
    for p in json.loads((b.OUT / "board.json").read_text(encoding="utf-8"))["pads"]:
        if "size" in p:
            pads.setdefault(p["ref"], []).append(p)
    out = []
    for ref, (name, box) in sorted(outlines(b.OUT / "g1.kicad_pcb").items()):
        hit = next(((k, h) for start, k, h in KINDS if name.startswith(start)), None)
        if hit:
            solids = body(*hit[:1], box, hit[1], pads.get(ref, []))
            out.append({"ref": ref, "kind": hit[0], "solids": [
                [round(v, 3) if isinstance(v, float) else v for v in s] for s in solids]})
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace('{"ref"', '\n{"ref"')
    (b.OUT / "bodies.json").write_text(text + "\n", encoding="utf-8")
    n = sum(len(p["solids"]) for p in out)
    print(f"{board.show(b.OUT / 'bodies.json')}：{len(out)} 个器件，{n} 块，{len(text) // 1024} KB")


if __name__ == "__main__":
    main()
