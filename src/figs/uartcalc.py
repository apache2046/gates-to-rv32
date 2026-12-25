"""项目 uartcalc（串口计算器）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("uc_talk")
def talk():
    """全速的时候，两根线上各在传什么。"""
    f = Fig(880, 236)
    x0, cw = 78, 36
    asks = [("12*34=", "data"), ("3-7=", "gold"), ("5/0=", "ctl"), ("9*9=", "mem")]
    says = [("408⏎", .75), ("-4⏎", .55), ("/⏎", .15), ("81⏎", .75)]         # 等号之后隔几个字节才开始答：乘 60 个周期，减 43 个，出错几个
    f.text(64, 76, "rx", 15, "f-ink", mono=True, weight=700, anchor="end")
    f.text(64, 166, "tx", 15, "f-ink", mono=True, weight=700, anchor="end")
    f.text(x0, 28, "问，一个字节紧挨一个字节", 13, "f-ink2", anchor="start")
    f.text(x0, 214, "答，上一条还没送完，下一条的问已经在路上", 13, "f-ink2", anchor="start")
    x, last = x0, 0
    for (q, role), (a, wait) in zip(asks, says):
        bs = f.cells(x, 56, [(c, role) for c in q], cw=cw, h=40, size=15)
        x = bs[-1].x2
        start = max(x + wait * cw, last)
        cs = f.cells(start, 146, [(c, role) for c in a], cw=cw, h=40, size=15)
        last = cs[-1].x2
        f.wire((x - 4, 98), "v", 122, "h", start + 8, "v", 144, role=role, width=1.8)
    return f


@fig("uc_forms")
def forms():
    f = Fig(880, 170)
    steps = [("线上的位", "一位一位", "io"), ("字节", "8 位", "data"), ("一道题", "运算、a、b", "ctl"), ("一个结果", "正负、绝对值", "comb"), ("一行字符", "一次一个", "gold"), ("线上的位", "一位一位", "io")]
    w, gap = 108, 42
    x = 12
    names = ["收", "解析", "计算", "写成字符", "发"]
    for i, (a, b, role) in enumerate(steps):
        f.box(x, 56, w, 58, a, b, role=role, size=14)
        if i < 5:
            f.wire((x + w + 1, 85), "h", x + w + gap - 1, width=2)
            f.text(x + w + gap / 2, 136, names[i], 13, "f-ink", weight=700)
            f.text(x + w + gap / 2, 156, "现成" if i in (0, 4) else "自己写", 12, "f-ink2" if i in (0, 4) else "t-hot", weight=600)
            f.line(x + w + gap / 2, 124, x + w + gap / 2, 92, role="dim", width=1, dash=True)
        x += w + gap
    f.text(440, 26, "样子换了五次，就有五件事要做", 14, "f-ink", weight=700)
    return f


@fig("uc_blocks")
def blocks():
    f = Fig(880, 318)
    f.group(8, 26, 864, 280, "uartcalc：顶层只接线", role="io")
    y1, y2, h = 62, 214, 58
    rx = f.box(36, y1, 108, h, "uart_rx", "现成的零件", role="seq", size=13.5, mono=True)
    fi = f.box(226, y1, 96, h, "fifo", "4 格 × 9 位", role="mem", size=13.5, mono=True)
    pa = f.box(404, y1, 108, h, "parse", "字符 → 题", role="ctl", size=13.5, mono=True)
    co = f.box(690, y1, 128, h, "compute", "题 → 结果", role="comb", size=13.5, mono=True)
    pr = f.box(690, y2, 128, h, "print", "结果 → 字符", role="gold", size=13.5, mono=True)
    fo = f.box(404, y2, 108, h, "fifo", "16 格 × 8 位", role="mem", size=13.5, mono=True)
    tx = f.box(36, y2, 108, h, "uart_tx", "现成的零件", role="seq", size=13.5, mono=True)
    cy = y1 + h / 2
    f.wire(rx.r, "h", fi.x, role="data", bus=True)
    f.text(185, cy - 15, "字符", 12.5, "t-data", weight=650)
    f.text(185, cy + 17, "＋坏了没有", 11.5, "t-hot", weight=600)
    f.wire(fi.r, "h", pa.x, role="data", bus=True)
    f.wire(pa.r, "h", co.x, role="ctl", bus=True)
    f.text(601, cy - 15, "job_t", 13, "t-ctl", mono=True, weight=700)
    f.text(601, cy + 17, "status  op  a  b", 11.5, "f-ink2", mono=True)
    f.wire(co.b, "v", pr.y, role="comb", bus=True)
    f.text(744, 160, "result_t", 13, "t-comb", mono=True, weight=700, anchor="end")
    f.text(744, 180, "status  neg  mag", 11.5, "f-ink2", mono=True, anchor="end")
    cy = y2 + h / 2
    f.wire(pr.l, "h", fo.x2, role="gold", bus=True)
    f.text(601, cy - 15, "字符", 12.5, "t-gold", weight=650)
    f.wire(fo.l, "h", tx.x2, role="gold", bus=True)
    f.text(275, cy - 15, "字符", 12.5, "t-gold", weight=650)
    f.text(330, 156, "每一段都是 valid / ready", 13.5, "f-ink", weight=650)
    f.text(330, 178, "谁忙谁停，前面的自己会等", 12.5, "f-ink2")
    return f


@fig("uc_parse")
def parse():
    """解析器读 12*34= 时手里记着什么。"""
    f = Fig(880, 262)
    x0, cw, rh = 168, 100, 34
    chars = ["1", "2", "*", "3", "4", "="]
    rows = [("正在读第几个数", ["一", "一", "二", "二", "二", "一"], "ctl"),
            ("正在读的数", ["1", "12", "0", "3", "34", "0"], "data"),
            ("已经有数字了", ["是", "是", "否", "是", "是", "否"], "io"),
            ("第一个数、运算", ["", "", "12  *", "12  *", "12  *", ""], "gold")]
    f.text(x0 - 14, 38, "来的字符", 13, "f-ink", weight=700, anchor="end")
    f.cells(x0, 18, [(c, "hot" if c == "=" else "data") for c in chars], cw=cw, h=40, size=17)
    for j, (name, vals, role) in enumerate(rows):
        y = 74 + j * (rh + 6)
        f.text(x0 - 14, y + rh / 2, name, 13, "f-ink", weight=600, anchor="end")
        f.cells(x0, y, [(v, role if v and v != "否" else "io") for v in vals], cw=cw, h=rh, size=13.5, mono=False)
    f.text(x0 + 5.5 * cw, 246, "交出 12 * 34，全部从头来", 12.5, "t-hot", weight=650)
    f.text(x0 + 2 * cw, 246, "格子里是收下这个字符之后的样子", 12.5, "f-ink2")
    return f


@fig("uc_print")
def print_():
    f = Fig(880, 288)
    f.text(20, 24, "第一段：32 个周期，一个周期移进来一位", 14, "f-ink", weight=700, anchor="start")
    b = f.reg(560, 46, 300, 50, "mag", "32 位，左移", role="data", size=14, mono=True)
    c = f.reg(120, 46, 300, 50, "bcd", "十个数字，每个 4 位，左移", role="gold", size=14, mono=True)
    f.wire(b.l, "h", c.x2, role="data", width=2)
    f.text(490, 58, "最高位", 12.5, "t-data", weight=650)
    f.box(178, 120, 184, 34, "不小于 5 的，先加 3", role="comb", size=12.8)
    f.wire((c.x + 30, 96), "v", 137, "h", 177, role="gold", width=1.7)
    f.wire((362, 137), "h", 390, "v", 97, role="comb", width=1.7)
    f.text(20, 184, "第二段：从最高的数字开始，看一个，左移一个", 14, "f-ink", weight=700, anchor="start")
    vals = [("0", "io")] * 7 + [("4", "gold"), ("0", "gold"), ("8", "gold")]
    bs = f.cells(120, 206, vals, cw=44, h=36, size=15)
    f.brace(bs[0].x, bs[6].x2 - 2, 248, "前面的 0：跳过", up=False, role="io")
    f.brace(bs[7].x + 2, bs[9].x2, 248, "送出去，后面跟一个换行", up=False, role="gold")
    f.text(bs[9].x2 + 18, 224, "最后一位是 0 也要送", 12.5, "t-hot", weight=650, anchor="start")
    return f
