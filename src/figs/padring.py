"""padring 一章的手绘图。剖面的角色和 tapeout、silicon 一致：衬底 io，N 阱 comb，N+ data，P+ seq，金属 ctl，栅极 hot；电源线 gold，地 mem。"""
from __future__ import annotations

from figlib import Fig
from reg import fig


def diode(f: Fig, x: float, y: float, up: bool = True, role: str = "io", s: float = 1.0) -> None:
    """竖着的二极管，(x, y) 是中心；up：电流往上走。"""
    d = -1 if up else 1
    f.raw(f'<path d="M{x - 9 * s:g},{y - d * 7 * s:g} L{x + 9 * s:g},{y - d * 7 * s:g} L{x:g},{y + d * 7 * s:g} Z" class="b-{role}"/>'
          f'<path d="M{x - 9 * s:g},{y + d * 7 * s:g} L{x + 9 * s:g},{y + d * 7 * s:g}" class="s-{role}" fill="none" stroke-width="2.4"/>')


def resistor(f: Fig, x: float, y: float, long: float = 46, down: bool = True, role: str = "ink") -> None:
    """电阻，从 (x, y) 开始往下（或者往右）long 那么长。"""
    n, w, a = 6, 6.5, (long - 12) / 6
    pts = [(0, 0), (0, 6)] + [((w if k % 2 else -w), 6 + a * (k + .5)) for k in range(n)] + [(0, long - 6), (0, long)]
    pts = [(x + (p if down else q), y + (q if down else p)) for p, q in pts]
    f.raw('<path d="M' + " L".join(f"{p:g},{q:g}" for p, q in pts) + f'" class="s-{role}" fill="none" stroke-width="1.8" stroke-linejoin="round"/>')


def bjt(f: Fig, x: float, y: float, kind: str, role: str, s: float = 1.0, flip: bool = False) -> dict:
    """双极晶体管，(x, y) 是基极那一竖的中心。返回三个脚的位置：b 在左（flip 时在右），上面和下面各一个。npn 的发射极在下，pnp 的在上。"""
    k = -1 if flip else 1
    top, bot, arrow = (x + 20 * k * s, y - 30 * s), (x + 20 * k * s, y + 30 * s), None
    f.raw(f'<g class="s-{role}" fill="none" stroke-width="2.2" stroke-linecap="round"><path d="M{x:g},{y - 17 * s:g} V{y + 17 * s:g}" stroke-width="4"/><path d="M{x:g},{y - 8 * s:g} L{top[0]:g},{y - 20 * s:g} V{top[1]:g}"/>'
          f'<path d="M{x:g},{y + 8 * s:g} L{bot[0]:g},{y + 20 * s:g} V{bot[1]:g}"/><path d="M{x:g},{y:g} H{x - 16 * k * s:g}"/></g>')
    # 箭头画在发射极上：npn 往外，pnp 往里
    if kind == "npn":
        a, d = (x + 15 * k * s, y + 17 * s), (k * .86, .51)
    else:
        a, d = (x + 5 * k * s, y - 11 * s), (-k * .86, .51)
    px, py = -d[1], d[0]
    arrow = [(a[0] + 5 * d[0] * s, a[1] + 5 * d[1] * s), (a[0] - 5 * d[0] * s + 4.6 * px * s, a[1] - 5 * d[1] * s + 4.6 * py * s), (a[0] - 5 * d[0] * s - 4.6 * px * s, a[1] - 5 * d[1] * s - 4.6 * py * s)]
    f.raw('<path d="M' + " L".join(f"{p:.1f},{q:.1f}" for p, q in arrow) + f' Z" class="b-{role}"/>')
    return {"b": (x - 16 * k * s, y), "top": top, "bot": bot}


@fig("padring_io")
def padring_io():
    f = Fig(860, 344)
    f.rect(8, 26, 300, 306, "f-comb", rx=6, extra='style="fill-opacity:.35;stroke:none"')
    f.rect(312, 26, 540, 306, "f-gold", rx=6, extra='style="fill-opacity:.45;stroke:none"')
    f.text(158, 13, "1.2 V 这一边", 13, "t-comb", weight=650)
    f.text(560, 13, "3.3 V 这一边", 13, "t-gold", weight=650)
    f.text(18, 88, "要送的值", 13, anchor="start")
    f.text(18, 132, "让不让送", 13, anchor="start")
    f.text(18, 286, "收到的值", 13, anchor="start")
    dec = f.box(116, 66, 100, 88, "译码", "两根各算各的", role="comb")
    f.wire((82, 88), "h", 116, role="data")
    f.wire((82, 132), "h", 116, role="ctl")
    up, dn = f.box(262, 54, 100, 42, "电平转换", role="seq", size=13), f.box(262, 124, 100, 42, "电平转换", role="seq", size=13)
    f.wire((216, 75), "h", 262, role="comb")
    f.wire((216, 145), "h", 262, role="comb")
    p, n = f.fet("p", 470, 75, 1.0), f.fet("n", 470, 145, 1.0)
    f.wire(up.r, "h", p["g"][0], role="comb", arrow=False)
    f.wire(dn.r, "h", n["g"][0], role="comb", arrow=False)
    x = p["t"][0]
    f.line(x, p["b"][1], x, n["t"][1], role="data", width=2)
    f.line(x, p["t"][1], x, 40, role="gold", width=2)
    f.line(x, n["b"][1], x, 184, role="mem", width=2)
    f.line(396, 40, 700, 40, role="gold", width=2.6)
    f.line(396, 184, 700, 184, role="mem", width=2.6)
    f.text(392, 40, "3.3 V", 12, "t-gold", anchor="end", weight=650)
    f.text(392, 184, "地", 12, "t-mem", anchor="end", weight=650)
    f.text(x + 14, 75, "P 管\n107 µm 宽", 12, "f-ink2", anchor="start")
    f.text(x + 14, 145, "N 管\n35 µm 宽", 12, "f-ink2", anchor="start")
    y = (p["b"][1] + n["t"][1]) / 2
    pad = f.box(752, y - 28, 88, 56, "焊盘", "70 µm 见方", role="gold", size=14)
    f.line(x, y, 752, y, role="data", width=2.4)
    for up_, a, b in ((True, 40, y), (False, y, 184)):
        diode(f, 650, (a + b) / 2, up=True, role="hot")
        f.line(650, a, 650, (a + b) / 2 - 7, role="hot")
        f.line(650, (a + b) / 2 + 7, 650, b, role="hot")
    f.text(634, 74, "静电用的", 12, "t-hot", anchor="end", weight=650)
    f.text(634, 146, "二极管", 12, "t-hot", anchor="end", weight=650)
    # 收的那一路
    f.dot(700, y, role="data")
    f.line(700, y, 700, 244, role="data", width=2)
    resistor(f, 700, 244, 42, role="ink")
    f.line(700, 286, 442, 286, role="data", width=2)
    f.text(714, 265, "587 Ω，再加\n一对小二极管", 12, "f-ink2", anchor="start")
    down = f.box(322, 264, 120, 44, "电平转换", "没有回差", role="seq", size=13)
    f.wire(down.l, "h", 82, role="data")
    f.text(572, 268, "先挡一下，栅极才不会直接挨打", 12, "f-ink2")
    return f


@fig("padring_bjt")
def padring_bjt():
    f = Fig(860, 300)
    heads = ("一个结，正着导通", "N 区薄，底下还有一个反着的结", "它就是一只晶体管")
    for k, t in enumerate(heads):
        f.text(142 + 288 * k, 14, t, 13.5, "f-ink", weight=650)

    def stack(x: float, thin: bool) -> None:
        f.rect(x, 48, 200, 38, "f-seq", rx=0)
        f.text(x + 12, 67, "P+", 13, "t-seq", anchor="start", weight=650)
        h = 46 if thin else 142
        f.rect(x, 86, 200, h, "f-comb", rx=0)
        f.text(x + 12, 86 + (24 if thin else 71), "N", 13, "t-comb", anchor="start", weight=650)
        if thin:
            f.rect(x, 132, 200, 26, "f-paper", rx=0, extra='style="stroke:none;fill-opacity:.9"')
            f.rect(x, 158, 200, 70, "f-io", rx=0)
            f.text(x + 12, 193, "P", 13, "t-io", anchor="start", weight=650)
            f.text(x + 208, 145, "耗尽层", 11.5, "f-ink2", anchor="start")

    stack(42, False)
    stack(330, True)
    hole = lambda x, y: f.raw(f'<circle cx="{x}" cy="{y}" r="4.6" class="f-paper" style="stroke:var(--seq);stroke-width:2"/>')  # noqa: E731
    for k in range(5):
        x = 92 + 32 * k
        hole(x, 60)
        f.wire((x, 68), "v", (120, 146, 132, 152, 116)[k], role="seq")
    f.text(142, 188, "空穴倒进来，走着走着\n碰上电子，一起消失", 12.5, "f-ink2")
    f.wire((286, 107), "h", 246, role="comb")
    f.text(286, 134, "电子要\n一直补进来", 11.5, "t-comb")
    f.wire((562, 107), "h", 534, role="comb")
    f.text(567, 92, "只补一点", 11.5, "t-comb")
    for k in range(5):
        x = 380 + 32 * k
        hole(x, 60)
        f.wire((x, 68), "v", 210 if k != 2 else 118, role="seq")
    f.text(446, 250, "路太短，多数来不及消失。一到反着的结，\n就被那里的电场扫下去", 12.5, "f-ink2")
    q = bjt(f, 690, 138, "pnp", "seq", 1.6)
    f.line(q["top"][0], q["top"][1], q["top"][0], 60, role="seq", width=2.2)
    f.line(q["bot"][0], q["bot"][1], q["bot"][0], 216, role="seq", width=2.2)
    f.line(q["b"][0], 138, 630, 138, role="seq", width=2.2)
    f.text(736, 66, "发射极：P+", 12.5, "f-ink", anchor="start")
    f.text(626, 124, "基极：N", 12.5, "f-ink", anchor="end", over=True)
    f.text(736, 212, "集电极：P", 12.5, "f-ink", anchor="start")
    f.text(718, 250, "从基极拿走 1 份电流，\n就有 β 份从上面走到下面", 12.5, "f-ink2")
    f.text(430, 288, "把 P 和 N 对调，空穴换成电子，就是 NPN", 12, "f-ink2")
    return f


@fig("padring_pnpn")
def padring_pnpn():
    f = Fig(860, 392)
    f.rect(10, 78, 520, 250, "f-io", rx=0)
    f.rect(282, 78, 236, 112, "f-comb", rx=0)
    f.text(20, 314, "P 型衬底", 12.5, "t-io", anchor="start", weight=650)
    f.text(508, 178, "N 阱", 12.5, "t-comb", anchor="end", weight=650)
    for x, t, r in ((28, "P+", "seq"), (182, "N+", "data"), (312, "P+", "seq"), (456, "N+", "data")):
        f.rect(x, 78, 50, 24, f"b-{r}", rx=2)
        f.text(x + 25, 90, t, 12, "b-paper", weight=650)
    for x, t in ((53, "抽头"), (207, "N 管的源极"), (337, "P 管的源极"), (481, "抽头")):
        f.text(x, 62, t, 12, "f-ink2")
        f.line(x, 78, x, 71, role="ctl", width=2.6)
    f.wire((53, 53), "v", 34, "h", 207, "v", 53, role="mem", arrow=False, width=2.6, radius=3)
    f.wire((337, 53), "v", 34, "h", 481, "v", 53, role="gold", arrow=False, width=2.6, radius=3)
    f.text(130, 20, "地", 13, "t-mem", weight=650)
    f.text(409, 20, "3.3 V", 13, "t-gold", weight=650)
    # 空穴：从 P+ 源极往下，穿过薄薄的阱，进衬底，再横着走到衬底的抽头
    f.wire((337, 104), "v", 262, "h", 174, role="seq", width=3, arrow=False)
    f.wire((100, 262), "h", 53, "v", 106, role="seq", width=3)
    # 电子：从 N+ 源极出来，横着进 N 阱，再走到阱的抽头
    f.wire((207, 104), "v", 152, "h", 392, role="data", width=3, arrow=False)
    f.wire((454, 152), "h", 481, "v", 106, role="data", width=3)
    resistor(f, 100, 262, 74, down=False, role="hot")
    f.text(137, 284, "衬底的电阻", 12, "t-hot", weight=650)
    resistor(f, 392, 152, 62, down=False, role="hot")
    f.text(424, 134, "阱的电阻", 12, "t-hot", weight=650)
    f.badge(320, 226, "1", role="seq")
    f.badge(226, 262, "2", role="seq")
    f.badge(246, 152, "3", role="data")
    f.badge(372, 152, "4", role="data")
    # 等效电路
    x, y0, y1 = 596, 44, 330
    f.line(x - 16, y0, x + 200, y0, role="gold", width=2.6)
    f.text(x + 92, y0 - 15, "3.3 V", 12.5, "t-gold", weight=650)
    f.line(x - 16, y1, x + 200, y1, role="mem", width=2.6)
    f.text(x + 92, y1 + 16, "地", 12.5, "t-mem", weight=650)
    p = bjt(f, x + 44, 122, "pnp", "seq", 1.15, flip=True)                  # 发射极在上，基极在右
    n = bjt(f, x + 142, 246, "npn", "data", 1.15, flip=False)               # 发射极在下，基极在左
    f.line(p["top"][0], p["top"][1], p["top"][0], y0, role="seq", width=2.2)
    f.line(p["bot"][0], p["bot"][1], p["bot"][0], 246, role="seq", width=2.2)
    f.line(p["bot"][0], 246, n["b"][0], 246, role="seq", width=2.2)
    f.line(n["top"][0], n["top"][1], n["top"][0], 122, role="data", width=2.2)
    f.line(n["top"][0], 122, p["b"][0], 122, role="data", width=2.2)
    f.line(n["bot"][0], n["bot"][1], n["bot"][0], y1, role="data", width=2.2)
    f.line(n["top"][0], y0, n["top"][0], 60, role="hot", width=1.8)
    resistor(f, n["top"][0], 58, 50, role="hot")
    f.line(n["top"][0], 106, n["top"][0], 122, role="hot", width=1.8)
    f.text(n["top"][0] + 14, 84, "阱的电阻", 12, "t-hot", anchor="start")
    f.line(p["bot"][0], 246, p["bot"][0], 266, role="hot", width=1.8)
    resistor(f, p["bot"][0], 264, 50, role="hot")
    f.line(p["bot"][0], 312, p["bot"][0], y1, role="hot", width=1.8)
    f.text(p["bot"][0] - 12, 290, "衬底的\n电阻", 12, "t-hot", anchor="end")
    f.dot(p["bot"][0], 246, role="seq")
    f.dot(n["top"][0], 122, role="data")
    f.text(p["top"][0] - 14, 96, "PNP", 12.5, "t-seq", anchor="end", weight=650)
    f.text(n["bot"][0] + 14, 276, "NPN", 12.5, "t-data", anchor="start", weight=650)
    f.text(x + 92, 184, "你供我，我供你", 12.5, "f-ink2", weight=600)
    f.text(430, 368, "1 空穴穿过薄薄的 N 阱　2 在衬底里走，把衬底抬高　3 电子被抬高的衬底放出来　4 在阱里走，把阱压低，于是又有更多的 1", 12.5, "f-ink")
    return f


@fig("padring_macro")
def padring_macro():
    f = Fig(860, 330)
    f.text(214, 14, "只有两层竖条：永远碰不到", 13.5, "f-ink", weight=650)
    f.text(640, 14, "中间垫一层横条：每个交点打一片过孔", 13.5, "f-ink", weight=650)
    for x0, fixed in ((44, False), (470, True)):
        f.rect(x0 + 40, 58, 260, 210, "f-seq", rx=3)
        f.text(x0 + 170, 282, "SRAM 宏", 12.5, "t-seq", weight=650)
        for k in range(5):                                                  # 宏自己的电源脚：第 4 层，竖的
            f.rect(x0 + 66 + 50 * k, 66, 12, 194, "b-gold" if k % 2 == 0 else "b-mem", rx=0, extra='style="opacity:.85"')
        if fixed:
            for k in range(4):                                              # 我们加的：第 5 层，横的
                f.rect(x0 + 8, 84 + 48 * k, 324, 12, "b-gold" if k % 2 == 0 else "b-mem", rx=0, extra='style="opacity:.5"')
        for k, r in enumerate(("gold", "mem")):                             # 电源网格：顶上第一层厚金属，竖的
            f.rect(x0 + 85 + 150 * k, 40, 24, 250, f"b-{r}", rx=0, extra='style="opacity:.42"')
        if fixed:
            for i in range(4):
                for k in range(5):
                    if i % 2 == k % 2:
                        f.rect(x0 + 67 + 50 * k, 85 + 48 * i, 10, 10, "b-hot", rx=1)
                f.rect(x0 + 90 + 150 * (i % 2), 85 + 48 * i, 14, 10, "b-hot", rx=1)
    for x, cls, op, t in ((60, "b-gold", .85, "宏的电源脚，Metal4，竖"), (290, "b-gold", .5, "自己加的，Metal5，横"), (508, "b-gold", .42, "电源网格，TopMetal1，竖"), (740, "b-hot", 1, "过孔")):
        f.rect(x, 312, 18, 12, cls, rx=2, extra=f'style="opacity:{op}"')
        f.text(x + 24, 318, t, 12, "f-ink2", anchor="start")
    return f


@fig("padring_lvs")
def padring_lvs():
    f = Fig(860, 300)
    f.text(206, 14, "版图里是这样", 13.5, "f-ink", weight=650)
    f.text(650, 14, "LVS 看到的是这样", 13.5, "f-ink", weight=650)
    f.line(20, 74, 402, 74, role="gold", width=8)
    f.text(20, 54, "3.3 V 的环", 12, "t-gold", anchor="start", weight=650)
    for k, x in enumerate((34, 164, 294)):
        f.rect(x, 66, 88, 100, "f-io", rx=3, extra='style="fill-opacity:.55"')
        f.text(x + 44, 96, "IO 单元", 12, "f-ink2")
        gap = 9 if k == 1 else 0
        f.line(x + 44, 112, x + 44, 166, role="gold", width=8)
        f.rect(x + 12, 170 + gap, 64, 56, "b-gold", rx=2)
        if not gap:
            f.rect(x + 40, 160, 8, 14, "b-gold", rx=0)
        f.text(x + 44, 244 + gap, "IOVDD", 12, "f-ink", mono=True)
    f.rect(178, 168, 60, 10, "b-hot", rx=0, extra='style="opacity:.45"')
    f.text(273, 173, "断开了", 12.5, "t-hot", weight=650)
    for k, x in enumerate((488, 608, 728)):
        f.rect(x, 66, 88, 100, "f-box", rx=3, extra='style="fill:var(--ink3);fill-opacity:.75;stroke:none"')
        f.text(x + 44, 110, "黑盒子", 12.5, "b-paper", weight=650)
        f.line(x + 44, 166, x + 44, 196, role="gold", width=2.4)
        f.text(x + 44, 210, "IOVDD", 12, "f-ink", mono=True)
    f.wire((532, 222), "v", 240, "h", 772, "v", 222, role="gold", arrow=False, width=2.4, radius=3)
    f.line(652, 222, 652, 240, role="gold", width=2.4)
    f.text(652, 258, "名字一样，就当成同一根线", 12.5, "t-hot", weight=650)
    f.text(206, 282, "中间那个焊盘谁也没碰到，一点电也送不进去", 12.5, "f-ink2")
    f.text(652, 282, "三个都在，三个都“接上了”：match uniquely", 12.5, "f-ink2")
    return f


@fig("padring_ant")
def padring_ant():
    f = Fig(860, 280)
    for x0, done in ((14, False), (446, True)):
        gate, drain, end = x0 + 62, x0 + 356, x0 + 288
        f.text(x0 + 200, 14, "全部做完以后：规则文件看到的" if done else "刚刻完 Metal2 的时候", 13.5, "f-ink", weight=650)
        f.rect(x0, 196, 400, 40, "f-io", rx=0)
        f.rect(drain - 28, 196, 56, 15, "b-data", rx=2)
        f.text(drain, 223, "驱动它的漏极", 12, "t-data", weight=650)
        f.rect(gate - 26, 191, 52, 5, "b-paper", rx=0, extra='style="stroke:var(--hot);stroke-width:1"')
        f.rect(gate - 26, 175, 52, 16, "b-hot", rx=0)
        f.text(gate - 34, 183, "栅极", 12, "t-hot", anchor="end", weight=650)
        for x in (gate, drain):                                             # 接触孔、Metal1、过孔
            f.rect(x - 5, 152, 10, 23 if x == gate else 44, "b-ctl", rx=0, extra='style="opacity:.6"')
            f.rect(x - 18, 140, 36, 12, "b-ctl", rx=1)
            f.rect(x - 5, 124, 10, 16, "b-ctl", rx=0, extra='style="opacity:.6"')
        f.rect(gate - 18, 108, end + 14 - gate + 18, 16, "b-ctl", rx=1)
        f.rect(drain - 18, 108, 36, 16, "b-ctl", rx=1)
        f.text((gate + end) / 2, 116.5, "Metal2", 11.5, "b-paper", weight=650)
        dash = 'stroke-dasharray="4 3" style="fill:none"'
        for x, w, y, h in ((end - 5, 10, 90, 18), (drain - 5, 10, 90, 18), (end - 14, drain + 18 - end + 14, 74, 16)):
            f.rect(x, y, w, h, "b-ctl" if done else "f-ctl", rx=1, extra='style="opacity:.75"' if done and w == 10 else "" if done else dash)
        f.text((end + drain) / 2 + 2, 82.5, "Metal3", 11.5, "b-paper" if done else "t-ctl", weight=650)
        if not done:
            f.text((end + drain) / 2 + 2, 60, "还不存在", 12, "t-ctl", weight=650)
        if done:
            f.wire((gate + 40, 100), "h", end - 22, "v", 66, "h", drain + 25, "v", 194, role="mem", width=2.6)
            f.text(x0 + 200, 262, "整根网上找得到漏极，算有出路：不报", 12.5, "t-mem", weight=650)
        else:
            for k in range(8):
                f.text(gate + 26 + 25 * k, 99, "+", 15, "t-hot", weight=700)
            f.wire((gate, 197), "v", 229, role="hot", width=3)
            f.text(gate + 32, 166, "只有这一条路：\n击穿栅氧", 12, "t-hot", anchor="start", weight=650)
            f.text(x0 + 200, 262, "金属是栅极的三百倍，没有出路：应当报错", 12.5, "t-hot", weight=650)
    return f
