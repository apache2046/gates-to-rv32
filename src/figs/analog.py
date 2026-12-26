"""analog 一章的手绘图。P 管在上，N 管在下；只当二极管用的 PNP 画成二极管，旁边写并联几只。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 零件 ─────────────────────────
def rail(f, x1, x2, y, name, role):
    f.line(x1, y, x2, y, role=role, width=2.8)
    f.text(x1 - 8, y, name, 12, f"t-{role}", anchor="end", weight=700)


def mos(f, kind, x, y, left=True, role="comb", dash=False):
    """晶体管，(x, y) 是沟道中点，栅极在左或在右。返回栅极、上端、下端的坐标。"""
    g = -1 if left else 1
    a = f'class="b-none s-{role}" stroke-width="2" stroke-linecap="round"' + (' stroke-dasharray="4 3"' if dash else "")
    f.raw(f'<path d="M{x},{y - 26} V{y - 12} H{x + 8 * g} V{y + 12} H{x} V{y + 26}" {a}/>')
    f.raw(f'<path d="M{x + 13 * g},{y - 12} V{y + 12}" class="b-none s-{role}" stroke-width="2.4"/>')
    e = 13
    if kind == "p":
        f.raw(f'<circle cx="{x + 17.5 * g}" cy="{y}" r="3.6" class="b-paper s-{role}" stroke-width="1.6"/>')
        e = 21
    f.line(x + e * g, y, x + 30 * g, y, role=role, width=1.8)
    return {"g": (x + 30 * g, y), "t": (x, y - 26), "b": (x, y + 26)}


def res(f, x, y1, y2, name="", role="io", side=1):
    """竖放的电阻，从 y1 到 y2。"""
    m, h = (y1 + y2) / 2, min(40, y2 - y1 - 12)
    f.line(x, y1, x, m - h / 2, role=role, width=2)
    f.rect(x - 7, m - h / 2, 14, h, f"f-{role}", 2, 'stroke-width="1.6"')
    f.line(x, m + h / 2, x, y2, role=role, width=2)
    if name:
        f.text(x + 15 * side, m, name, 12.5, f"t-{role}", anchor="start" if side > 0 else "end", weight=700)


def cap(f, x, y1, y2, name="", role="gold", side=1):
    m = (y1 + y2) / 2
    f.line(x, y1, x, m - 4, role=role, width=2)
    f.line(x - 13, m - 4, x + 13, m - 4, role=role, width=2.6)
    f.line(x - 13, m + 4, x + 13, m + 4, role=role, width=2.6)
    f.line(x, m + 4, x, y2, role=role, width=2)
    if name:
        f.text(x + 19 * side, m, name, 12.5, f"t-{role}", anchor="start" if side > 0 else "end", weight=700)


def diode(f, x, y1, y2, name="", role="seq", down=True, side=1, w=1.0):
    """二极管，箭头是电流能走的方向。"""
    m, d = (y1 + y2) / 2, 1 if down else -1
    f.line(x, y1, x, y2, role=role, width=2 * w)
    f.raw(f'<path d="M{x - 11 * w},{m - 9 * w * d} H{x + 11 * w} L{x},{m + 9 * w * d} Z" class="f-{role}" stroke-width="1.6" stroke-linejoin="round"/>')
    f.line(x - 11 * w, m + 9 * w * d, x + 11 * w, m + 9 * w * d, role=role, width=2.4)
    if name:
        f.text(x + (18 * w) * side, m, name, 12.5, f"t-{role}", anchor="start" if side > 0 else "end", weight=700)


def schmitt(f, x, y):
    """施密特触发器：缓冲器里画一个小小的回线。"""
    f.gate("buf", x, y, s=1.0, role="comb")
    f.raw(f'<path d="M{x + 7},{y + 21} h9 v-8 h6 M{x + 11},{y + 21} v-8 h9" class="b-none s-comb" stroke-width="1.3"/>')


def amp(f, x, y, w=62, h=62, plus_top=True, role="hot"):
    """放大器，尖朝右，(x, y) 是左边的中点。返回两个输入和输出。"""
    f.raw(f'<path d="M{x},{y - h / 2} L{x + w},{y} L{x},{y + h / 2} Z" class="f-{role}" stroke-width="1.6" stroke-linejoin="round"/>')
    a, b = (x, y - h / 4), (x, y + h / 4)
    f.text(x + 11, a[1], "+" if plus_top else "−", 14, f"t-{role}", weight=700)
    f.text(x + 11, b[1], "−" if plus_top else "+", 14, f"t-{role}", weight=700)
    return {"p": a if plus_top else b, "n": b if plus_top else a, "o": (x + w, y)}


# ───────────────────────── 1 小电脑里的模拟零件 ─────────────────────────
@fig("analog_map")
def board():
    f = Fig(860, 392)
    f.group(8, 22, 844, 360, "小电脑的电路板", role="io")
    usb = f.box(24, 66, 78, 48, "USB", "5 V", role="io")
    u5 = f.box(150, 44, 150, 48, "稳压器 U5", "5 V → 3.3 V", role="gold")
    u6 = f.box(150, 108, 150, 48, "稳压器 U6", "5 V → 1.2 V", role="gold")
    y1 = f.box(150, 196, 150, 48, "石英振荡器 Y1", "25 MHz", role="seq")
    u7 = f.box(150, 280, 150, 48, "复位芯片 U7", "3.3 V 好了，再等一会儿", role="ctl")
    f.wire(usb.r, "h", 126, "v", u5.cy, "h", u5.x, role="gold")
    f.wire((126, 90), "v", u6.cy, "h", u6.x, role="gold")
    f.group(372, 40, 468, 300, "芯片里面", role="comb")
    pad = f.box(388, 60, 96, 264, "", role="mem")
    f.text(436, 82, "引脚", 13.5, "f-ink", weight=700)
    f.text(436, 118, "静电保护", 12.5, "t-mem", weight=700)
    f.text(436, 152, "电平转换", 12.5, "t-mem", weight=700)
    f.text(436, 172, "3.3 V ↔ 1.2 V", 11.5, "f-ink2")
    core = f.box(638, 124, 190, 112, "处理器", "数字电路", role="comb", size=17)
    bg = f.box(638, 60, 84, 40, "带隙基准", role="gold", size=13, dash=True)
    ld = f.box(744, 60, 84, 40, "稳压器", role="gold", size=13, dash=True)
    pll = f.box(520, 197, 84, 46, "锁相环", role="seq", size=13.5, dash=True)
    por = f.box(520, 281, 84, 46, "上电复位", role="ctl", size=13.5, dash=True)
    for u, name, role in ((u5, "3.3 V", "gold"), (u6, "1.2 V", "gold"), (y1, "时钟", "seq"), (u7, "复位", "ctl")):
        f.wire(u.r, "h", pad.x, role=role)
        f.text(336, u.cy - 14, name, 12, f"t-{role}", weight=700)
    f.wire((pad.x2, 220), "h", pll.x, role="seq")
    f.wire(pll.r, "h", core.x, role="seq")
    f.wire((pad.x2, 304), "h", por.x, role="ctl")
    f.wire(por.r, "h", 733, "v", core.y2, role="ctl")
    f.wire(bg.r, "h", ld.x, role="gold")
    f.wire((ld.cx, ld.y2), "v", core.y, role="gold")
    f.text(606, 360, "虚线：许多芯片自己带着这些；小电脑把它们留在板上", 12.5, "f-ink2")
    return f


# ───────────────────────── 2 带隙基准 ─────────────────────────
@fig("analog_bandgap")
def bandgap():
    f = Fig(860, 420)
    top, bot, bus, ya = 36, 372, 122, 232
    rail(f, 96, 812, top, "3.3 V", "data")
    rail(f, 96, 812, bot, "地", "io")
    A, B, R = 150, 350, 560
    f.line(120, bus, 800, bus, role="ctl", width=2)
    f.text(112, bus, "pg", 13, "t-ctl", anchor="end", mono=True, weight=700)
    for x in (A, B, R):
        t = mos(f, "p", x, 78)
        f.line(x, top, *t["t"], role="data", width=2)
        f.line(x - 30, 78, x - 30, bus, role="ctl", width=1.8)
        f.dot(x - 30, bus, "ctl")
        f.wire((x + 16, 92), "v", 152, role="data", width=2.2)
        f.text(x + 24, 140, "I", 14, "t-data", anchor="start", weight=700)
    f.line(A, 104, A, ya, role="io", width=2)
    f.line(B, 104, B, ya, role="io", width=2)
    f.line(R, 104, R, 200, role="io", width=2)
    # 放大器：尖朝上，输出接 pg
    f.raw(f'<path d="M212,214 L288,214 L250,154 Z" class="f-hot" stroke-width="1.6" stroke-linejoin="round"/>')
    f.text(230, 204, "−", 14, "t-hot", weight=700)
    f.text(270, 204, "+", 14, "t-hot", weight=700)
    f.wire((A, ya), "h", 230, "v", 214, role="hot", arrow=False)
    f.wire((B, ya), "h", 270, "v", 214, role="hot", arrow=False)
    f.wire((250, 154), "v", bus, role="ctl")
    f.dot(A, ya, "hot")
    f.dot(B, ya, "hot")
    f.text(A - 12, ya, "a", 14, "t-hot", anchor="end", mono=True, weight=700)
    f.text(B + 12, ya, "b", 14, "t-hot", anchor="start", mono=True, weight=700)
    f.text(250, 252, "让 a、b 一样高", 12, "t-hot", weight=650)
    diode(f, A, ya, bot, "1 只", side=-1)
    res(f, B, ya, 296, "R1")
    diode(f, B, 296, bot, "8 只并联")
    # 输出
    f.dot(R, 200, "mem", 4)
    f.wire((R, 200), "h", 640, role="mem", width=2.4)
    f.text(648, 200, "ref ≈ 1.23 V", 14, "t-mem", anchor="start", weight=700)
    res(f, R, 200, 296, "R2")
    diode(f, R, 296, bot, "1 只")
    # 启动
    s = f.box(680, 246, 148, 54, "启动电路", "ref 是 0 就拉一把 pg", role="gold")
    f.wire((800, s.y), "v", bus + 3, role="gold", dash=True)
    f.wire((612, 200), "v", s.cy, "h", s.x, role="gold", dash=True)
    f.dot(612, 200, "gold")
    f.text(454, 402, "R1 上的电压 = 两边 PNP 的电压差，所以 I = 电压差 ÷ R1；ref = 一只 PNP 的电压 + I × R2", 13, "f-ink")
    return f


# ───────────────────────── 3 稳压器的环 ─────────────────────────
@fig("analog_ldo")
def ldo():
    f = Fig(860, 336)
    top, bot = 40, 288
    rail(f, 96, 700, top, "3.3 V", "data")
    rail(f, 96, 812, bot, "地", "io")
    a = amp(f, 210, 150, 74, 76, plus_top=False)
    f.text(238, 98, "放大器", 12.5, "t-hot", weight=700)
    f.wire((120, a["n"][1]), "h", 210, role="gold", width=2)
    f.text(118, a["n"][1] - 14, "ref 1.23 V", 12.5, "t-gold", anchor="start", weight=700)
    t = mos(f, "p", 420, 150)
    f.line(420, top, *t["t"], role="data", width=2.4)
    f.wire(a["o"], "h", t["g"][0], role="hot", arrow=False)
    f.text(336, 136, "pg", 13, "t-hot", mono=True, weight=700)
    f.text(434, 150, "调整管", 13, "t-comb", anchor="start", weight=700)
    f.line(*t["b"], 420, 200, role="mem", width=2.4)
    f.line(420, 200, 700, 200, role="mem", width=2.4)
    f.dot(420, 200, "mem", 4)
    f.text(712, 200, "out 1.8 V", 14, "t-mem", anchor="start", weight=700)
    # 分压
    f.line(420, 200, 420, 206, role="mem", width=2)
    res(f, 420, 200, 244, "", role="io")
    res(f, 420, 244, bot, "", role="io")
    f.text(436, 222, "r1", 12, "t-io", anchor="start", mono=True, weight=700)
    f.text(436, 266, "r2", 12, "t-io", anchor="start", mono=True, weight=700)
    f.dot(420, 244, "hot")
    f.wire((420, 244), "h", 160, "v", a["p"][1], "h", 210, role="hot")
    f.text(290, 258, "fb：输出的三分之二，送回去比较", 12, "t-hot", weight=650)
    # 负载和电容
    cap(f, 560, 200, bot, "C")
    f.box(630, 218, 64, 50, "负载", role="comb", size=13)
    f.line(662, 200, 662, 218, role="mem", width=2)
    f.line(662, 268, 662, bot, role="io", width=2)
    f.dot(560, 200, "mem")
    f.dot(662, 200, "mem")
    f.text(454, 318, "输出低了 → fb 低 → pg 低 → 调整管开大 → 输出回升。绕一圈要时间，这点时间就是麻烦的来源", 13, "f-ink")
    return f


# ───────────────────────── 4 复位 ─────────────────────────
@fig("analog_por")
def por():
    f = Fig(860, 344)
    top, bot = 52, 268
    f.text(150, 18, "教科书：等一会儿", 14, "f-ink", weight=700)
    rail(f, 62, 252, top, "电源", "data")
    rail(f, 62, 252, bot, "地", "io")
    res(f, 100, top, 160, "R", side=-1)
    cap(f, 100, 160, bot, "C", side=-1)
    f.dot(100, 160, "gold")
    schmitt(f, 150, 143)
    f.line(100, 160, 150, 160, role="gold", width=2)
    f.wire((196, 160), "h", 246, role="ctl")
    f.text(226, 142, "rst_n", 13, "t-ctl", mono=True, weight=700)
    f.text(150, 312, "电源升得比 RC 慢，\n电容就一直跟着电源走", 12.5, "t-hot")
    f.line(284, 10, 284, 334, role="line", width=1.2)
    # 右
    f.text(566, 18, "修好的：先看电压够不够，够了才开始等", 14, "f-ink", weight=700)
    rail(f, 352, 838, top, "电源", "data")
    rail(f, 352, 838, bot, "地", "io")
    res(f, 380, top, 160)
    diode(f, 380, 160, bot, "", role="gold")
    f.text(366, 214, "尺子\n0.7 V", 12, "t-gold", anchor="end", weight=700)
    res(f, 456, top, 176)
    res(f, 456, 176, bot)
    f.text(470, 246, "按比例", 12, "t-io", anchor="start", weight=700)
    a = amp(f, 520, 160, 66, 64, plus_top=True)
    f.wire((380, 144), "h", 520, role="gold", arrow=False)
    f.dot(380, 144, "gold")
    f.wire((456, 176), "h", 520, role="io", arrow=False)
    f.dot(456, 176, "io")
    f.text(546, 112, "比较器", 12.5, "t-hot", weight=700)
    t = mos(f, "n", 650, 216, role="hot")
    f.wire(a["o"], "h", 604, "v", 216, "h", t["g"][0], role="hot", arrow=False)
    f.text(594, 196, "low", 12.5, "t-hot", anchor="end", mono=True, weight=700)
    f.line(*t["b"], 650, bot, role="io", width=2)
    f.line(*t["t"], 650, 160, role="hot", width=2)
    f.text(662, 236, "看门的", 12.5, "t-hot", anchor="start", weight=700)
    res(f, 712, top, 160, "R", side=1)
    cap(f, 742, 160, bot, "C", side=1)
    f.line(650, 160, 772, 160, role="gold", width=2)
    f.dot(712, 160, "gold")
    f.dot(742, 160, "gold")
    schmitt(f, 772, 143)
    f.wire((818, 160), "h", 852, role="ctl")
    f.text(824, 130, "rst_n", 13, "t-ctl", mono=True, weight=700)
    f.text(566, 312, "电源还低：low 是 1，电容被按在 0 上，计时没有开始。\n电源够了：low 变 0，这时才开始充电", 12.5, "f-ink")
    return f


# ───────────────────────── 5 两种振荡器 ─────────────────────────
@fig("analog_osc")
def osc():
    f = Fig(860, 338)
    f.text(214, 18, "芯片里的环：每一级都被掐着", 14, "f-ink", weight=700)
    rail(f, 60, 236, 48, "1.8 V", "data")
    rail(f, 60, 236, 282, "地", "io")
    xs = 150
    h = mos(f, "p", xs, 80, role="ctl")
    p = mos(f, "p", xs, 134)
    n = mos(f, "n", xs, 196)
    lo = mos(f, "n", xs, 250, role="ctl")
    f.line(xs, 48, *h["t"], role="data", width=2)
    f.line(*h["b"], *p["t"], role="io", width=2)
    f.line(*p["b"], *n["t"], role="io", width=2)
    f.line(*n["b"], *lo["t"], role="io", width=2)
    f.line(*lo["b"], xs, 282, role="io", width=2)
    f.wire(p["g"], "v", 196, role="io", arrow=False)
    f.wire((78, 165), "h", 120, role="io", arrow=False)
    f.text(70, 165, "a", 13, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((xs, 165), "h", 206, role="io")
    f.text(214, 165, "y", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(112, 80, "vp", 12.5, "t-ctl", anchor="end", mono=True, weight=700)
    f.text(112, 250, "vc", 12.5, "t-ctl", anchor="end", mono=True, weight=700)
    f.text(172, 80, "限制上拉的电流", 12, "t-ctl", anchor="start")
    f.text(172, 250, "限制下拉的电流", 12, "t-ctl", anchor="start")
    # 小环
    for k in range(5):
        f.gate("not", 268 + (k % 5) * 30, 150, s=0.52, role="comb")
    f.wire((416, 159), "h", 428, "v", 196, "h", 258, "v", 159, "h", 268, role="io")
    f.text(343, 134, "五级接成环", 12, "f-ink2")
    f.text(214, 316, "vc 越高，电流越大，转得越快", 12.5, "f-ink")
    f.line(452, 10, 452, 328, role="line", width=1.2)
    # 石英
    f.text(660, 18, "板上的石英：弹簧和重物", 14, "f-ink", weight=700)
    g = f.gate("not", 628, 56, s=1.2, role="comb")
    f.wire((560, 76), "h", 628, role="io", arrow=False)
    f.wire(g["o"], "h", 712, role="io", arrow=False)
    f.rect(712, 69, 30, 14, "f-io", 2, 'stroke-width="1.6"')
    f.text(727, 54, "RS", 12, "t-io", weight=700)
    f.line(742, 76, 770, 76, role="io", width=2)
    f.line(560, 76, 560, 226, role="io", width=2)
    f.line(770, 76, 770, 226, role="io", width=2)
    f.group(590, 118, 150, 88, "石英", role="seq")
    f.line(560, 146, 606, 146, role="seq", width=2)
    f.raw('<path d="M606,146 q6,-14 12,0 q6,-14 12,0 q6,-14 12,0" class="b-none s-seq" stroke-width="2"/>')
    f.text(620, 166, "质量", 12, "t-seq")
    f.line(642, 146, 660, 146, role="seq", width=2)
    f.line(660, 136, 660, 156, role="seq", width=2.4)
    f.line(667, 136, 667, 156, role="seq", width=2.4)
    f.text(663, 166, "弹性", 12, "t-seq")
    f.line(667, 146, 690, 146, role="seq", width=2)
    f.rect(690, 140, 26, 12, "f-seq", 2, 'stroke-width="1.5"')
    f.text(706, 166, "摩擦", 12, "t-seq")
    f.line(716, 146, 770, 146, role="seq", width=2)
    f.line(560, 190, 660, 190, role="io", width=1.6)
    f.line(660, 182, 660, 198, role="io", width=2.2)
    f.line(667, 182, 667, 198, role="io", width=2.2)
    f.line(667, 190, 770, 190, role="io", width=1.6)
    for x in (560, 770):
        cap(f, x, 226, 274, "18 pF", side=1 if x > 600 else -1)
        f.line(x - 16, 274, x + 16, 274, role="io", width=2.6)
        f.dot(x, 146, "ink", 3)
        f.dot(x, 190, "ink", 3)
    f.text(660, 316, "频率由石英的尺寸决定，反相器只负责补上摩擦损失的能量", 12.5, "f-ink")
    return f


# ───────────────────────── 6 锁相环 ─────────────────────────
@fig("analog_pll")
def pll():
    f = Fig(860, 268)
    a = f.box(120, 72, 126, 66, "鉴相器", "谁先到，举谁的旗", role="ctl")
    b = f.box(296, 72, 116, 66, "电荷泵", "灌 / 抽 10 µA", role="gold")
    c = f.box(462, 72, 126, 66, "滤波器", "R、C1、C2", role="mem")
    d = f.box(638, 72, 126, 66, "振荡器", "vco.spice", role="seq")
    e = f.box(416, 196, 126, 46, "除以 10", role="comb")
    f.wire((24, 90), "h", a.x, role="seq")
    f.text(24, 72, "参考 25 MHz", 12, "t-seq", anchor="start", weight=700)
    f.wire((246, 92), "h", b.x, role="ctl")
    f.wire((246, 118), "h", b.x, role="ctl")
    f.text(271, 80, "up", 12, "t-ctl", mono=True, weight=700)
    f.text(271, 130, "dn", 12, "t-ctl", mono=True, weight=700)
    f.wire(b.r, "h", c.x, role="gold")
    f.text(437, 92, "电流", 11.5, "t-gold", weight=700)
    f.wire(c.r, "h", d.x, role="mem")
    f.text(613, 92, "电压", 11.5, "t-mem", weight=700)
    f.wire(d.r, "h", 848, role="seq", width=2.4)
    f.text(806, 86, "250 MHz", 12.5, "t-seq", weight=700)
    f.wire((800, 105), "v", 219, "h", e.x2, role="seq")
    f.dot(800, 105, "seq")
    f.wire((e.x, 219), "h", 96, "v", 122, "h", a.x, role="seq")
    f.text(250, 236, "分频以后也该是 25 MHz", 12, "t-seq", weight=650)
    f.text(430, 26, "分频后的时钟来晚了 → 举 up → 往电容里灌一点电 → 振荡器快一点。来早了就反过来", 13, "f-ink")
    return f


# ───────────────────────── 7 电平转换 ─────────────────────────
@fig("analog_shift")
def shift():
    f = Fig(860, 350)
    f.text(170, 18, "直接接过去", 14, "f-ink", weight=700)
    rail(f, 96, 270, 50, "3.3 V", "data")
    rail(f, 96, 270, 268, "地", "io")
    p, n = mos(f, "p", 180, 108, role="hot"), mos(f, "n", 180, 210, role="mem")
    f.line(180, 50, *p["t"], role="data", width=2)
    f.line(*p["b"], *n["t"], role="io", width=2)
    f.line(*n["b"], 180, 268, role="io", width=2)
    f.wire(p["g"], "v", 210, role="io", arrow=False)
    f.wire((96, 159), "h", 150, role="io", arrow=False)
    f.text(88, 159, "a = 1.8 V", 13, "t-ctl", anchor="end", weight=700)
    f.wire((180, 159), "h", 244, role="io")
    f.text(252, 159, "y", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(196, 108, "栅极比电源低 1.5 V：\n关不断", 12, "t-hot", anchor="start", weight=650)
    f.text(196, 214, "导通", 12, "t-mem", anchor="start", weight=650)
    f.text(180, 316, "两只都开着，电流从 3.3 V 直通到地，\n一直流到断电", 12.5, "t-hot")
    f.line(384, 10, 384, 340, role="line", width=1.2)
    # 右：交叉耦合
    f.text(630, 18, "两只 P 管互相咬住", 14, "f-ink", weight=700)
    rail(f, 472, 800, 50, "3.3 V", "data")
    rail(f, 472, 800, 268, "地", "io")
    L, R = 560, 710
    p1, p2 = mos(f, "p", L, 98, left=False), mos(f, "p", R, 98, left=True)
    n1, n2 = mos(f, "n", L, 222), mos(f, "n", R, 222, left=False)
    for x, pp, nn in ((L, p1, n1), (R, p2, n2)):
        f.line(x, 50, *pp["t"], role="data", width=2)
        f.line(*pp["b"], *nn["t"], role="io", width=2)
        f.line(*nn["b"], x, 268, role="io", width=2)
    f.wire(p1["g"], "v", 178, "h", R, role="hot", arrow=False)
    f.wire(p2["g"], "v", 150, "h", L, role="hot", arrow=False)
    f.dot(R, 178, "hot")
    f.dot(L, 150, "hot")
    f.wire((512, 222), "h", n1["g"][0], role="ctl", arrow=False)
    f.text(504, 222, "a", 14, "t-ctl", anchor="end", mono=True, weight=700)
    f.wire((758, 222), "h", n2["g"][0], role="ctl", arrow=False)
    f.text(766, 222, "ab", 14, "t-ctl", anchor="start", mono=True, weight=700)
    f.text(L - 12, 150, "yb", 14, "f-ink", anchor="end", mono=True, weight=700)
    f.wire((R, 178), "h", 760, role="io")
    f.text(768, 178, "y", 14, "f-ink", anchor="start", mono=True, weight=700)
    f.text(635, 316, "a 变 1：左边的 N 管把 yb 拉下去，右边的 P 管于是导通，\n把 y 一直拉到 3.3 V，左边的 P 管随之关死", 12.5, "f-ink")
    return f


# ───────────────────────── 8 静电往哪走 ─────────────────────────
@fig("analog_esd")
def esd():
    f = Fig(860, 344)
    top, bot, y = 56, 280, 168
    rail(f, 300, 800, top, "vdd", "data")
    rail(f, 300, 800, bot, "地", "io")
    f.group(16, 84, 168, 150, "带电的人", role="hot")
    f.text(100, 112, "100 pF 充到 2000 V", 12, "t-hot", weight=650)
    cap(f, 44, y, 222, "", role="hot")
    f.line(28, 222, 60, 222, role="io", width=2.6)
    f.line(44, y, 80, y, role="hot", width=2)
    f.rect(80, y - 7, 44, 14, "f-hot", 2, 'stroke-width="1.6"')
    f.text(102, y + 20, "1500 Ω", 11.5, "t-hot", weight=650)
    f.line(124, y, 216, y, role="hot", width=2)
    f.rect(216, y - 17, 40, 34, "f-gold", 4, 'stroke-width="1.8"')
    f.text(236, y - 30, "引脚", 13, "t-gold", weight=700)
    f.line(256, y, 520, y, role="io", width=2)
    for x in (346,):
        diode(f, x, y, top, "", role="seq", down=False, w=1.25)
        diode(f, x, bot, y, "", role="seq", down=False, w=1.25)
        f.dot(x, y, "ink")
    f.text(366, 112, "上面的二极管", 12.5, "t-seq", anchor="start", weight=700)
    f.text(366, 224, "下面的二极管", 12.5, "t-seq", anchor="start", weight=700)
    # 被保护的门
    f.gate("not", 520, y - 17, s=1.0, role="comb")
    f.text(543, y + 38, "要保护的栅氧\n几到十几纳米厚", 12, "t-comb", weight=650)
    # 钳位
    t = mos(f, "n", 752, y, role="mem")
    f.line(752, top, *t["t"], role="mem", width=3)
    f.line(*t["b"], 752, bot, role="mem", width=3)
    f.text(766, y, "钳位管\n4 毫米宽", 12.5, "t-mem", anchor="start", weight=700)
    f.box(680, y - 14, 42, 28, "RC", role="mem", size=12)
    # 电流的路
    f.wire((196, y - 12), "h", 322, "v", top + 14, "h", 734, "v", bot - 14, "h", 380, role="hot", width=3.2, dash=False)
    f.text(560, 92, "正的一下：引脚 → 上面的二极管 → vdd → 钳位管 → 地", 12.5, "t-hot", weight=650)
    f.text(430, 322, "负的一下更短：地 → 下面的二极管 → 引脚。无论哪种，安培级的电流都不经过里面的门", 13, "f-ink")
    return f
