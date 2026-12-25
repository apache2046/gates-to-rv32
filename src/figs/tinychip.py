"""“一颗自己的小芯片”的手绘图。"""
from figlib import Fig
from reg import fig


@fig("tinychip_tile")
def tile():
    f = Fig(860, 316)
    x, y, w, h = 250, 64, 360, 190
    f.rect(x, y, w, h, "f-paper s-ink", 6, 'stroke-width="2"')
    f.text(x + w / 2, y + 82, "你的设计", 19, "f-ink", weight=700)
    f.text(x + w / 2, y + 108, "161 × 112 µm，一两千个标准单元", 13, "f-ink2")
    f.text(x + w / 2, y + 132, "顶层模块 tt_um_…", 12, "f-dim", mono=True)
    for k in range(26):                                     # 引脚都在上边
        f.raw(f'<rect x="{x + 22 + k * 12.4:g}" y="{y - 6:g}" width="6" height="12" class="b-gold"/>')
    f.text(x + w / 2, y - 24, "引脚全在上边，位置是规定死的", 12.5, "t-gold", weight=600)
    for k, (n, s, role) in enumerate((("clk", "一个时钟，最快 66 MHz 左右", "seq"), ("rst_n", "复位，低有效", "seq"), ("ena", "选中这一格时是 1", "io"), ("ui_in[7:0]", "8 个输入", "comb"), ("uio_in[7:0]", "双向引脚的输入", "ctl"))):
        yy = y + 20 + k * 38
        f.text(x - 60, yy - 7, n, 13, "f-ink", anchor="end", mono=True, weight=600)
        f.text(x - 60, yy + 10, s, 11.5, "f-ink2", anchor="end")
        f.wire((x - 50, yy), "h", x - 3, role=role, width=2)
    for k, (n, s, role) in enumerate((("uo_out[7:0]", "8 个输出", "comb"), ("uio_out[7:0]", "双向引脚的输出", "ctl"), ("uio_oe[7:0]", "每一位 1 = 往外送", "ctl"))):
        yy = y + 38 + k * 56
        f.wire((x + w + 2, yy), "h", x + w + 48, role=role, width=2)
        f.text(x + w + 58, yy - 7, n, 13, "f-ink", anchor="start", mono=True, weight=600)
        f.text(x + w + 58, yy + 10, s, 11.5, "f-ink2", anchor="start")
    f.text(430, 288, "这里没有：块 RAM、PLL、flash、现成的乘法器。要什么，都从标准单元里搭", 13, "t-hot", weight=600)
    return f


@fig("tinychip_steps")
def steps():
    f = Fig(860, 208)
    items = [("① 需求", "一页纸，每条能检查", "make new", "io"), ("② 测试", "照需求写，先全都不过", "make test", "ctl"), ("③ RTL", "一条一条变成通过", "make mutate", "comb"),
             ("④ 版图", "八关全过", "make harden", "mem"), ("⑤ 门级", "同一份测试再过一遍", "make gates", "data"), ("⑥ 交卷", "十条全打勾", "make accept", "gold")]
    w, gap = 124, 20
    for k, (name, sub, cmd, role) in enumerate(items):
        x = 8 + k * (w + gap)
        f.box(x, 24, w, 96, "", role=role, rx=10)
        f.text(x + w / 2, 47, name, 14.5, "f-ink", weight=700)
        f.text(x + w / 2, 74, sub, 11.3, "f-ink2")
        f.text(x + w / 2, 102, cmd, 11.5, "f-ink", mono=True, weight=600)
        if k < 5:
            f.wire((x + w + 2, 72), "h", x + w + gap - 2, width=2)
    x3 = 8 + 3 * (w + gap) + w / 2
    f.wire((x3, 122), "v", 162, "h", 8 + 2 * (w + gap) + w / 2, "v", 124, role="hot", dash=True, width=1.8)
    f.text(x3 + 12, 154, "放不下、时序不过、DRC 有错：回去改 RTL。", 12.5, "t-hot", anchor="start", weight=600)
    f.text(x3 + 12, 174, "测试已经在那里等着，改坏了马上知道", 12.5, "t-hot", anchor="start", weight=600)
    return f


@fig("tinychip_blocks")
def blocks():
    f = Fig(860, 296)
    v = f.box(16, 34, 132, 64, "vga", "数到第几行第几点", role="seq")
    b = f.box(16, 168, 132, 64, "bounce × 2", "招牌的横竖位置", role="seq")
    d = f.box(238, 104, 128, 58, "相减", "离招牌左上角多远", role="comb")
    r = f.box(430, 104, 112, 58, "logo", "24 × 7 的点阵", role="mem")
    bg = f.box(430, 20, 112, 50, "背景", "四种花纹", role="comb")
    c = f.box(430, 200, 112, 50, "color", "撞一次加一", role="seq")
    m = f.box(612, 92, 96, 82, "选一个", "画面外是黑的", role="comb")
    o = f.reg(756, 100, 78, 62, "输出", "同时换")
    f.wire(v.r, "h", 200, "v", 122, "h", 236, role="data", width=2)
    f.wire((148, 52), "h", 428, role="data", width=2)
    f.text(292, 42, "x、y", 12.5, "t-data", weight=600)
    f.wire(b.r, "h", 200, "v", 146, "h", 236, role="data", width=2)
    f.text(208, 190, "px、py", 12.5, "t-data", anchor="start", weight=600)
    f.wire(d.r, "h", 428, role="data", width=2)
    f.text(398, 122, "行、列", 11.5, "t-data", weight=600)
    f.wire(r.r, "h", 610, role="ctl", width=2)
    f.text(578, 122, "点？", 11.5, "t-ctl", weight=600)
    f.wire(bg.r, "h", 660, "v", 90, role="data", width=2)
    f.wire(c.r, "h", 660, "v", 176, role="data", width=2)
    f.wire((708, 132), "h", 754, role="data", width=2)
    f.wire((148, 224), "h", 428, role="ctl", dash=True, width=1.8)
    f.text(320, 240, "撞到边了", 12, "t-ctl", weight=600)
    f.text(430, 282, "没有一处存着整幅画：每个像素都是到了那个周期现算的", 13, "f-ink", weight=600)
    return f


@fig("tinychip_test")
def test():
    f = Fig(860, 226)
    a = f.box(16, 30, 150, 58, "招牌（RTL 或网表）", "一个周期一个像素", role="comb", size=13)
    t = f.box(232, 30, 150, 58, "tb.v", "把每个周期的引脚记下来", role="io", size=14)
    p = f.box(448, 30, 150, 58, "frame.hex", "42 万个周期", role="data", size=14)
    q = f.box(16, 138, 150, 58, "需求表", "位置、颜色、背景", role="io", size=13)
    m = f.box(232, 138, 366, 58, "test.py 里的模型：照需求表自己画一幅", "不看 RTL 怎么写", role="ctl", size=13)
    e = f.box(676, 84, 160, 58, "逐个像素比", "一个也不许差", role="gold", size=14)
    f.wire(a.r, "h", t.x - 2)
    f.wire(t.r, "h", p.x - 2)
    f.wire(q.r, "h", m.x - 2)
    f.wire(p.r, "h", 756, "v", 82, role="data", width=2)
    f.wire(m.r, "h", 756, "v", 144, role="ctl", width=2)
    return f
