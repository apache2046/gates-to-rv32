"""附录《验证写法速查》的手绘图。"""
from figlib import Fig
from reg import fig


@fig("cheat_verif_bench")
def bench():
    """一个自检测试台里有哪几样东西。"""
    f = Fig(840, 270)
    f.group(14, 14, 812, 242, "测试台 tb_counter", role="io", size=12.5)
    clk = f.box(40, 52, 130, 50, "时钟与复位", role="seq", size=13.5)
    sti = f.box(40, 158, 130, 54, "激励", "下降沿改输入", role="data", size=13.5)
    dut = f.box(262, 100, 150, 74, "DUT", "被测电路", role="comb", size=15)
    ref = f.box(262, 196, 150, 46, "参考模型", role="comb", size=13.5, dash=True)
    chk = f.box(504, 112, 140, 64, "核对", "沿后 1 ns，用 !==", role="ctl", size=13.5)
    out = f.box(704, 112, 104, 64, "结论", "PASS / FAIL", role="gold", size=13.5)
    tmo = f.box(504, 42, 140, 42, "超时", role="hot", size=13.5)
    f.wire(clk.r, "h", 216, "v", dut.y + 20, "h", dut.x, role="seq")
    f.wire(sti.r, "h", 216, "v", dut.y + 54, "h", dut.x, role="data")
    f.wire((216, sti.cy), "v", ref.cy, "h", ref.x, role="data")
    f.wire(dut.r, "h", 458, "v", chk.y + 20, "h", chk.x, role="comb")
    f.wire(ref.r, "h", 458, "v", chk.y + 46, "h", chk.x, role="comb", dash=True)
    f.wire(chk.r, "h", out.x, role="ctl")
    f.wire(tmo.r, "h", out.cx, "v", out.y, role="hot")
    return f


@fig("cheat_verif_fork")
def fork():
    """fork 的五种收法：两件事各自到什么时候，后面那一句几时执行。数字和正文那张实测的表相同。"""
    f = Fig(840, 330)
    x0, px = 300, 13.5                                                 # 0 ns 的位置，每 ns 几个像素
    rows = [("fork … join", 10, 30, 30, False), ("fork … join_any", 10, 30, 10, False), ("join_any，再 disable fork", 10, 10, 10, True),
            ("fork … join_none", 10, 30, 0, False), ("join_none，再 wait fork", 10, 30, 30, False)]
    for t in (0, 10, 20, 30):
        x = x0 + t * px
        f.line(x, 34, x, 312, cls="s-line", width=1)
        f.text(x, 22, f"{t} ns", 11.5, "f-ink2")
    for i, (name, a, b, go, cut) in enumerate(rows):
        y = 48 + i * 54
        f.text(x0 - 22, y + 17, name, 12.5, "f-ink", anchor="end", mono=False, weight=600)
        f.rect(x0, y, a * px, 14, "f-data", 3)
        f.rect(x0, y + 19, b * px, 14, "f-comb", 3)
        f.text(x0 + 10, y + 7, "A", 11, "f-ink", weight=700)
        f.text(x0 + 10, y + 26, "B", 11, "f-ink", weight=700)
        if cut:
            f.text(x0 + b * px + 12, y + 26, "停掉", 11.5, "t-hot", anchor="start", weight=650)
        gx = x0 + go * px
        f.line(gx, y - 5, gx, y + 38, role="hot", width=2.4)
        side = 30 * px + x0 + 14
        f.text(side, y + 17, f"{go} ns 往下走", 12, "t-hot", anchor="start", weight=650)
    return f


@fig("cheat_verif_induct")
def induct():
    """归纳为什么会失败：求解器从走不到的状态出发。"""
    f = Fig(840, 220)
    f.group(16, 26, 500, 170, "从复位走得到的状态", role="mem", size=12.5)
    f.group(540, 26, 284, 170, "走不到，但是求解器不知道", role="hot", size=12.5)
    xs = [66, 146, 226, 366, 446]
    names = ["0", "1", "2", "8", "9"]
    st = [f.state(x, 104, n, r=22, role="mem") for x, n in zip(xs, names)]
    f.text(296, 104, "…", 18, "f-ink2")
    f.arc(st[0], st[1], bend=0)
    f.arc(st[1], st[2], bend=0)
    f.arc(st[3], st[4], bend=0)
    f.wire((446, 126), "v", 168, "h", 66, "v", 126, role="mem")
    f.text(256, 182, "数到 9 回到 0", 11.5, "f-ink2")
    b = [f.state(x, 104, n, r=22, role="hot") for x, n in ((600, "10"), (682, "11"), (764, "12"))]
    f.arc(b[0], b[1], bend=0, role="hot")
    f.arc(b[1], b[2], bend=0, role="hot")
    f.text(682, 160, "“假设现在在 11，满足 cnt != 12”", 12, "t-hot", weight=650)
    f.text(682, 178, "下一步到 12：归纳失败", 12, "t-hot")
    return f
