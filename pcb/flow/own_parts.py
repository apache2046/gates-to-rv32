#!/usr/bin/env python3
"""KiCad 的库里没有的东西，自己画。符号是一个方框加一张引脚表，封装照着厂家的图纸抄坐标。

    own_parts.py        写出 library/small_computer.kicad_sym 和 library/small_computer.pretty/

写在程序里，不在 KiCad 里手画，有两个好处：每个数字从哪里来，旁边可以写一句；改一个数重做一遍就行。
"""
from __future__ import annotations

import uuid
from pathlib import Path

from lib import board, kicad
from lib.sexp import S, dumps

LIB = "small_computer"
G = 2.54
SPACE = uuid.UUID("6ba7b811-9dad-11d1-80b4-00c04fd430c8")          # 编号由名字算出来，每次都一样


def word(w: str):
    """不带引号的关键字。"""
    return S(w)[0]


# ---- 符号 ------------------------------------------------------------------------------------
def box(name: str, ref: str, about: dict, w: int, h: int,
        left=(), right=(), top=(), bottom=()) -> list:
    """方框符号，宽 w 格、高 h 格（都是偶数，引脚才落在格点上）。

    每边一张表：(引脚号, 名字, 类型, 位置)。位置从中心数，单位格，朝右、朝上为正。
    类型写对很要紧：ERC 全靠它判断两只引脚能不能接在一起。
    """
    font = S("effects", S("font", S("size", 1.27, 1.27)))
    from_left = font + [S("justify", word("left"))]
    x, y = w * G / 2, h * G / 2

    def prop(k, v, px=0.0, py=0.0, hide=True):
        p = S("property", k, v, S("at", px, py, 0),
              S("show_name", False), S("do_not_autoplace", False))
        return p + ([S("hide", True), font] if hide else [from_left])

    def pin(num, label, kind, px, py, way):
        return S("pin", word(kind), word("line"), S("at", px, py, way), S("length", G),
                 S("name", label, font), S("number", num, font))

    pins = [pin(n, t, k, -x - G, p * G, 0) for n, t, k, p in left]
    pins += [pin(n, t, k, x + G, p * G, 180) for n, t, k, p in right]
    pins += [pin(n, t, k, p * G, y + G, 270) for n, t, k, p in top]
    pins += [pin(n, t, k, p * G, -y - G, 90) for n, t, k, p in bottom]
    frame = S("rectangle", S("start", -x, y), S("end", x, -y),
              S("stroke", S("width", 0.254), S("type", word("default"))),
              S("fill", S("type", word("background"))))
    return S("symbol", name, S("exclude_from_sim", False), S("in_bom", True), S("on_board", True),
             S("in_pos_files", True), S("duplicate_pin_numbers_are_jumpers", False),
             prop("Reference", ref, -x, y + 1.27, False), prop("Value", name, -x, -y - 1.27, False),
             *[prop(k, v) for k, v in about.items()],
             S("symbol", f"{name}_0_1", frame), S("symbol", f"{name}_1_1", *pins),
             S("embedded_fonts", False))


SYMBOLS = [
    # 复位芯片，开漏输出。KiCad 只有推挽输出的同类；类型写对了，ERC 才看得出“开漏线没有上拉”
    box("APX803S-SA", "U", {
        "Footprint": "Package_TO_SOT_SMD:SOT-23",
        "Datasheet": "https://www.diodes.com/assets/Datasheets/APX803S.pdf",
        "Description": "Reset supervisor, open-drain active-low output, SOT-23, pinout SA"}, 4, 4,
        right=[("2", "~{RESET}", "open_collector", 0)],
        top=[("3", "VCC", "power_in", 0)], bottom=[("1", "GND", "power_in", 0)]),
    # PS/2 插座。KiCad 有 6 芯 mini-DIN 的符号，但引脚只写着号码；写上名字，图就好读了
    box("PS2_Socket", "J", {
        "Footprint": f"{LIB}:MiniDIN-6_Connfly_DS1093-01-PN60",
        "Datasheet": "https://www.lcsc.com/product-detail/C77848.html",
        "Description": "PS/2 socket, mini-DIN 6 pins, with the functions as pin names"}, 6, 8,
        left=[("4", "VCC", "passive", 3), ("5", "CLK", "passive", 1), ("1", "DATA", "passive", 0),
              ("3", "GND", "passive", -2), ("SH", "SHIELD", "passive", -3)],
        right=[("2", "NC2", "passive", 1), ("6", "NC6", "passive", 0)]),
    # 三色灯。封装和 KiCad 的 LED_RGB 一样，引脚的次序却不一样：那边 1 号脚是红，这只是蓝
    box("XL-5050RGBC", "D", {
        "Footprint": "LED_SMD:LED_RGB_5050-6",
        "Datasheet": "https://www.lcsc.com/product-detail/C2843868.html",
        "Description": "RGB LED 5050, three separate diodes: 1/6 blue, 2/5 red, 3/4 green"}, 6, 6,
        left=[("1", "BK", "passive", 2), ("2", "RK", "passive", 0), ("3", "GK", "passive", -2)],
        right=[("6", "BA", "passive", 2), ("5", "RA", "passive", 0), ("4", "GA", "passive", -2)]),
]


# ---- 封装 ------------------------------------------------------------------------------------
def footprint(name: str, about: str, pads: list, bodies: list, silk: list, court: tuple,
              front=None, kind: str = "through_hole") -> list:
    """一个插座的封装。从元件面看，y 朝下，毫米。

    pads = [(号, x, y, 大小, 孔径)]。插件的脚：大小是焊盘直径。贴片的脚：大小是 (宽, 高)，孔径写 None。
    号空着的是定位柱的孔，孔壁不镀铜。
    bodies 是外壳和伸出去的部分，court 是别人不许进来的范围，都是方框 (x0, y0, x1, y1)；
    silk 是丝印上的线；front 是要和板边对齐的那条线，写在图纸层上，提醒摆放的人。
    """
    def uid(*w):
        return S("uuid", str(uuid.uuid5(SPACE, "/".join(map(str, (name, *w))))))

    def line(p, q, layer, width):
        stroke = S("stroke", S("width", width), S("type", word("solid")))
        return S("fp_line", S("start", *p), S("end", *q), stroke, S("layer", layer),
                 uid(layer, p, q))

    def rect(b, layer, width):
        c = [(b[0], b[1]), (b[2], b[1]), (b[2], b[3]), (b[0], b[3])]
        return [line(p, q, layer, width) for p, q in zip(c, c[1:] + c[:1])]

    def font():
        return S("effects", S("font", S("size", 1.0, 1.0), S("thickness", 0.15)))

    def prop(k, v, y, layer):
        return S("property", k, v, S("at", mid, y, 0), S("layer", layer), uid(k), font())

    body = bodies[0]
    mid = (body[0] + body[2]) / 2
    top = min([body[1]] + [y - (size[1] if hole is None else size) / 2
                           for _, _, y, size, hole in pads])        # 位号写在焊盘外面
    out = S("footprint", name, S("version", 20260206), S("generator", "own_parts"),
            S("generator_version", "10.0"), S("layer", "F.Cu"), S("descr", about),
            prop("Reference", "REF**", round(top - 1.3, 3), "F.SilkS"),
            prop("Value", name, body[3] + 1.3, "F.Fab"),
            S("attr", word(kind)), S("duplicate_pad_numbers_are_jumpers", False))
    for b in bodies:
        out += rect(b, "F.Fab", 0.1)
    out += rect(court, "F.CrtYd", 0.05)
    out += [line(p, q, "F.SilkS", 0.12) for p, q in silk]
    if front is not None:
        out.append(line((body[0] - 1, front), (body[2] + 1, front), "Dwgs.User", 0.1))
    out.append(S("fp_text", word("user"), "${REFERENCE}", S("at", mid, (body[1] + body[3]) / 2, 0),
                 S("layer", "F.Fab"), uid("ref"), font()))
    for i, (num, x, y, size, hole) in enumerate(pads):
        if hole is None:
            out.append(S("pad", num, word("smd"), word("rect"), S("at", x, y), S("size", *size),
                         S("layers", "F.Cu", "F.Mask", "F.Paste"), uid("pad", num, i)))
            continue
        if not num:
            out.append(S("pad", num, word("np_thru_hole"), word("circle"), S("at", x, y),
                         S("size", hole, hole), S("drill", hole), S("layers", "*.Cu", "*.Mask"),
                         uid("pad", num, i)))
            continue
        shape = word("rect" if num == "1" else "circle")            # 1 号脚是方的，一眼认得出
        out.append(S("pad", num, word("thru_hole"), shape, S("at", x, y), S("size", size, size),
                     S("drill", hole), S("layers", "*.Cu", "*.Mask"),
                     S("remove_unused_layers", False), uid("pad", num, i)))
    return out


def ps2_socket() -> list:
    """晨翔 DS1093-01 的图纸 C-DS1093-01-XXXX-B（2019-07-05）推荐的孔位。

    图纸从元件面看，插口朝下，x 从中线量，y 从插口的前沿量；这里换成从 1 号脚量，y 朝下。
    """
    row1, row2, cx = 8.74, 8.74 + 2.50, 1.30                         # 两排孔；1 号脚在中线右边 1.30
    holes = [("1", 1.3, row1, 1.7, 1.1), ("2", -1.3, row1, 1.7, 1.1), ("3", 3.4, row1, 1.7, 1.1),
             ("4", -3.4, row1, 1.7, 1.1), ("5", 3.4, row2, 1.7, 1.1), ("6", -3.4, row2, 1.7, 1.1),
             ("SH", 6.85, 5.50, 3.4, 2.3), ("SH", -6.85, 5.50, 3.4, 2.3),
             ("SH", 0.0, 4.78, 3.4, 2.3)]
    pads = [(n, round(x - cx, 3), round(row1 - y, 3), size, hole) for n, x, y, size, hole in holes]
    x0, y0, x1, y1 = -7.0 - cx, row1 - 13.0, 7.0 - cx, row1          # 外壳 14.0 x 13.0
    silk = [((x0, 1.2), (x0, y0)), ((x0, y0), (x1, y0)), ((x1, y0), (x1, 1.2)),
            ((x0, 5.3), (x0, y1 - 0.4)), ((x1, 5.3), (x1, y1 - 0.4))]
    about = "Mini-DIN 6 pin socket, PS/2, right angle, Connfly DS1093-01, from the maker's drawing"
    return footprint("MiniDIN-6_Connfly_DS1093-01-PN60", about, pads, [(x0, y0, x1, y1)], silk,
                     (x0 - 2.1, y0 - 0.5, x1 + 2.1, y1 + 0.5), front=row1)


def vga_socket() -> list:
    """华宇创 HYC06-HDR15B-060 的图纸 HYC-HDR13200932（2013-09-20），第 1 张的 PCB Holes Diagram。

    KiCad 的库里有样子一样的，三排孔相隔 1.90 或 2.54；这一种相隔 1.98，孔是 1.09。差 0.08 mm，看不出来，
    十五只脚就不一定插得进去。图纸从元件面看，插口朝下，和这里一样；原点在 1 号脚。
    """
    pitch, rows, edge = 2.29, 1.98, 3.08                             # 脚距、排距、最前一排到板边
    cx = round(-2 * pitch + 0.265, 3)                                # 大孔的中点。图上没有标，照线条量的
    front = round(2 * rows + edge, 2)
    pads = [(str(5 * r + k + 1), round(r % 2 * pitch / 2 - k * pitch, 3), round(r * rows, 2),
             1.7, 1.09) for r in range(3) for k in range(5)]         # 中间一排错开半格
    pads += [("SH", round(cx + s * 12.5, 3), rows, 4.0, 3.2) for s in (-1, 1)]

    def box(half, y0, y1, dx=0.0):
        return tuple(round(v, 3) for v in (cx + dx - half, y0, cx + dx + half, y1))

    body = box(15.4, front - 8.9, front)                             # 外壳 30.8 x 8.9
    parts = [box(16.35 / 2, front, front + 5.9)]                     # D 形的铁壳，两只六角螺柱
    parts += [box(4.75 / 2, front, front + 4.8, s * 12.5) for s in (-1, 1)]
    x0, y0, x1, _ = body
    silk = [((x0, front - 0.4), (x0, y0)), ((x0, y0), (x1, y0)), ((x1, y0), (x1, front - 0.4)),
            ((-0.25, y0 - 0.9), (0.25, y0 - 0.9)), ((0.25, y0 - 0.9), (0.0, y0 - 0.45)),
            ((0.0, y0 - 0.45), (-0.25, y0 - 0.9))]                   # 小三角指着 1 号脚
    silk = [tuple((x, round(y, 3)) for x, y in line) for line in silk]
    about = ("DE-15 socket, VGA, right angle, rows 1.98 mm apart, HOAUC HYC06-HDR15B-060, "
             "from the maker's drawing")
    return footprint("DSUB-15-HD_HOAUC_HYC06-HDR15B-060", about, pads, [body, *parts], silk,
                     box(15.9, y0 - 0.5, front + 6.4), front=front)


def audio_jack() -> list:
    """首韩 PJ-320D 的图纸（版本 A/0），第 1 张的 P.C.B LAYOUT，从元件面看，圆口朝左。

    KiCad 的同类封装给定位柱打 1.60 的孔，图纸要 1.00：柱子只有 0.75 粗，孔大了就定不住位。
    尺寸都从肩膀量起；肩膀靠着板边，圆口从那里伸出去 2 mm。原点沿用 KiCad 那个封装的。
    """
    x0, half = -6.35, 6.1 / 2                                        # 肩膀，外壳宽度的一半
    y = half + 0.8                                                   # 焊盘 1.5 x 1.6，紧挨着外壳
    pads = [("", round(x0 + d, 2), 0.0, 1.0, 1.0) for d in (1.6, 8.6)]          # 1.6 是从线条量的
    pads += [(n, round(x0 + d, 2), round(s * y, 2), (1.5, 1.6), None)
             for n, d, s in (("R2", 3.3, -1), ("R1", 6.3, -1), ("T", 10.3, -1), ("S", 11.4, 1))]
    x1, up = x0 + 12.1, 3.17
    silk = [((x0 + a, -up), (x0 + b, -up)) for a, b in ((0.4, 2.3), (4.3, 5.3), (7.3, 9.3))]
    silk += [((x0 + 11.3, -up), (x1 + 0.12, -up)), ((x1 + 0.12, -up), (x1 + 0.12, 2.8)),
             ((x0 + 0.4, up), (x0 + 10.4, up))]
    silk = [tuple((round(x, 2), v) for x, v in line) for line in silk]
    about = "3.5 mm jack, 4 poles, right angle, SMD, SHOU HAN PJ-320D, from the maker's drawing"
    return footprint("Jack_3.5mm_SHOUHAN_PJ-320D", about, pads,
                     [(x0, -half, round(x1, 2), half), (x0 - 2.0, -2.5, x0, 2.5)], silk,
                     (x0 - 2.5, -5.15, round(x1 + 0.5, 2), 5.15), front=None, kind="smd")


FOOTPRINTS = [ps2_socket(), vga_socket(), audio_jack()]


def files() -> dict[Path, str]:
    """要写的文件和内容。tests/ 里拿它和 library/ 里的比，看有没有忘了重做。"""
    lib = S("kicad_symbol_lib", S("version", 20251024), S("generator", "own_parts"),
            S("generator_version", "10.0"), *SYMBOLS)
    out = {kicad.OWN / f"{LIB}.kicad_sym": dumps(lib) + "\n"}
    for f in FOOTPRINTS:
        out[kicad.OWN / f"{LIB}.pretty" / f"{f[1]}.kicad_mod"] = dumps(f) + "\n"
    return out


if __name__ == "__main__":
    for path, content in files().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print("写好", board.show(path))
