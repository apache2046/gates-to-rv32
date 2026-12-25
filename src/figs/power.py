"""power 一章的手绘图。"""
from figlib import Fig
from reg import fig


def rail(f, x1, x2, y, name, role):
    f.line(x1, y, x2, y, role=role, width=2.8)
    f.text(x1 - 8, y, name, 11.5, f"t-{role}", anchor="end", weight=700)


def cap(f, x, y, s=1.0, role="gold"):
    """电容：上极板接 (x, y)，下极板的引线到 (x, y + 34)。"""
    f.line(x, y, x, y + 13 * s, role=role, width=2)
    f.line(x - 13 * s, y + 13 * s, x + 13 * s, y + 13 * s, role=role, width=2.6)
    f.line(x - 13 * s, y + 20 * s, x + 13 * s, y + 20 * s, role=role, width=2.6)
    f.line(x, y + 20 * s, x, y + 34 * s, role=role, width=2)


@fig("power_three")
def three():
    f = Fig(860, 270)
    for k, (x, title, role) in enumerate(((120, "翻转：给电容充电、放电", "data"), (400, "短路：两只管子都半开", "hot"), (680, "漏电：关着也漏", "gold"))):
        f.text(x + 24, 18, title, 14, f"t-{role}", weight=700)
        rail(f, x - 44, x + 50, 46, "V", "data")
        rail(f, x - 44, x + (150 if k == 0 else 50), 206, "0", "io")
        p, n = f.fet("p", x, 88, on=(k == 0) or None), f.fet("n", x, 164, on=False if k != 1 else None)
        f.line(x, 46, *p["t"], role="data", width=2)
        f.line(*p["b"], *n["t"], role="data", width=2)
        f.line(*n["b"], x, 206, role="io", width=2)
        if k == 0:
            f.line(x, 126, x + 110, 126, role="data", width=2)
            cap(f, x + 110, 126, s=1.15)
            f.line(x + 110, 165, x + 110, 206, role="gold", width=2)
            f.wire((x + 16, 56), "v", 112, "h", x + 94, role="hot", width=2.8)
        else:
            f.line(x, 126, x + 54, 126, role="data", width=2)
            f.wire((x + 16, 56), "v", 198, role="hot", width=2.8 if k == 1 else 1.4, dash=k == 2)
    f.text(144, 232, "每翻一次付一次", 12.5, "f-ink")
    f.text(144, 252, "½ · C · V² × 每秒翻的次数", 12.5, "f-ink2")
    f.text(424, 232, "只在翻转的途中有", 12.5, "f-ink")
    f.text(424, 252, "输入越缓越多", 12.5, "f-ink2")
    f.text(704, 232, "只要通着电就有", 12.5, "f-ink")
    f.text(704, 252, "越热、阈值越低越多", 12.5, "f-ink2")
    return f


@fig("power_flow")
def flow():
    f = Fig(860, 236)
    rtl = f.box(10, 20, 116, 54, "RTL", "处理器", role="comb")
    net = f.box(190, 20, 130, 54, "门级网表", "六千多个单元", role="comb")
    prog = f.box(10, 150, 116, 54, "程序", "crc.s", role="io")
    sim = f.box(190, 150, 130, 54, "门级仿真", "Icarus", role="ctl")
    vcd = f.box(388, 150, 136, 54, "VCD", "每根线翻了几次", role="data")
    lib = f.box(388, 20, 136, 54, "工艺库 .lib", "电容、内部能量", role="mem")
    sta = f.box(600, 86, 116, 58, "OpenSTA", "report_power", role="hot")
    out = f.box(766, 86, 84, 58, "µW", "按组、按单元", role="gold")
    f.wire(rtl.r, "h", net.x, role="comb")
    f.text(158, 34, "综合", 11.5, "t-comb", weight=650)
    f.wire(prog.r, "h", sim.x, role="io")
    f.wire(net.b, "v", sim.y, role="comb")
    f.wire(sim.r, "h", vcd.x, role="ctl")
    f.wire(vcd.r, "h", 562, "v", 128, "h", sta.x, role="data")
    f.wire(lib.r, "h", 562, "v", 102, "h", sta.x, role="mem")
    f.wire((255, 74), "v", 115, "h", sta.x, role="comb")
    f.wire(sta.r, "h", out.x, role="hot")
    f.text(420, 106, "网表也要读：谁接着谁", 11.5, "t-comb", weight=650)
    return f


@fig("power_icg")
def icg():
    f = Fig(860, 262)
    f.text(200, 18, "使能写在 if 里", 14, "f-ink", weight=700)
    f.text(640, 18, "时钟门控", 14, "f-ink", weight=700)
    # 左
    m = f.mux(120, 66, h=62, w=26, role="ctl")
    r = f.reg(210, 72, 70, 50, "32 位", size=13)
    f.wire(m["o"], "h", r.x, role="data")
    f.wire(r.r, "h", 330, role="data")
    f.wire((300, 97), "v", 46, "h", 92, "v", m["i"][0][1], "h", m["i"][0][0], role="data")
    f.dot(300, 97, "data")
    f.text(60, m["i"][1][1], "d", 13, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((66, m["i"][1][1]), "h", m["i"][1][0], role="data")
    f.wire((m["s"][0], 160), "v", m["s"][1], role="ctl")
    f.text(m["s"][0], 172, "en", 13, "t-ctl", mono=True, weight=700)
    f.wire((60, 204), "h", 245, "v", r.y2, role="hot", width=2.6)
    f.text(54, 204, "clk", 13, "t-hot", mono=True, weight=700, anchor="end")
    f.text(200, 232, "时钟每个周期都到；不写的时候，把旧值再写一遍", 12, "f-ink2")
    f.text(200, 250, "每一位前面还要一个选择器", 12, "f-ink2")
    # 右
    c = f.box(520, 170, 96, 58, "ICG", "锁存器 + 与门", role="hot")
    r2 = f.reg(700, 72, 70, 50, "32 位", size=13)
    f.text(584, 97, "d", 13, "f-ink", mono=True, weight=700, anchor="end")
    f.wire((590, 97), "h", r2.x, role="data")
    f.wire(r2.r, "h", 820, role="data")
    f.text(468, 186, "en", 13, "t-ctl", mono=True, weight=700, anchor="end")
    f.wire((474, 186), "h", c.x, role="ctl")
    f.text(468, 212, "clk", 13, "t-hot", mono=True, weight=700, anchor="end")
    f.wire((474, 212), "h", c.x, role="hot", width=2.6)
    f.wire(c.r, "h", 735, "v", r2.y2, role="hot", width=2.6)
    f.text(676, 187, "gclk", 13, "t-hot", mono=True, weight=700)
    f.text(640, 250, "en 为 0，时钟沿根本不来；选择器也省了", 12, "f-ink2")
    f.line(424, 8, 424, 254, role="line", width=1.2)
    return f


@fig("power_iso")
def iso():
    f = Fig(860, 188)
    for x, title in ((60, "操作数直接进：每个周期都空算一遍"), (490, "操作数隔离：不用的时候输入钉在 0")):
        on = x > 100
        f.text(x + 150, 18, title, 13.5, "f-ink", weight=700)
        b = f.box(x + 150, 50, 110, 84, "乘法器", "一千多个单元", role="mem" if on else "hot")
        for k, (s, y) in enumerate((("a", 72), ("b", 112))):
            f.text(x - 6, y, s, 13, "f-ink", mono=True, weight=700, anchor="end")
            if on:
                g = f.gate("and", x + 62, y - 11, s=0.68, role="ctl")
                f.wire((x, y - 4.8), "h", g["a"][0], role="data")
                f.wire(g["o"], "h", b.x, role="data")
                f.wire((x + 40, 160), "v", g["b"][1], "h", g["b"][0], role="ctl", arrow=False)
            else:
                f.wire((x, y), "h", b.x, role="data")
        if on:
            f.text(x + 40, 172, "en", 13, "t-ctl", mono=True, weight=700)
        f.wire(b.r, "h", x + 306, role="data")
    return f


@fig("power_domain")
def domain():
    f = Fig(860, 300)
    f.line(30, 30, 830, 30, role="data", width=3)
    f.text(24, 30, "V", 13, "t-data", anchor="end", weight=700)
    sw = f.box(150, 52, 150, 40, "电源开关", role="hot")
    f.line(225, 30, 225, 52, role="data", width=2.4)
    f.wire(sw.b, "v", 124, role="hot", width=2.4)
    g = f.group(40, 124, 372, 124, "可以断电的区域（例如一个乘法加速器）", role="ctl")
    f.box(62, 156, 132, 60, "普通触发器", "断电就丢", role="io")
    f.box(212, 156, 180, 60, "保持寄存器", "一小块一直有电，存着要紧的几位", role="mem")
    iso = f.box(470, 156, 104, 60, "隔离单元", "断电时输出钉在 0", role="gold")
    f.wire(g.r, "h", iso.x, role="data")
    on = f.box(640, 124, 180, 124, "一直有电的区域", "处理器、唤醒逻辑", role="comb")
    f.wire(iso.r, "h", on.x, role="data")
    f.line(730, 30, 730, 124, role="data", width=2.4)
    f.wire((730, 248), "v", 280, "h", 18, "v", 72, "h", sw.x, role="ctl", dash=True)
    f.text(430, 268, "先隔离，再保存，最后断电；上电时反过来", 12, "t-ctl", weight=650)
    return f


@fig("power_race")
def race():
    f = Fig(860, 214)
    for x, title in ((60, "跑完就歇：1.8 V，80 MHz"), (490, "刚好赶上：1.2 V，约 29 MHz")):
        slow = x > 100
        f.text(x + 150, 18, title, 13.5, "f-ink", weight=700)
        f.line(x, 40, x, 168, role="line", width=1.4)
        f.wire((x, 168), "h", x + 320, role="line")
        w, h = (278, 18) if slow else (100, 112)                 # 面积之比 0.447，和实测的能量之比一样
        f.rect(x + 1, 168 - h, w, h, "f-mem" if slow else "f-hot", 2, 'stroke-width="1.3"')
        if slow:
            f.text(x + 1 + w / 2, 132, "同样多的指令，能量剩 45%", 12, "f-ink", weight=650)
        else:
            f.text(x + 1 + w / 2, 168 - h / 2, "同样多\n的指令", 12, "f-ink", weight=650)
        if not slow:
            f.text(x + 190, 156, "时钟关掉", 12, "f-ink2")
        f.line(x + 279, 40, x + 279, 168, role="ctl", dash=True, width=1.4)
        f.text(x + 279, 184, "期限", 12, "t-ctl", weight=650)
        f.text(x - 6, 50, "功率", 11.5, "f-ink2", anchor="end")
    f.text(430, 204, "方块的面积就是能量", 12.5, "f-ink")
    return f
