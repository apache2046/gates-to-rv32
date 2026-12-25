"""断言（sva）一章的手绘图。"""
from figlib import Fig
from reg import fig


@fig("sva_gap")
def gap():
    f = Fig(840, 262)
    steps = [(14, 186, "原因", "队列满了，in_ready", "却还是 1", "hot"), (238, 186, "一个周期之后", "第 17 个数据写进来", "盖掉了队首", "io"),
             (462, 150, "又过几个周期", "错的数据还在队列里", "谁也没看见", "io"), (650, 176, "症状", "读出 b6", "应当是 cf", "hot")]
    for k, (x, w, head, a, b, role) in enumerate(steps):
        f.box(x, 24, w, 88, "", role=role, dash=role == "io")
        f.text(x + w / 2, 44, head, 12.5, f"t-{role}", weight=700)
        f.text(x + w / 2, 68, a, 12.5, "f-ink", weight=600)
        f.text(x + w / 2, 90, b, 12.5, "f-ink", weight=600)
        if k:
            px = steps[k - 1][0] + steps[k - 1][1]
            f.wire((px + 3, 68), "h", x - 3, width=2)
    f.wire((107, 172), "v", 118, role="mem", width=2.2)
    f.box(14, 176, 296, 62, "", role="mem")
    f.text(162, 196, "断言在这里报错", 14, "t-mem", weight=700)
    f.text(162, 219, "a_ready：该满的时候没有满", 12.5, "f-ink")
    f.wire((738, 172), "v", 118, role="ctl", width=2.2)
    f.box(530, 176, 296, 62, "", role="ctl")
    f.text(678, 196, "scoreboard 在这里报错", 14, "t-ctl", weight=700)
    f.text(678, 219, "第 57 次读出的数据不对", 12.5, "f-ink")
    f.wire((520, 207), "h", 320, role="gold", dash=True, width=1.8)
    f.text(420, 190, "要自己倒着追回去", 12, "t-gold", weight=650)
    return f


@fig("sva_edge")
def edge():
    f = Fig(840, 306)
    x = [14, 182, 350, 518, 686]
    heads = [("沿之前的一瞬间", "把要用的信号记下来", "seq"), ("沿上：执行代码", "右边都读旧值，算新值", "comb"), ("沿上：一起更新", "<= 的左边换成新值", "comb"),
             ("判断并发断言", "用记下来的那份值", "seq"), ("执行 else", "打印、计数、停下", "io")]
    for k, (h, sub, role) in enumerate(heads):
        f.box(x[k], 62, 140, 66, "", role=role)
        f.text(x[k] + 70, 84, h, 13, "f-ink", weight=700)
        f.text(x[k] + 70, 107, sub, 11.5, "f-ink2")
        if k:
            f.wire((x[k - 1] + 141, 95), "h", x[k] - 2, width=1.8)
    f.brace(182, 826, 52, "时钟的一个上升沿，仿真时间没有往前走", up=True, role="io", size=12.5)
    f.text(14, 152, "这一刻的 q", 12.5, "f-ink2", anchor="start", weight=650)
    for k, (v, role) in enumerate([("2", "seq"), ("2", "io"), ("3", "gold"), ("3", "io"), ("3", "io")]):
        f.cells(x[k] + 52, 168, [(v, role)], cw=36, h=30, size=15)
    f.wire((84, 206), "v", 226, "h", 540, "v", 134, role="seq", width=2)
    f.text(268, 244, "并发断言看到的永远是沿之前的 2，不管谁先谁后", 12.5, "t-seq", weight=650, anchor="start")
    f.wire((252, 206), "v", 282, role="hot", width=1.6, dash=True, arrow=False)
    f.text(262, 284, "立即断言走到哪里看到哪里：信号要是在沿上用 = 改的，新旧就看运气", 12.5, "t-hot", weight=650, anchor="start")
    return f


@fig("sva_anatomy")
def anatomy():
    f = Fig(840, 262)
    y1, y2, size = 34, 66, 15.5
    cw = size * 0.602
    f.rect(14, 12, 812, 78, "f-paper", 10)
    x0 = 34
    l1 = [("p_data:", "io"), (" ", None), ("assert property", "ctl"), (" (", None), ("@(posedge clk)", "seq"), (" ", None), ("disable iff (rst)", "gold")]
    l2 = [("    ", None), ("valid && !ready", "comb"), (" ", None), ("|=>", "hot"), (" ", None), ("$stable(data)", "mem"), (");", None)]
    pos = {}
    for y, parts in ((y1, l1), (y2, l2)):
        x = x0
        for s, role in parts:
            w = len(s) * cw
            if s.startswith(")"):
                x += 4
            if role:
                f.rect(x - 2, y - 13, w + 4, 26, f"f-{role}", 5, 'stroke-width="1"')
                pos[s] = (x + w / 2, y + 13)
            f.text(x, y, s, size, "f-ink", anchor="start", mono=True, weight=600, extra='xml:space="preserve"')
            x += w + (4 if s.endswith("(") else 0)
    cols = [("p_data:", "名字", "报错时带上它", "io"), ("assert property", "动词", "还有 assume、cover", "ctl"), ("@(posedge clk)", "什么时候看", "每个上升沿一次", "seq"),
            ("disable iff (rst)", "什么时候作废", "复位期间不算", "gold")]
    for k, (key, head, sub, role) in enumerate(cols):
        bx = 440 + (k % 2) * 194
        by = 110 + (k // 2) * 74
        f.box(bx, by, 186, 60, "", role=role)
        f.text(bx + 93, by + 20, head, 13, f"t-{role}", weight=700)
        f.text(bx + 93, by + 41, sub, 11.8, "f-ink2")
    cols2 = [("valid && !ready", "前件", "什么时候该查", "comb", 14, 134), ("|=>", "多久以后", "下一个周期", "hot", 154, 116), ("$stable(data)", "后件", "那时必须成立什么", "mem", 276, 146)]
    for key, head, sub, role, bx, w in cols2:
        px, py = pos[key]
        f.wire((px, py + 2), "v", 100, "h", bx + w / 2, "v", 136, role=role, width=1.5)
        f.box(bx, 138, w, 60, "", role=role)
        f.text(bx + w / 2, 158, head, 13, f"t-{role}", weight=700)
        f.text(bx + w / 2, 179, sub, 11.8, "f-ink2")
    f.text(218, 226, "读作：没被收下的时候，下一个周期 data 不许变", 13, "f-ink", weight=650)
    f.text(218, 247, "前件不成立的周期，什么也不查", 12.2, "f-ink2")
    return f


@fig("sva_ops")
def ops():
    f = Fig(840, 356)
    cell = 27
    panels = [("a |-> b", "同一个周期", "01000000", [("b", "01000000", "mem")], [(1, 1)]),
              ("a |=> b", "下一个周期", "01000000", [("b", "00100000", "mem")], [(1, 2)]),
              ("a |-> ##2 b", "隔两个周期", "01000000", [("b", "00010000", "mem")], [(1, 3)]),
              ("a |-> ##[1:3] b", "1 到 3 个周期之内", "01000000", [("b", "00010000", "mem")], [(1, 2), (1, 3), (1, 4)]),
              ("a |=> b[*3]", "连着 3 个周期", "01000000", [("b", "00111000", "mem")], [(1, 2), (2, 3), (3, 4)]),
              ("a |=> b until c", "一直到 c 出现", "01000000", [("b", "00111000", "mem"), ("c", "00000100", "seq")], [])]
    for k, (code, zh, a, rows, _) in enumerate(panels):
        px, py = 14 + (k % 3) * 276, 10 + (k // 3) * 174
        f.rect(px, py, 262, 164, "f-paper", 10)
        f.text(px + 14, py + 20, code, 13.5, "f-ink", anchor="start", mono=True, weight=700)
        f.text(px + 248, py + 20, zh, 12, "t-data", anchor="end", weight=650)
        wx, y = px + 34, py + 44
        for i in range(9):
            f.line(wx + i * cell, y - 4, wx + i * cell, py + (126 if k in (3, 4) else 154), role=None, width=0.6, dash=True, cls="s-dim")
        f.wave(wx, y, a, cell=cell, h=22, role="comb", name="")
        f.text(wx - 8, y + 11, "a", 13, "f-ink", anchor="end", mono=True, weight=700)
        for r, (nm, wv, role) in enumerate(rows):
            yy = y + 52 + r * 34
            f.wave(wx, yy, wv, cell=cell, h=22, role=role)
            f.text(wx - 8, yy + 11, nm, 13, "f-ink", anchor="end", mono=True, weight=700)
        ax = wx + 1.5 * cell
        yb = y + 50
        if k == 0:
            f.wire((ax, y + 25), "v", yb, role="hot", width=2)
        elif k == 1:
            f.wire((ax, y + 25), "v", y + 37, "h", ax + cell, "v", yb, role="hot", width=2)
        elif k == 2:
            f.wire((ax, y + 25), "v", y + 37, "h", ax + 2 * cell, "v", yb, role="hot", width=2)
        elif k == 3:
            f.wire((ax, y + 25), "v", y + 37, "h", ax + 2 * cell, "v", yb, role="hot", width=2)
            f.rect(wx + 2 * cell + 1, y + 48, 3 * cell - 2, 32, "b-none s-hot", 6, 'stroke-width="1.6" stroke-dasharray="5 4"')
            f.text(wx + 3.5 * cell, y + 96, "在这个窗口里出现一次就行", 11.5, "t-hot", weight=600)
        elif k == 4:
            f.wire((ax, y + 25), "v", y + 37, "h", ax + cell, "v", yb, role="hot", width=2)
            f.brace(wx + 2 * cell, wx + 5 * cell, y + 78, "少一个周期都不行", up=False, role="hot", size=11.5)
        else:
            f.wire((ax, y + 25), "v", y + 37, "h", ax + cell, "v", yb, role="hot", width=2)
    return f


@fig("sva_where")
def where():
    f = Fig(840, 312)
    cols = [("写在设计里面", "comb", "设计者写", ["看得见内部信号", "跟着模块走，谁用都带着", "验证的人不该改这个文件"]),
            ("单独的检查器，在测试台里例化", "data", "验证者写", ["只看端口，不碰内部", "换一个设计还能接着用", "模块埋在几层下面就够不着"]),
            ("单独的检查器，用 bind 挂进去", "gold", "验证者写", ["设计文件一个字都不改", "埋多深、有几份都能挂上", "工具要支持：Verilator、slang"])]
    for k, (head, role, who, notes) in enumerate(cols):
        x = 12 + k * 276
        f.text(x + 132, 18, head, 13.5, "f-ink", weight=700)
        f.rect(x, 36, 264, 150, "f-paper", 10)
        if k == 0:
            f.box(x + 50, 58, 164, 104, "", role="io")
            f.text(x + 132, 78, "module fifo", 13, "f-ink", mono=True, weight=700)
            f.pill(x + 132, 108, "assert …", role=role, mono=True, solid=True)
            f.pill(x + 132, 136, "assert …", role=role, mono=True, solid=True)
        elif k == 1:
            f.text(x + 16, 54, "测试台", 11.5, "f-ink2", anchor="start")
            f.box(x + 18, 72, 108, 84, "", role="io")
            f.text(x + 72, 114, "fifo", 14, "f-ink", mono=True, weight=700)
            f.box(x + 162, 72, 86, 84, "", role=role)
            f.text(x + 205, 104, "检查器", 13, "f-ink", weight=700)
            f.text(x + 205, 126, "例化一份", 11.5, "f-ink2")
            for yy in (92, 114, 136):
                f.wire((x + 126, yy), "h", x + 160, role=role, width=1.6)
        else:
            f.box(x + 30, 54, 204, 118, "", role="io")
            f.text(x + 132, 72, "module fifo（文件没有动过）", 12, "f-ink", weight=650)
            f.box(x + 64, 92, 136, 62, "", role=role, dash=True)
            f.text(x + 132, 114, "检查器", 13, "f-ink", weight=700)
            f.text(x + 132, 135, "由 bind 塞进来", 11.5, "f-ink2")
        f.pill(x + 132, 206, who, role=role)
        for i, t in enumerate(notes):
            f.dot(x + 14, 236 + i * 24, role, 3)
            f.text(x + 24, 236 + i * 24, t, 12.3, "f-ink2", anchor="start")
    return f


@fig("sva_chain")
def chain():
    f = Fig(840, 214)
    y = 92
    f.box(14, 46, 104, 92, "", role="io")
    f.text(66, 82, "4 个发送方", 13, "f-ink", weight=700)
    f.text(66, 104, "测试台扮演", 11.5, "f-ink2")
    parts = [("arb_rr", "仲裁", 208), ("fifo", "排队", 408), ("skid", "切断 ready", 608)]
    for name, sub, x in parts:
        f.box(x, 46, 112, 92, "", role="comb")
        f.text(x + 56, 82, name, 15, "f-ink", mono=True, weight=700)
        f.text(x + 56, 104, sub, 11.5, "f-ink2")
    f.box(790, 46, 40, 92, "收", role="io")
    for i in range(4):
        f.wire((118, 62 + i * 20), "h", 208, role="data", width=1.6)
    for x1, x2 in ((320, 408), (520, 608), (720, 790)):
        f.wire((x1, y), "h", x2, role="data", width=2.2)

    def eye(x, yy, n=1):
        f.box(x - 21, yy, 42, 22, f"{n} 个" if n > 1 else "查", role="gold", rx=11, size=11.5)
    eye(188, 152, 4)
    f.wire((188, 150), "v", 128, role="gold", width=1.5)
    for x in (340, 388, 540, 588, 740):
        eye(x, 152)
        f.wire((x, 150), "v", y + 6, role="gold", width=1.5)
    f.text(420, 22, "chain：三个现成的模块首尾相接，每个模块的每一个端口上都挂着一个 hs_checker", 13, "f-ink", weight=650)
    f.text(420, 196, "一共 9 份检查器，全部由一个 bind 文件挂上去；三个设计文件一个字都没有改", 12.5, "f-ink2")
    return f


@fig("sva_roles")
def roles():
    f = Fig(840, 270)
    f.box(320, 60, 200, 110, "", role="comb")
    f.text(420, 104, "skid", 17, "f-ink", mono=True, weight=700)
    f.text(420, 130, "要证明的设计", 12, "f-ink2")
    f.box(14, 60, 124, 110, "", role="io", dash=True)
    f.text(76, 98, "求解器", 14, "f-ink", weight=700)
    f.text(76, 120, "扮演上游", 12, "f-ink2")
    f.text(76, 140, "想怎么发就怎么发", 11.3, "f-ink2")
    f.box(702, 60, 124, 110, "", role="io", dash=True)
    f.text(764, 98, "求解器", 14, "f-ink", weight=700)
    f.text(764, 120, "扮演下游", 12, "f-ink2")
    f.text(764, 140, "想不收就不收", 11.3, "f-ink2")
    f.wire((138, 96), "h", 320, role="data", width=2.2)
    f.text(229, 84, "valid data", 11.5, "t-data", mono=True)
    f.wire((320, 134), "h", 138, role="data", width=2.2)
    f.text(229, 148, "ready", 11.5, "t-data", mono=True)
    f.wire((520, 96), "h", 702, role="data", width=2.2)
    f.text(611, 84, "valid data", 11.5, "t-data", mono=True)
    f.wire((702, 134), "h", 520, role="data", width=2.2)
    f.text(611, 148, "ready", 11.5, "t-data", mono=True)
    f.box(150, 192, 158, 58, "", role="gold")
    f.text(229, 211, "hs_in", 13.5, "f-ink", mono=True, weight=700)
    f.text(229, 233, "SRC_ASSUME = 1：假设", 11.8, "t-gold", weight=650)
    f.wire((229, 190), "v", 158, role="gold", width=1.6)
    f.box(532, 192, 158, 58, "", role="mem")
    f.text(611, 211, "hs_out", 13.5, "f-ink", mono=True, weight=700)
    f.text(611, 233, "默认：断言", 11.8, "t-mem", weight=650)
    f.wire((611, 190), "v", 158, role="mem", width=1.6)
    f.text(420, 212, "同样的三条规矩", 12.5, "f-ink", weight=650)
    f.text(420, 234, "左边是合同，右边是承诺", 12.5, "f-ink2")
    f.text(420, 24, "上游守规矩（假设），那么我对下游也守规矩（断言）", 13.5, "f-ink", weight=700)
    return f


@fig("sva_choose")
def choose():
    f = Fig(840, 292)
    f.box(14, 112, 132, 62, "", role="io")
    f.text(80, 132, "用中文写下", 13, "f-ink", weight=700)
    f.text(80, 153, "一条规矩", 13, "f-ink", weight=700)
    q = [("什么时候该查", "前件", "“没被收下的时候”", "valid && !ready", "comb"), ("多久以后看", "|->  |=>  ##n", "“下一个周期”", "|=>", "hot"), ("那时要怎样", "后件", "“数据不许变”", "$stable(data)", "mem"),
         ("什么时候不算", "disable iff", "“复位期间除外”", "rst", "gold")]
    for k, (ask, part, zh, code, role) in enumerate(q):
        y = 12 + k * 64
        f.box(212, y, 142, 50, "", role=role)
        f.text(283, y + 17, ask, 13, "f-ink", weight=700)
        f.text(283, y + 36, part, 11.5, f"t-{role}", weight=650)
        f.wire((146, 143), "h", 180, "v", y + 25, "h", 210, role="io", width=1.6)
        f.text(372, y + 25, zh, 13, "f-ink", anchor="start")
        f.wire((492, y + 25), "h", 520, role=role, width=1.4)
        f.pill(530, y + 25, code, role=role, mono=True, anchor="start", size=12.5)
    f.wire((676, 143), "h", 700, width=2)
    f.box(702, 74, 124, 60, "", role="hot")
    f.text(764, 94, "写一段犯规的", 12.8, "f-ink", weight=700)
    f.text(764, 115, "看它报不报", 12.8, "f-ink", weight=700)
    f.box(702, 152, 124, 60, "", role="gold")
    f.text(764, 172, "配一句 cover", 12.8, "f-ink", weight=700)
    f.text(764, 193, "看它查了几次", 12.8, "f-ink", weight=700)
    f.text(420, 280, "左边四问把一句话拆成断言，右边两步检验这条断言自己", 12.8, "f-ink2")
    return f
