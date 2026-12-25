"""“综合到标准单元”的手绘图。数字都不写在这里：带数字的图由 src/gens/stdcell.py 从真实的运行结果画出来。"""
from figlib import Fig
from reg import fig


@fig("stdcell_flow")
def flow():
    f = Fig(860, 330)
    steps = [("翻译", "read_verilog", "语句变成运算符", "comb"), ("优化、展开", "synth", "运算符变成门", "comb"), ("换触发器", "dfflibmap", "挑功能对得上的", "seq"),
             ("覆盖", "abc", "几个门换成一个单元", "ctl"), ("调大小", "abc", "换大小号，插缓冲", "ctl"), ("统计、写出", "stat", "面积、网表", "io")]
    w, gap = 126, 18
    X = lambda i: 8 + i * (w + gap)
    f.text(8, 16, "这一步", 12.5, "f-ink2", anchor="start")
    for i, (name, cmd, sub, role) in enumerate(steps):
        f.box(X(i), 30, w, 78, "", role=role, rx=10)
        f.text(X(i) + w / 2, 49, name, 14.5, "f-ink", weight=700)
        f.text(X(i) + w / 2, 69, sub, 11.5, "f-ink2")
        f.text(X(i) + w / 2, 91, cmd, 12, "f-ink", mono=True)
        if i < 5:
            f.wire((X(i) + w + 1, 69), "h", X(i) + w + gap - 1, width=2)
    # 同一行 RTL 在每一步之后的样子
    f.text(8, 136, "同一行代码，在这一步之后的样子", 12.5, "f-ink2", anchor="start")
    y, h = 150, 104
    for i in range(6):
        f.raw(f'<rect x="{X(i)}" y="{y}" width="{w}" height="{h}" rx="8" class="f-paper" stroke-width="1"/>')
    c = lambda i: X(i) + w / 2
    f.text(c(0), y + 30, "if (en)", 12.5, "f-ink", mono=True)
    f.text(c(0), y + 50, "q <= a & b;", 12.5, "f-ink", mono=True)
    f.text(c(0), y + 84, "$and  $mux  $dff", 11, "f-ink2", mono=True)
    # 1：门
    x = X(1)
    f.gate("and", x + 8, y + 14, s=.72)
    f.mux(x + 58, y + 22, h=50, w=18, n=2)
    f.reg(x + 92, y + 30, 28, 34, "")
    f.wire((x + 42, y + 26), "h", x + 50, "v", y + 38, "h", x + 58, arrow=False, radius=3)
    f.wire((x + 76, y + 47), "h", x + 92, arrow=False)
    f.text(x + w / 2, y + 90, "与门、选择器、触发器", 11, "f-ink2")
    # 2：触发器有了名字
    x = X(2)
    f.gate("and", x + 8, y + 14, s=.72)
    f.mux(x + 58, y + 22, h=50, w=18, n=2)
    f.box(x + 86, y + 26, 38, 42, "", role="seq", rx=4)
    f.wire((x + 42, y + 26), "h", x + 50, "v", y + 38, "h", x + 58, arrow=False, radius=3)
    f.wire((x + 76, y + 47), "h", x + 86, arrow=False)
    f.text(x + w / 2, y + 90, "dfxtp_1", 12, "t-seq", mono=True, weight=700)
    # 3：组合逻辑变成单元
    x = X(3)
    f.box(x + 8, y + 24, 32, 42, "", role="ctl", rx=4)
    f.box(x + 48, y + 24, 32, 42, "", role="ctl", rx=4)
    f.box(x + 88, y + 24, 32, 42, "", role="seq", rx=4)
    f.wire((x + 40, y + 45), "h", x + 48, arrow=False)
    f.wire((x + 80, y + 45), "h", x + 88, arrow=False)
    f.text(x + w / 2, y + 90, "nand3_1  o21ai_0", 11, "t-ctl", mono=True, weight=700)
    # 4：大小号
    x = X(4)
    f.box(x + 8, y + 32, 24, 28, "", role="ctl", rx=4)
    f.box(x + 42, y + 14, 38, 62, "", role="ctl", rx=4)
    f.box(x + 90, y + 24, 30, 42, "", role="seq", rx=4)
    f.wire((x + 32, y + 45), "h", x + 42, arrow=False)
    f.wire((x + 80, y + 45), "h", x + 90, arrow=False)
    f.text(x + w / 2, y + 90, "慢的换成 _2、_4", 11.5, "t-ctl", weight=700)
    # 5：产物
    f.text(c(5), y + 26, "网表  .v", 13, "f-ink", weight=650)
    f.text(c(5), y + 50, "面积  µm²", 13, "f-ink", weight=650)
    f.text(c(5), y + 74, "最慢的路径", 13, "f-ink", weight=650)
    # 从哪一步起认识工艺库
    f.brace(X(0) + 4, X(1) + w - 4, 262, "", up=False, role="comb")
    f.text((X(0) + X(1) + w) / 2, 286, "不知道要在哪家工厂做：换工艺也不用重来", 12, "t-comb", weight=600)
    f.brace(X(2) + 4, X(5) + w - 4, 262, "", up=False, role="ctl")
    f.text((X(2) + X(5) + w) / 2, 286, "读着 .lib 做：面积、延迟表、有哪些单元，全从那一份文件里来", 12, "t-ctl", weight=600)
    f.text(430, 316, "换一份 .lib，后四步重跑一遍，同一份 RTL 就变成另一家工厂的网表", 12.5, "f-ink2")
    return f


@fig("stdcell_blind")
def blind():
    f = Fig(860, 232)
    # 左：ABC 看见的
    f.text(206, 18, "ABC 看见的", 14, "f-ink", weight=700)
    f.group(14, 40, 250, 150, "组合逻辑", role="ctl")
    a = f.box(40, 88, 84, 50, "译码", role="ctl")
    b = f.box(162, 88, 76, 50, "nor2_1", role="ctl", mono=True)
    f.wire(a.r, "h", b.x)
    f.wire(b.r, "h", 316)
    f.pill(352, 113, "输出，负载很轻", role="io", size=11.5)
    f.text(206, 212, "于是它挑了最小的一号", 12.5, "f-ink2")
    # 右：真实的
    f.text(650, 18, "真实的电路", 14, "f-ink", weight=700)
    a = f.box(460, 88, 70, 50, "译码", role="ctl")
    b = f.box(560, 88, 76, 50, "nor2_1", role="hot", mono=True)
    f.wire(a.r, "h", b.x)
    f.wire(b.r, "h", 676, arrow=False, role="hot", width=2.2)
    ys = (46, 82, 118, 170)
    f.line(676, ys[0] + 10, 676, ys[-1] + 10, role="hot", width=2.2)
    for k, y in enumerate(ys):
        f.wire((676, y + 10), "h", 722, role="hot", width=1.8)
        f.box(722, y - 4, 106, 28, ("触发器 DE", "触发器 DE", "触发器 DE", "触发器 DE")[k], role="seq", size=12, rx=5)
    f.text(775, 156, "一共 32 个", 11.5, "f-ink2")
    f.text(650, 212, "一个小门推 32 个使能脚：这一级就要一纳秒多", 12.5, "t-hot", weight=600)
    return f


@fig("stdcell_macro")
def macro():
    f = Fig(860, 316)
    f.text(210, 18, "用触发器搭：每一位都要一条自己的路", 14, "f-ink", weight=700)
    for r in range(4):
        for c in range(6):
            x, y = 28 + c * 45, 42 + r * 42
            f.rect(x, y, 33, 28, "f-seq", 3, 'stroke-width="1.2"')
            f.raw(f'<path d="M{x + 4},{y + 28} l5,-6 l5,6" class="b-none s-seq" stroke-width="1.2"/>')
    for r in range(4):
        f.wire((292, 56 + r * 42), "h", 322, arrow=False, width=1.2)
    f.raw('<path d="M322,40 L384,86 V152 L322,212 Z" class="f-ctl" stroke-width="1.5" stroke-linejoin="round"/>')
    f.text(350, 120, "选择树", 12, "f-ink", weight=650)
    f.wire((384, 120), "h", 412)
    f.text(210, 236, "存一位：一个触发器，带上写使能", 12.5, "f-ink2")
    f.text(210, 256, "读一位：从全部的字里选一个，字越多，树越大", 12.5, "f-ink2")
    # 右：SRAM
    f.text(650, 18, "SRAM 硬宏：一行共用一根线", 14, "f-ink", weight=700)
    f.box(452, 42, 62, 162, "行\n译码", role="ctl", rx=5, size=13)
    for r in range(9):
        y = 46 + r * 18
        hit = r == 3
        f.raw(f'<path d="M514,{y + 7} H790" class="b-none s-{"hot" if hit else "line"}" stroke-width="{2 if hit else 1}"/>')
        for c in range(16):
            f.raw(f'<rect x="{524 + c * 16.5:.1f}" y="{y}" width="13" height="14" rx="2" class="f-{"hot" if hit else "mem"}" stroke-width="1"/>')
    f.box(520, 214, 270, 28, "灵敏放大器、写驱动、列选择", role="data", rx=5, size=12.5)
    f.box(452, 214, 62, 28, "时序", role="io", rx=5, size=12.5)
    f.text(808, 107, "字线", 11.5, "t-hot", weight=650)
    f.text(650, 262, "存一位：六个晶体管，挤得很紧", 12.5, "f-ink2")
    f.text(650, 282, "外围只有一套，存得越多越划算", 12.5, "f-ink2")
    f.text(430, 306, "代价：一个周期只能碰一行，而且地址要在时钟沿上给", 12.5, "t-hot", weight=600)
    return f


@fig("stdcell_latchrf")
def latchrf():
    f = Fig(860, 300)
    f.text(20, 58, "wdata", 13, "f-ink", anchor="start", mono=True, weight=700)
    wq = f.reg(92, 34, 92, 48, "wdata_q", mono=True, size=13)
    f.wire((68, 58), "h", wq.x)
    f.text(138, 20, "32 个触发器", 11.5, "f-ink2")
    f.text(20, 150, "waddr", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(20, 170, "we", 13, "f-ink", anchor="start", mono=True, weight=700)
    dec = f.box(92, 132, 92, 56, "译码", "写哪个字", role="ctl", size=13.5)
    f.wire((68, 158), "h", dec.x)
    rows = [(96, "x1"), (166, "x2"), (252, "x31")]
    for k, (y, name) in enumerate(rows):
        g = f.box(250, y - 18, 78, 40, "ICG", "时钟门控", role="seq", size=13)
        q = f.box(430, y - 22, 150, 44, name, "32 个锁存器", role="mem", size=13.5)
        f.wire((184, 160), "h", 214, "v", y - 4, "h", g.x, role="ctl", radius=5)
        f.wire(g.r, "h", q.x, role="hot", width=2)
        f.text(378, y - 9, f"gclk{'₁₂'[k] if k < 2 else '₃₁'}", 12, "t-hot", weight=650)
        f.wire((184, 58), "h", 404, "v", y - 14, "h", q.x, role="data", radius=5)
        f.wire(q.r, "h", 650, role="mem", arrow=True)
    f.text(505, 212, "…", 16, "f-dim")
    f.text(289, 212, "…", 16, "f-dim")
    f.raw('<path d="M650,66 L712,104 V236 L650,278 Z" class="f-ctl" stroke-width="1.5" stroke-linejoin="round"/>')
    f.text(680, 164, "32 选 1", 12, "f-ink", weight=650)
    f.text(680, 184, "两份", 11.5, "f-ink2")
    f.text(674, 50, "raddr1、raddr2", 12, "t-ctl", mono=False, weight=650)
    f.wire((712, 170), "h", 760, role="mem")
    f.text(768, 162, "rdata1", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(768, 180, "rdata2", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(20, 228, "clk", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.wire((50, 228), "h", 226, "v", 178, "h", 250, role="seq", radius=5)
    f.text(130, 244, "接到每个 ICG", 11.5, "f-ink2")
    return f


@fig("stdcell_bank")
def bank():
    f = Fig(860, 296)
    f.text(20, 18, "一个计算单元（SM）分成四份，每份管自己的一批线程", 14, "f-ink", anchor="start", weight=700)
    for s in range(4):
        x = 14 + s * 104
        f.group(x, 48, 94, 200, f"第 {s + 1} 份", role="io", size=12)
        for b in range(2):
            y = 72 + b * 62
            f.box(x + 8, y, 64, 48, f"bank {b}", "一个读口", role="mem", size=12.5, rx=6)
            f.wire((x + 72, y + 24), "h", x + 83, "v", 220, "h", x + 76, width=1.6, arrow=b == 0, radius=4)
        f.box(x + 8, 204, 66, 32, "32 路运算", role="comb", size=12, rx=6)
    f.text(222, 272, "每个读口一次给出 32 个线程的同一个寄存器：1024 位", 12.5, "f-ink2")
    x0 = 470
    f.text(x0, 18, "一条乘加要读三个寄存器", 14, "f-ink", anchor="start", weight=700)
    f.text(x0, 58, "操作数分散得开", 12.5, "t-mem", anchor="start", weight=650)
    f.text(x0, 168, "三个都挤在 bank 0", 12.5, "t-hot", anchor="start", weight=650)
    for k, (y, plan) in enumerate(((74, [("bank 0", [("a", 0), ("c", 1)]), ("bank 1", [("b", 0)])]), (184, [("bank 0", [("a", 0), ("b", 1), ("c", 2)]), ("bank 1", [])]))):
        for r, (name, ops) in enumerate(plan):
            yy = y + r * 32
            f.text(x0 + 4, yy + 13, name, 12, "f-ink", anchor="start", mono=True)
            for c in range(3):
                f.raw(f'<rect x="{x0 + 74 + c * 62}" y="{yy}" width="58" height="26" rx="5" class="f-paper" stroke-width="1"/>')
            for op, c in ops:
                f.box(x0 + 74 + c * 62, yy, 58, 26, op, role="hot" if k and c else "mem", size=13, mono=True, rx=5)
        f.text(x0 + 274, y + 29, ("2 个周期取齐", "3 个周期取齐")[k], 13, ("t-mem", "t-hot")[k], anchor="start", weight=700)
    for c in range(3):
        f.text(x0 + 103 + c * 62, 260, f"第 {c + 1} 个周期", 11, "f-dim")
    return f
