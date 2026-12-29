"""“翻开工艺库”一章的手绘图。"""
from figlib import Fig
from reg import fig


@fig("pdk_map")
def pdk_map():
    """上面一排是做芯片的几步，下面是每一步要读的文件。"""
    f = Fig(860, 330)
    cols = [("仿真电路", "ngspice", "seq", [("器件模型", ".spice"), ("单元的网表", ".spice")]),
            ("综合", "Yosys", "comb", [("单元的时间表", ".lib"), ("单元的行为", ".v")]),
            ("布局布线", "OpenROAD", "data", [("技术 LEF", ".tlef"), ("单元 LEF", ".lef"), ("轨道", "tracks.info")]),
            ("提取线电阻电容", "OpenRCX", "gold", [("电容表", "rules.openrcx"), ("技术 LEF", ".tlef")]),
            ("画版图、查规则", "Magic / KLayout", "ctl", [("工艺文件", ".tech"), ("规则", ".drc"), ("单元的图形", ".gds")]),
            ("比对网表", "Netgen", "mem", [("器件对照", "setup.tcl"), ("单元的网表", ".spice")])]
    w = 134
    for k, (step, tool, role, files) in enumerate(cols):
        x = 8 + k * 142
        f.box(x, 12, w, 58, step, tool, role=role, size=13)
        for j, (name, ext) in enumerate(files):
            y = 116 + j * 66
            f.box(x + 6, y, w - 12, 48, name, ext, role="io", size=12.5)
            if j == 0:
                f.wire((x + w / 2, y - 2), "v", 74, role=role, width=1.8)
            else:
                f.line(x + w / 2, y - 2, x + w / 2, y - 16, role=role, width=1.8)
        if k < len(cols) - 1:
            f.wire((x + w + 1, 41), "h", x + 141, width=1.6)
    f.text(430, 318, "同一个数会出现在好几个文件里，因为每个工具只读自己认识的格式", 12.5, "f-ink2")
    return f


@fig("pdk_record")
def pdk_record():
    """GDS 的一条记录：长度、种类、类型、数据。"""
    f = Fig(860, 214)
    parts = [("00 2c", "总长 44 个字节", "ctl", 96), ("10", "种类：XY，坐标", "data", 60), ("03", "类型：四字节整数", "seq", 60), ("00 00 00 00", "x = 0", "io", 128), ("00 00 00 00", "y = 0", "io", 128),
             ("00 00 05 64", "x = 1380", "gold", 128), ("00 00 00 00", "y = 0", "gold", 128), ("…", "", "io", 40)]
    x = 14
    for k, (raw, says, role, w) in enumerate(parts):
        f.box(x, 62, w, 46, raw, role=role, size=14, mono=True, rx=4)
        if says:
            up = k in (1, 3, 5)
            f.text(x + w / 2, 40 if up else 130, says, 12.5, weight=600)
            f.line(x + w / 2, 50 if up else 110, x + w / 2, 60 if up else 120, width=1.2)
        x += w + 8
    f.text(430, 172, "一格是 0.001 µm，所以 1380 是 1.38 µm：反相器的宽度", 13)
    f.text(430, 196, "整份版图就是几十万条这样的记录，前后相接", 12.5, "f-ink2")
    return f


@fig("pdk_narrow")
def pdk_narrow():
    """画的宽度和做出来的宽度。"""
    f = Fig(860, 250)
    s = 900                                                              # 一微米多少像素
    for k, (title, real, note) in enumerate((("画在版图上的", 0.14, "0.14 µm，LEF 按它算方块"), ("通电的部分", 0.101, "0.101 µm，两边各少了约 0.02"))):
        cx = 220 + k * 420
        f.text(cx, 20, title, 14, weight=700)
        f.rect(cx - 0.07 * s, 64, 0.14 * s, 96, "f-plain", 2, 'stroke-width="1.2" stroke-dasharray="5 4"')
        f.rect(cx - real * s / 2, 64, real * s, 96, "b-data", 5 if k else 0, 'opacity=".85"')
        f.wire((cx - real * s / 2, 178), "h", cx + real * s / 2, both=True, width=1.6)
        f.text(cx, 200, note, 13)
    f.wire((330, 112), "h", 520, width=2)
    f.text(425, 98, "曝光、刻蚀", 12.5, "f-ink2")
    f.text(430, 234, "同样的一格厚度，窄了 28%，电阻就大 39%；线越宽，这一点差别越不要紧", 13)
    return f
