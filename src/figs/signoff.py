"""“签核与开源流片”的手绘图。"""
from figlib import Fig
from reg import fig


@fig("signoff_gates")
def gates():
    f = Fig(860, 372)
    items = [("DRC", "工厂做得出来吗", "线太细、靠得太近", "ctl"), ("LVS", "做出来的是这个电路吗", "一根线断了", "ctl"), ("天线", "制造途中会不会先坏掉", "长线挂着一个栅极", "ctl"), ("密度", "每一层铺得匀不匀", "一整块金属", "ctl"),
             ("多 corner 时序", "每条路都来得及吗", "最慢的 corner 差一点", "seq"), ("压降", "远处的单元吃得饱吗", "电源条太少", "seq"), ("等价性", "逻辑还是原来那份吗", "换错一个门", "comb"), ("门级仿真", "真的跑得动程序吗", "时钟太快", "comb")]
    w, h, gx, gy = 196, 116, 20, 34
    for k, (name, q, bad, role) in enumerate(items):
        x, y = 8 + (k % 4) * (w + gx), 46 + (k // 4) * (h + gy)
        f.box(x, y, w, h, "", role=role, rx=11)
        f.text(x + w / 2, y + 24, name, 16, "f-ink", weight=700)
        f.text(x + w / 2, y + 52, q, 13, "f-ink", weight=600)
        f.text(x + w / 2, y + 80, "这一章弄坏它的办法", 11, "f-dim")
        f.text(x + w / 2, y + 98, bad, 12, "t-hot", weight=600)
    f.text(8, 22, "看版图本身", 14, "t-ctl", anchor="start", weight=700)
    f.text(8 + 2 * (w + gx), 22, "八关全过，才能把 GDS 交出去", 13, "f-ink2", anchor="start")
    f.text(8 + (w * 2 + gx) / 2, 344, "看电压和时间", 14, "t-seq", weight=700)
    f.text(8 + 2 * (w + gx) + (w * 2 + gx) / 2, 344, "看逻辑", 14, "t-comb", weight=700)
    return f


@fig("signoff_rules")
def rules():
    f = Fig(860, 236)
    w = 204

    def head(k, name, sub):
        x = 8 + k * (w + 9)
        f.rect(x, 8, w, 220, "f-paper s-io", 9, 'stroke-width="1"')
        f.text(x + w / 2, 30, name, 14, "f-ink", weight=700)
        f.text(x + w / 2, 208, sub, 12, "f-ink2")
        return x

    def metal(x, y, ww, hh, cls="f-data"):
        f.raw(f'<rect x="{x:g}" y="{y:g}" width="{ww:g}" height="{hh:g}" class="{cls}" stroke-width="1.4"/>')

    def dim(xa, xb, y, s):
        f.raw(f'<path d="M{xa:g},{y - 5:g} v10 M{xb:g},{y - 5:g} v10 M{xa:g},{y:g} H{xb:g}" class="b-none s-hot" stroke-width="1.6"/>')
        f.text((xa + xb) / 2, y + 16, s, 12, "t-hot", weight=700)
    x = head(0, "最细能多细", "太细，印出来会断")
    metal(x + 84, 56, 36, 92)
    dim(x + 84, x + 120, 166, "0.14 µm")
    x = head(1, "最近能多近", "太近，印出来会连上")
    metal(x + 44, 56, 40, 92)
    metal(x + 120, 56, 40, 92)
    dim(x + 84, x + 120, 166, "0.14 µm")
    x = head(2, "最小能多小", "太小的一块会掉下来")
    metal(x + 72, 76, 60, 60)
    f.text(x + 102, 166, "0.083 µm²", 12, "t-hot", weight=700)
    x = head(3, "包住通孔", "没对准一点也还接得上")
    metal(x + 54, 58, 96, 88)
    f.raw(f'<rect x="{x + 82:g}" y="82" width="40" height="40" class="f-ink" fill-opacity=".75" stroke-width="1"/>')
    dim(x + 122, x + 150, 166, "0.055 µm")
    return f


@fig("signoff_lvs")
def lvs():
    f = Fig(840, 266)
    a = f.box(14, 30, 150, 54, "版图 .gds", "只有图形", role="ctl")
    b = f.box(224, 30, 170, 54, "认出器件和连线", "多晶硅压过扩散区 = 晶体管", role="io", size=13)
    c = f.box(454, 30, 150, 54, "网表 甲", "从版图里认出来的", role="ctl")
    d = f.box(14, 176, 150, 54, "最后的网表 .v", "流程自己写的", role="comb")
    e = f.box(224, 176, 170, 54, "把单元换成晶体管", "工艺库的 .spice", role="io", size=13)
    g = f.box(454, 176, 150, 54, "网表 乙", "本来想要的", role="comb")
    f.wire(a.r, "h", b.x - 2)
    f.wire(b.r, "h", c.x - 2)
    f.wire(d.r, "h", e.x - 2)
    f.wire(e.r, "h", g.x - 2)
    m = f.box(668, 96, 158, 68, "是同一张图吗", "器件一一对上，连法相同", role="gold", size=14)
    f.wire(c.r, "h", 747, "v", 94, role="ctl")
    f.wire(g.r, "h", 747, "v", 166, role="comb")
    f.text(430, 118, "名字可以不一样，只看连接关系", 12.5, "f-ink2")
    f.text(430, 140, "少一个器件、多一根线、两根线连在一起，都会对不上", 12.5, "f-ink2")
    return f


@fig("signoff_antenna")
def antenna():
    f = Fig(860, 330)
    w, step = 262, 288

    def base(x, title, sub):
        f.rect(x, 8, w, 306, "f-paper s-io", 9, 'stroke-width="1"')
        f.text(x + w / 2, 30, title, 14, "f-ink", weight=700)
        f.text(x + w / 2, 292, sub, 12, "f-ink2")
        f.raw(f'<rect x="{x + 12:g}" y="226" width="{w - 24:g}" height="42" rx="3" class="f-io" stroke-width="1"/>')
        f.raw(f'<rect x="{x + 28:g}" y="226" width="58" height="12" class="f-mem" stroke-width="1"/>')
        f.text(x + 57, 254, "发送端", 11.5, "f-ink2")
        f.raw(f'<rect x="{x + 190:g}" y="215" width="26" height="9" class="f-hot" stroke-width="1.2"/>')
        f.text(x + 203, 254, "栅极", 11.5, "f-ink2")

    def bar(x0, x1, y, role, h=14):
        f.raw(f'<rect x="{x0:g}" y="{y:g}" width="{x1 - x0:g}" height="{h}" class="f-{role}" stroke-width="1.2"/>')

    def post(x, y0, y1):
        f.raw(f'<rect x="{x:g}" y="{y0:g}" width="8" height="{y1 - y0:g}" class="b-ink" opacity=".7"/>')

    x = 8
    base(x, "① 第 1、2 层做好了", "长线只接着栅极，电荷没有地方去")
    bar(x + 66, x + 246, 150, "ctl")
    post(x + 200, 164, 215)
    post(x + 53, 188, 226)
    bar(x + 34, x + 66, 176, "data", 12)
    for k in range(8):
        f.text(x + 80 + k * 21, 139, "＋", 12, "t-hot", weight=700)
    f.text(x + w / 2, 72, "刻蚀时，等离子体给金属充电", 12.5, "t-hot", weight=600)
    for k in range(5):
        f.wire((x + 84 + k * 34, 92), "v", 124, role="hot", width=1.4)
    x = 8 + step
    base(x, "② 办法一：换层跳一下", "长的那段到第 3 层做好时才接上栅极")
    bar(x + 66, x + 170, 150, "ctl")
    bar(x + 190, x + 218, 150, "ctl")
    post(x + 200, 164, 215)
    post(x + 53, 188, 226)
    bar(x + 34, x + 66, 176, "data", 12)
    post(x + 154, 116, 150)
    post(x + 200, 116, 150)
    bar(x + 146, x + 216, 102, "mem")
    f.text(x + w / 2, 72, "靠近栅极处断开，从上一层跨过去", 12.5, "t-mem", weight=600)
    x = 8 + 2 * step
    base(x, "③ 办法二：加一个二极管", "电荷从二极管漏进衬底，栅极没事")
    bar(x + 66, x + 246, 150, "ctl")
    post(x + 200, 164, 215)
    post(x + 53, 188, 226)
    bar(x + 34, x + 66, 176, "data", 12)
    post(x + 146, 164, 226)
    f.raw(f'<rect x="{x + 130:g}" y="226" width="40" height="12" class="f-gold" stroke-width="1.2"/>')
    f.text(x + 150, 254, "二极管", 11.5, "t-gold", weight=700)
    f.text(x + w / 2, 72, "紧挨着栅极放一个专门的单元", 12.5, "t-gold", weight=600)
    return f


@fig("signoff_ir")
def ir():
    f = Fig(840, 220)
    y = 62
    f.box(14, y - 24, 86, 48, "电源引脚", "1.8 V", role="gold", size=13)
    x = 100
    for k in range(6):
        f.line(x, y, x + 24, y, width=2)
        f.raw(f'<path d="M{x + 24:g},{y:g} l5,-8 l9,16 l9,-16 l9,16 l9,-16 l9,16 l5,-8" class="b-none s-ink" stroke-width="1.8" stroke-linejoin="round"/>')
        f.line(x + 79, y, x + 104, y, width=2)
        f.wire((x + 104, y), "v", y + 44, role="hot", width=1.6)
        f.box(x + 82, y + 46, 44, 26, "单元", role="comb", size=11.5, rx=4)
        x += 104
    f.text(400, 22, "电源条自己也有电阻：每经过一段，电压就掉一点", 13, "f-ink", weight=600)
    pts = [(100, 0), (204, 14), (308, 25), (412, 33), (516, 39), (620, 43), (724, 45)]
    f.raw('<path d="M' + " L".join(f"{a:g},{152 + b:g}" for a, b in pts) + '" class="f-wire s-hot" style="stroke-width:2.4"/>')
    f.line(100, 152, 724, 152, width=1, dash=True)
    f.text(94, 152, "1.8 V", 11.5, "f-ink2", anchor="end")
    f.text(734, 176, "离得最远的\n单元吃得最少", 12, "t-hot", anchor="start", weight=600)
    return f


@fig("signoff_por")
def por():
    """上电的那一刻：FPGA 和芯片的差别，以及复位怎样进来。"""
    f = Fig(860, 226)
    f.text(20, 24, "上电的那一刻", 14, "f-ink", anchor="start", weight=700)
    f.text(40, 58, "FPGA", 13, "f-ink", anchor="start", weight=700)
    f.cells(110, 44, [("0", "mem")] * 4, cw=30, h=28)
    f.text(250, 58, "位流里带着初值：cnt = 0，数到 15 才放开复位", 12.5, "f-ink2", anchor="start")
    f.text(40, 104, "芯片", 13, "f-ink", anchor="start", weight=700)
    f.cells(110, 90, [("?", "hot")] * 4, cw=30, h=28)
    f.text(250, 104, "每个触发器停在 0 或 1，由运气决定。碰巧是 15，就一个周期的复位都没有", 12.5, "t-hot", anchor="start", weight=600)
    f.text(20, 158, "芯片上的复位", 14, "f-ink", anchor="start", weight=700)
    p = f.box(130, 138, 92, 40, "复位引脚", role="gold", size=13)
    s = f.box(286, 138, 128, 40, "复位同步器", role="seq", size=13)
    r = f.box(478, 138, 190, 40, "所有需要复位的触发器", role="comb", size=13)
    f.wire(p.r, "h", s.x - 2)
    f.wire(s.r, "h", r.x - 2)
    f.text(430, 202, "电源稳定、时钟在跑以后，外面的电路才放开这个引脚", 12.5, "f-ink2")
    return f


@fig("signoff_bringup")
def bringup():
    f = Fig(860, 208)
    steps = [("① 看", "外观、方向、\n短路没有", "io"), ("② 通电", "限流的电源，\n看电流正不正常", "gold"), ("③ 时钟、复位", "示波器看引脚，\n复位放得开吗", "seq"), ("④ 第一个信号", "一个灯、一个字符，\n最简单的那条路", "comb"),
             ("⑤ 逐项测", "照验证计划，\n和仿真比", "mem"), ("⑥ 找边界", "电压、温度、频率，\n画出能工作的范围", "data")]
    w, gap = 124, 20
    for k, (name, sub, role) in enumerate(steps):
        x = 8 + k * (w + gap)
        f.box(x, 44, w, 96, "", role=role, rx=10)
        f.text(x + w / 2, 66, name, 14, "f-ink", weight=700)
        f.text(x + w / 2, 106, sub, 11.5, "f-ink2")
        if k < 5:
            f.wire((x + w + 2, 92), "h", x + w + gap - 2, width=2)
    f.text(430, 20, "芯片寄到手里以后：一次只多信一样东西", 14, "f-ink", weight=700)
    f.text(430, 172, "哪一步不对就停在哪一步。先怀疑板子、接线和自己的脚本，再怀疑芯片", 12.5, "t-hot", weight=600)
    return f
