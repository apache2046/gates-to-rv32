"""附录《可综合写法速查》的手绘图。"""
from figlib import Fig
from reg import fig


@fig("cheat_rtl_three")
def three():
    """hs_reg / skid / fifo：同样的端口，各自隔断哪条路径、存几个、多花什么。"""
    f = Fig(840, 330)
    rows = [("hs_reg", 1, "valid、data 隔断", "ready 从右一直通到左", "每拍 1 个", True),
            ("skid", 2, "valid、data 隔断", "ready 也隔断", "每拍 1 个", False),
            ("fifo", 4, "valid、data 隔断", "ready 也隔断", "每拍 1 个，还能存一阵子", False)]
    f.text(118, 20, "端口都一样：可以互换", 13, "f-ink2", weight=650)
    for i, (name, slots, fwd, back, rate, comb) in enumerate(rows):
        y = 48 + i * 94
        f.box(230, y, 200, 66, "", role="seq")
        f.text(330, y - 11, name, 14, "f-ink", weight=700, mono=True)
        w = 30 if slots <= 2 else 24
        x0 = 330 - (slots * (w + 4) - 4) / 2
        for k in range(slots):
            f.rect(x0 + k * (w + 4), y + 10, w, 24, "f-data", 4)
        if slots == 4:
            f.text(x0 + 4 * (w + 4) + 8, y + 22, "…", 14, "f-ink2")
        f.wire((120, y + 22), "h", 230, role="data", width=2)
        f.wire((430, y + 22), "h", 540, role="data", width=2)
        if comb:
            f.wire((540, y + 52), "h", 120, role="hot", width=2, dash=True)
        else:
            f.wire((540, y + 52), "h", 430, role="ctl", width=2)
            f.wire((230, y + 52), "h", 120, role="ctl", width=2)
        f.text(112, y + 22, "valid、data", 11.5, "t-data", anchor="end", weight=600)
        f.text(112, y + 52, "ready", 11.5, "t-hot" if comb else "t-ctl", anchor="end", weight=600)
        f.text(560, y + 12, fwd, 12.5, "f-ink", anchor="start")
        f.text(560, y + 32, back, 12.5, "t-hot" if comb else "f-ink", anchor="start", weight=650 if comb else None)
        f.text(560, y + 52, rate, 12, "f-ink2", anchor="start")
    return f


@fig("cheat_rtl_reset")
def reset():
    """复位怎么选：三个问题。"""
    f = Fig(840, 236)
    q1 = f.box(20, 88, 176, 60, "", role="io")
    f.text(108, 108, "复位的时候，", 13, "f-ink", weight=650)
    f.text(108, 128, "有人看这个寄存器吗", 13, "f-ink", weight=650)
    no = f.box(260, 16, 210, 58, "不写复位", "数据通路：valid 管着它", role="data", size=13.5)
    q2 = f.box(260, 118, 210, 60, "整个设计用哪种复位", "同一个设计里只用一种", role="io", size=13)
    s = f.box(560, 74, 256, 58, "同步复位：if (rst) 写在最前", "FPGA 首选，这本书全用它", role="seq", size=13)
    a = f.box(560, 160, 256, 58, "异步复位：or negedge rst_n", "先过 rst_sync；没有时钟时也要复位的地方", role="ctl", size=13)
    f.wire(q1.r, "h", 228, "v", no.cy, "h", no.x, role="data")
    f.wire(q1.r, "h", 228, "v", q2.cy, "h", q2.x, role="io")
    f.wire(q2.r, "h", 515, "v", s.cy, "h", s.x, role="seq")
    f.wire(q2.r, "h", 515, "v", a.cy, "h", a.x, role="ctl")
    f.text(228, 26, "没有", 11.5, "t-data", weight=650)
    f.text(228, 170, "有", 11.5, "t-io", weight=650)
    return f
