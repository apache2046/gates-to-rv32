"""第 20 章的手绘图：两级同步器、异步 FIFO 的结构、复位同步器。"""
from figlib import Fig
from reg import fig


@fig("c20_sync2")
def sync2():
    f = Fig(800, 262)
    f.group(24, 34, 196, 160, "clk_a 域", role="comb")
    f.group(348, 34, 428, 160, "clk_b 域", role="seq")
    src = f.reg(76, 84, 96, 60, "源触发器", role="comb", size=13)
    m = f.reg(384, 84, 92, 60, "m", "第一级", role="hot", mono=True)
    q = f.reg(540, 84, 92, 60, "q", "第二级", role="seq", mono=True)
    use = f.box(684, 90, 72, 48, "逻辑", role="io", size=13)
    f.wire(src.r, "h", m.x, role="data")
    f.wire(m.r, "h", q.x, role="data")
    f.wire(q.r, "h", use.x, role="data")
    # 时钟
    f.pill(src.cx, 170, "clk_a", role="comb", mono=True)
    f.wire((m.cx, 170), "v", m.y2 + 2, role="seq", width=1.3)
    f.wire((q.cx, 170), "v", q.y2 + 2, role="seq", width=1.3)
    f.line(m.cx, 170, q.cx, 170, role="seq", width=1.3)
    f.pill((m.cx + q.cx) / 2, 170, "clk_b", role="seq", mono=True)
    # 说明
    mid = (220 + 348) / 2
    f.text(mid, 98, "直接相连", 11.5, "t-data", weight=650)
    f.text(mid, 132, "中间不放门", 11.5, "t-data", weight=650)
    f.text((m.x2 + q.x) / 2, 98, "只接", 11, "t-data", weight=650)
    f.text((m.x2 + q.x) / 2, 132, "这一只", 11, "t-data", weight=650)
    f.text(m.cx, 60, "可能进入亚稳态", 11.5, "t-hot", weight=650)
    f.text(q.cx, 60, "稳定的 0 或 1", 11.5, "t-seq", weight=650)
    f.brace(m.cx, q.cx, 208, "两个沿之间隔一整个周期：留给第一级安定下来的时间", up=False, role="hot")
    return f


@fig("c20_afifo")
def afifo():
    f = Fig(800, 366)
    f.group(22, 26, 300, 300, "wclk 域（写入端）", role="comb")
    f.group(478, 26, 300, 300, "rclk 域（读出端）", role="seq", pos="tr")
    mem = f.box(346, 46, 108, 70, "存储", "mem", role="mem")
    wp = f.box(92, 134, 150, 50, "写指针", "二进制 wbin + Gray 码", role="comb", size=13)
    rp = f.box(558, 134, 150, 50, "读指针", "二进制 rbin + Gray 码", role="seq", size=13)
    full = f.box(52, 262, 112, 42, "满？", role="ctl", size=13)
    empty = f.box(636, 262, 112, 42, "空？", role="ctl", size=13)
    sw = f.reg(200, 262, 96, 42, "同步器", role="hot", size=12.5)      # 读指针 → 写入端
    sr = f.reg(504, 198, 96, 42, "同步器", role="hot", size=12.5)      # 写指针 → 读出端
    # 数据
    f.wire((40, 66), "h", mem.x, role="data", bus=True)
    f.text(96, 54, "in_data", 11.5, "f-ink", mono=True)
    f.wire((mem.x2, 66), "h", 762, role="data", bus=True)
    f.text(704, 54, "out_data", 11.5, "f-ink", mono=True)
    # 地址
    f.wire((wp.cx + 40, wp.y), "v", 98, "h", mem.x, role="comb")
    f.text(280, 108, "写地址", 11, "t-comb")
    f.wire((rp.cx - 40, rp.y), "v", 98, "h", mem.x2, role="seq")
    f.text(520, 108, "读地址", 11, "t-seq")
    # 写指针的 Gray 码 → 读出端
    f.wire((wp.x2, wp.cy + 10), "h", 380, "v", sr.cy, "h", sr.x, role="hot")
    f.text(410, sr.cy - 12, "wgray", 11, "t-hot", mono=True, weight=650)
    f.wire(sr.r, "h", empty.cx - 20, "v", empty.y, role="hot")
    f.wire((rp.cx + 40, rp.y2), "v", empty.y, role="seq")
    # 读指针的 Gray 码 → 写入端
    f.wire((rp.x, rp.cy + 10), "h", 430, "v", sw.cy, "h", sw.x2, role="hot")
    f.text(392, sw.cy - 12, "rgray", 11, "t-hot", mono=True, weight=650)
    f.wire(sw.l, "h", full.x2, role="hot")
    f.wire((wp.cx - 40, wp.y2), "v", full.y, role="comb")
    f.text(400, 350, "过桥的只有两个指针的 Gray 码（红色）。数据留在存储里不动，等对面的指针指到它", 11.5, "f-ink2")
    return f


@fig("c20_rstsync")
def rstsync():
    f = Fig(800, 250)
    one = f.pill(84, 118, "1", role="io", mono=True)
    m = f.reg(150, 88, 92, 60, "m", role="seq", mono=True)
    r = f.reg(310, 88, 92, 60, "rst_n", role="seq", mono=True, size=13)
    f.wire((one.x2, 118), "h", m.x, role="data")
    f.wire(m.r, "h", r.x, role="data")
    # 异步复位：从上面接到两只触发器的复位端（小圆圈表示低有效）
    f.text(40, 40, "arst_n", 12, "t-hot", mono=True, weight=650)
    f.wire((72, 40), "h", r.cx, "v", r.y - 8, role="hot", arrow=False)
    f.wire((m.cx, 40), "v", m.y - 8, role="hot", arrow=False)
    f.dot(m.cx, 40, role="hot")
    for b in (m, r):
        f.raw(f'<circle cx="{b.cx:g}" cy="{b.y - 4:g}" r="4" class="b-paper s-hot" stroke-width="1.5"/>')
    f.wire((m.cx, 176), "v", m.y2 + 2, role="seq", width=1.3)
    f.wire((r.cx, 176), "v", r.y2 + 2, role="seq", width=1.3)
    f.line(m.cx, 176, r.cx, 176, role="seq", width=1.3)
    f.pill((m.cx + r.cx) / 2, 176, "clk", role="seq", mono=True)
    # 输出给整个时钟域
    f.group(520, 58, 250, 120, "clk 域里所有的触发器", role="seq")
    for k in range(3):
        b = f.reg(548 + k * 74, 96, 54, 46, "", role="seq")
        f.raw(f'<circle cx="{b.cx:g}" cy="{b.y - 4:g}" r="4" class="b-paper s-hot" stroke-width="1.5"/>')
        f.wire((b.cx, 76), "v", b.y - 8, role="hot", arrow=False)
    f.wire(r.r, "h", 470, "v", 76, "h", 548 + 2 * 74 + 27, role="hot", arrow=False)
    f.text(470, 132, "rst_n", 11.5, "t-hot", mono=True, weight=650)
    f.text(400, 212, "拉低：两只触发器立刻清零，不等时钟", 11.5, "f-ink2")
    f.text(400, 232, "松开：常数 1 要走两个时钟沿才到 rst_n，所以 rst_n 总是紧跟着时钟沿松开", 11.5, "f-ink2")
    return f
