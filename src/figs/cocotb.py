"""cocotb 一章的手绘图：谁在动、沿上的先后、FIFO 测试台、包到线的三层、怎么选。"""
from figlib import Fig
from reg import fig


@fig("cocotb_who")
def who():
    f = Fig(840, 232)
    f.text(16, 62, "Python", 14, "f-ink", anchor="start", weight=700)
    f.text(16, 158, "仿真器", 14, "f-ink", anchor="start", weight=700)
    py = [(96, 126, "写 rst、in_valid"), (366, 116, "写 in_data"), (626, 200, "读 out_data，比一比")]
    sim = [(230, 128, "算电路"), (490, 128, "算电路")]
    pb = [f.box(x, 42, w, 40, s, role="ctl", size=13.2, weight=600) for x, w, s in py]
    sb = [f.box(x, 138, w, 40, s, role="comb", size=13.2, weight=600) for x, w, s in sim]
    for k in range(2):
        f.wire((pb[k].x2 - 14, pb[k].y2), "v", 110, "h", sb[k].x + 24, "v", sb[k].y, role="ctl", width=1.9)
        f.wire((sb[k].x2 - 24, sb[k].y), "v", 110, "h", pb[k + 1].x + 14, "v", pb[k + 1].y2, role="data", width=1.9)
        f.text((sb[k].x + sb[k].x2) / 2, 100, "await 某个沿", 11.8, "t-ctl", mono=False)
        f.text(sb[k].x2 + 14, 126, "到了，醒来", 11.8, "t-data", anchor="start")
        f.line(sb[k].x, 190, sb[k].x2, 190, role="comb", width=4)
    f.text(420, 20, "Python 做事的时候，仿真时间一直停着", 12.5, "f-ink2")
    f.text(420, 214, "只有画了粗线的两段里，仿真时间才往前走", 12.5, "f-ink2")
    return f


@fig("cocotb_edge")
def edge():
    f = Fig(840, 226)
    f.brace(20, 820, 40, "时钟上升沿到来的这一刻：时间没有往前走，只是先后有别", role="io", size=12.5)
    cols = [(20, "① 沿到了", "always_ff 和 Python 都醒来，\n读到的全是旧值", "ctl", "0", "旧的"),
            (300, "② 新值放上去", "寄存器换成新值，\nPython 刚写的也在这时生效", "comb", "1", "新的"),
            (580, "③ 都稳定了", "await ReadOnly()\n等的就是这里", "data", "1", "新的")]
    for x, title, sub, role, q, d in cols:
        b = f.box(x, 52, 240, 86, "", role=role, rx=10)
        f.text(b.cx, 70, title, 14, "f-ink", weight=700)
        f.text(b.cx, 104, sub, 12.3, "f-ink2")
        f.text(b.cx - 8, 164, "out_valid 读到", 12, "f-ink2", anchor="end")
        f.text(b.cx + 6, 164, q, 15, "f-ink", anchor="start", weight=700, mono=True)
        f.text(b.cx - 8, 192, "in_valid 是", 12, "f-ink2", anchor="end")
        f.text(b.cx + 6, 192, d, 12.5, "f-ink", anchor="start", weight=650)
    f.wire((260, 95), "h", 300, role="seq", width=2)
    f.wire((540, 95), "h", 580, role="seq", width=2)
    return f


@fig("cocotb_bench")
def bench():
    f = Fig(840, 306)
    g1 = f.box(12, 54, 122, 54, "traffic()", "一笔一笔地产生", role="ctl", size=13.5, mono=True)
    src = f.box(196, 54, 104, 54, "Source", "送", role="ctl", size=14, mono=True)
    dut = f.box(362, 40, 116, 82, "DUT", "fifo.sv", role="comb", size=16)
    snk = f.box(540, 54, 104, 54, "Sink", "取", role="ctl", size=14, mono=True)
    g2 = f.box(706, 54, 122, 54, "traffic()", "只用到间隔", role="ctl", size=13.5, mono=True)
    f.wire(g1.r, "h", src.x, role="ctl", width=1.9)
    f.wire(g2.l, "h", snk.x2, role="ctl", width=1.9)
    f.text(165, 66, "Queue", 11.2, "t-ctl", mono=True)
    f.text(675, 66, "Queue", 11.2, "t-ctl", mono=True)
    f.wire(src.r, "h", dut.x, role="data", bus=True)
    f.wire(dut.r, "h", snk.x, role="data", bus=True)
    mon = f.box(344, 170, 152, 48, "_monitor", "每个沿看一眼", role="data", size=13.5, mono=True)
    f.wire((331, 81), "v", 194, "h", mon.x, role="data", width=1.8, dash=True)
    f.wire((509, 81), "v", 194, "h", mon.x2, role="data", width=1.8, dash=True)
    sb = f.box(196, 250, 180, 46, "Scoreboard", "一个列表：先进先出", role="mem", size=13.5, mono=True)
    cov = f.box(464, 250, 180, 46, "Coverage", "一张表：仓 → 次数", role="gold", size=13.5, mono=True)
    f.wire((390, mon.y2), "v", 234, "h", sb.cx, "v", sb.y, role="data", width=1.8)
    f.wire((450, mon.y2), "v", 234, "h", cov.cx, "v", cov.y, role="data", width=1.8)
    f.text(420, 16, "除了中间的 DUT，全是 Python", 12.8, "f-ink", weight=600)
    return f


@fig("cocotb_layers")
def layers():
    f = Fig(840, 262)
    for y, a, b in ((34, "包", "send_packet"), (112, "字节", "Source"), (206, "周期", "线上看到的")):
        f.text(84, y, a, 14, "f-ink", weight=700, anchor="end")
        f.text(84, y + 19, b, 11.5, "f-ink2", anchor="end", mono=b[0] in "sS")
    x0, c = 116, 64
    f.box(x0, 18, c * 5, 42, "内容：41 42 43", role="gold", size=14, weight=650)
    f.text(x0 + c * 5 + 20, 39, "一次 send_packet 送出一整包", 12.3, "f-ink2", anchor="start")
    f.cells(x0, 96, ["03", "41", "42", "43", "c6"], cw=c, h=34, role="ctl", size=14)
    f.text(x0 + c / 2, 144, "长度", 11.8, "f-ink2")
    f.text(x0 + c * 2.5, 144, "内容", 11.8, "f-ink2")
    f.text(x0 + c * 4.5, 144, "校验", 11.8, "f-ink2")
    f.text(x0 + c * 5 + 20, 113, "一次送一个字节，不管它是什么意思", 12.3, "f-ink2", anchor="start")
    f.wave(x0, 174, "011011111", cell=48, h=18, role="data")
    f.wave(x0, 204, "111110011", cell=48, h=18, role="ctl")
    f.wave(x0, 234, "x==x==..=", cell=48, h=18, role="data", labels=["03", "41", "42", "43", "c6"])
    for y, s in ((183, "valid"), (213, "ready"), (243, "data")):
        f.text(x0 + 48 * 9 + 12, y, s, 12, "f-ink2", anchor="start", mono=True)
    f.text(690, 213, "哪个周期送、哪个周期停，\n上面两层都不用知道", 12.3, "f-ink2")
    return f


@fig("cocotb_choose")
def choose():
    f = Fig(840, 372)
    f.box(20, 8, 800, 34, "先开着静态检查：编译的时候顺带就做了，不用写任何东西", role="io", size=13, weight=600)
    rows = [("情形多，状态少？", "仲裁、协议、控制逻辑", "形式验证", "不用想输入，给出最短的反例", "mem"),
            ("标准答案用 Python 更好算？", "或者要读文件、拼网络包、处理图像", "cocotb", "现成的库都能用，改完马上跑", "comb"),
            ("要和别人的零件接在一起？", "公司里都在用，或者要用买来的 VIP", "UVM", "接法是标准的，换了人也看得懂", "gold"),
            ("零件要在好几个测试之间换？", "又想留在 SystemVerilog 里", "分层的 class", "换数据、换策略，别的不动", "ctl")]
    prev = None
    for k, (q, sub, name, why, role) in enumerate(rows):
        y = 58 + k * 64
        a = f.box(20, y, 330, 48, q, sub, role="io", size=13.5)
        b = f.box(470, y, 350, 48, name, why, role=role, size=14.5)
        f.wire(a.r, "h", b.x, role=role, width=2)
        f.text(410, y + 14, "是", 12.5, f"t-{role}", weight=700)
        if prev:
            f.wire(prev.b, "v", a.y, role="seq", width=1.7)
        prev = a
    last = f.box(20, 58 + 4 * 64, 330, 46, "普通的 module 测试台", "代码最少，跑得最快", role="data", size=14)
    f.wire(prev.b, "v", last.y, role="seq", width=1.7)
    f.text(585, 58 + 4 * 64 + 23, "竖着的箭头是“不是”。可以同时选几样：它们查的东西不一样", 12.5, "f-ink2")
    return f
