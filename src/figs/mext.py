"""《M 扩展》一章的手绘图。mext_core 是 core_sys 的总图，后面几章会链接到它。"""
from figlib import Fig
from reg import fig


@fig("mext_core")
def core():
    f = Fig(860, 452)
    top, h = 108, 128
    # 六级，外加 F2 和 D 之间的队列
    st = [("F1", "选地址", ["下一个字", "从哪里取"], 14, 88, "io"), ("F2", "取到字", ["cache 的字和", "预测到这里", "才看得见"], 124, 98, "io"),
          ("D", "译码", ["切出一条指令", "展开 16 位的", "读寄存器堆"], 316, 112, "ctl"), ("X", "执行", ["运算、地址、", "分支的条件", "乘法第一步"], 456, 112, "comb"),
          ("M", "提交点", ["访存、CSR、", "异常、中断", "乘法第二步"], 596, 112, "mem"), ("W", "写回", ["写寄存器堆", "交退休记录"], 736, 104, "seq")]
    box = {}
    for name, zh, lines, x, w, role in st:
        f.box(x, top, w, h, "", role=role, rx=10)
        f.text(x + w / 2, top + 20, name, 16, "f-ink", weight=700, mono=True)
        f.text(x + w / 2, top + 41, zh, 13, f"t-{role}", weight=700)
        for k, s in enumerate(lines):
            f.text(x + w / 2, top + 66 + k * 19, s, 11.5, "f-ink2")
        box[name] = (x, w)
    mid = top + h / 2

    # 队列：四格
    qx = 242
    f.text(qx + 27, top + 12, "队列", 12.5, "f-ink", weight=700)
    for k in range(4):
        f.rect(qx + 6, top + 26 + k * 24, 42, 20, "f-seq", 3)
    f.wire((102, mid), "h", 124)
    f.wire((222, mid), "h", 246)
    f.wire((292, mid), "h", 316)
    # 级间寄存器：橙色竖条
    for x in (442, 582, 722):
        f.rect(x - 4, top - 4, 9, h + 8, "f-seq", 3)
    f.rect(113 - 4, top - 4, 9, h + 8, "f-seq", 3)
    for a, b in ((428, 456), (568, 596), (708, 736)):
        f.wire((a, mid), "h", b)

    # 改向：只有一处
    f.wire((652, top), "v", 44, "h", 58, "v", top, role="hot", width=2.2)
    f.text(356, 28, "改向和 flush：只有 M 说了算（猜错、trap、mret、fence.i），它后面的全部作废", 13, "t-hot", weight=700)
    f.text(356, 60, "当个周期就从新地址重新取指，M 要空 3 个周期才等到下一条", 11.5, "f-ink2")

    # forwarding 和写回
    y1 = top + h + 24
    f.wire((652, top + h), "v", y1, "h", 512, "v", top + h, role="hot", width=1.6)
    f.wire((788, top + h), "v", y1 + 20, "h", 484, "v", top + h, role="hot", width=1.6)
    f.wire((788, y1 + 20), "v", y1 + 42, "h", 372, "v", top + h, role="seq", width=1.6)
    f.text(582, y1 - 9, "forwarding", 11.5, "t-hot", weight=650)
    f.text(438, y1 + 33, "写寄存器堆", 11.5, "t-seq", weight=650)

    # 两条总线
    f.wire((173, top + h), "v", y1 + 8, role="data", both=True, width=2)
    f.pill(173, y1 + 20, "取指总线", role="data")
    f.wire((688, top + h), "v", y1 + 58, role="data", both=True, width=2)
    f.pill(688, y1 + 70, "数据总线", role="data")

    # 每一级什么时候算做完
    y2 = 372
    f.text(8, y2 - 14, "各自什么时候算做完（done）", 13, "f-ink", anchor="start", weight=700)
    done = [("F1", "组合逻辑", "没有自己的寄存器"), ("F2", "字到手了", "队列还有空位"), ("D", "队列里够", "切出一条指令"), ("X", "操作数都齐了", "除法算完了"),
            ("M", "存储器应答了", "或者本来就不用等"), ("W", "总是", "一个周期就走")]
    for name, a, b in done:
        x, w = box[name]
        cx = {"F1": 58, "F2": 180}.get(name, min(x + w / 2, 800))
        f.rect(cx - 56, y2, 112, 44, "f-paper", 7)
        f.text(cx, y2 + 14, a, 11.5, "f-ink", weight=600)
        f.text(cx, y2 + 31, b, 11, "f-ink2")
    f.text(430, 438, "go = valid（里面有指令）并且 done（做完了）并且 下一级空着，或者正好要空出来", 13, "t-ctl", weight=700)
    return f


@fig("mext_stage")
def stage():
    f = Fig(840, 250)
    # 三级，中间那一级放大
    f.box(20, 88, 120, 84, "", role="io")
    f.text(80, 118, "上一级", 14, "f-ink", weight=700)
    f.text(80, 142, "它的 go", 12, "f-ink2")
    f.group(196, 34, 448, 190, "这一级", role="ctl")
    r = f.reg(222, 92, 118, 76, "valid", "和这条指令的一切")
    f.box(372, 78, 116, 44, "做完了吗", role="comb", size=13)
    f.wire((r.x2, 112), "h", 372)
    f.box(372, 146, 116, 44, "下一级 ready", role="io", size=13)
    g = f.gate("and", 532, 96)
    f.wire((488, 100), "h", 508, "v", g["a"][1], "h", g["a"][0], arrow=False)
    f.wire((488, 168), "h", 508, "v", g["b"][1], "h", g["b"][0], arrow=False)
    f.text(514, 88, "done", 12, "t-comb", mono=True, weight=700)
    f.wire(g["o"], "h", 700, role="ctl", width=2.2)
    f.text(612, 100, "go", 14, "t-ctl", mono=True, weight=700)
    f.box(700, 71, 120, 84, "", role="mem")
    f.text(760, 101, "下一级", 14, "f-ink", weight=700)
    f.text(760, 125, "收下这条指令", 12, "f-ink2")
    f.wire((760, 155), "v", 208, "h", 430, "v", 190, role="io", width=1.8)
    f.text(738, 224, "它空着，或者正好要空出来", 11.5, "t-io", weight=600)
    f.wire((140, 130), "h", r.x, role="ctl", width=2.2)
    f.text(168, 118, "go", 14, "t-ctl", mono=True, weight=700)
    f.wire((600, 113), "v", 60, "h", 80, "v", 88, role="hot", width=1.8)
    f.text(420, 50, "ready = 里面空着，或者这个周期正好走（go）", 12.5, "t-hot", weight=700)
    return f


@fig("mext_parts")
def parts():
    f = Fig(840, 330)
    f.text(210, 20, "每个数切成两半，四个 16 × 16", 14, "f-ink", weight=700)
    u = 7.0                                                        # 每一位几个像素
    x0 = 84
    rows = [("ll", 0, 32, "io", "al × bl"), ("lh", 16, 32, "comb", "al × bh"), ("hl", 16, 32, "comb", "ah × bl"), ("hh", 32, 32, "data", "ah × bh")]
    right = x0 + 64 * u
    for k, (name, lo, n, role, what) in enumerate(rows):
        y = 48 + k * 38
        f.rect(right - (lo + n) * u, y, n * u, 28, f"f-{role}", 4)
        f.text(right - (lo + n / 2) * u, y + 14, what, 13, "f-ink", mono=True, weight=650)
        f.text(x0 - 12, y + 14, name, 13, f"t-{role}", anchor="end", mono=True, weight=700)
    for k in (1, 2):                                               # 符号要向左扩展到顶
        y = 48 + k * 38
        f.rect(x0, y, 16 * u, 28, "f-paper", 4, 'stroke-dasharray="4 3"')
        f.text(x0 + 8 * u, y + 14, "符号扩展", 11.5, "t-hot", weight=600)
    y = 212
    f.line(x0 - 4, y, right + 4, y, width=1.6)
    f.rect(x0, y + 12, 32 * u, 30, "f-mem", 4)
    f.text(x0 + 16 * u, y + 27, "mulh / mulhsu / mulhu 要这一半", 12, "f-ink", weight=600)
    f.rect(x0 + 32 * u, y + 12, 32 * u, 30, "f-mem", 4)
    f.text(x0 + 48 * u, y + 27, "mul 要这一半", 12, "f-ink", weight=600)
    for b in (63, 48, 32, 16, 0):
        f.text(right - (b + 0.5) * u, y + 58, str(b), 11, "f-dim", mono=True)
    f.text(x0 + 32 * u, y + 82, "第 15:0 位只有 ll 一家，不用加；加法器只有 48 位宽", 12, "f-ink2")
    # 右边：两步
    f.box(596, 46, 216, 70, "", role="comb")
    f.text(704, 68, "X 段", 14, "f-ink", weight=700)
    f.text(704, 92, "算出四个部分积", 12.5, "f-ink2")
    f.rect(596, 128, 216, 10, "f-seq", 3)
    f.text(704, 156, "寄存器：ll  lh  hl  hh", 12, "t-seq", weight=600)
    f.wire((704, 168), "v", 186)
    f.box(596, 188, 216, 70, "", role="mem")
    f.text(704, 210, "M 段", 14, "f-ink", weight=700)
    f.text(704, 234, "加起来，挑出要的 32 位", 12.5, "f-ink2")
    return f


@fig("mext_share")
def share():
    f = Fig(840, 330)
    for k, (title, role) in enumerate((("做除法：左移，够减就减，商上 1", "comb"), ("做乘法：看乘数的最低位，加或不加，右移", "data"))):
        x = 10 + k * 420
        f.group(x, 22, 400, 296, title, role=role)
        hi = f.reg(x + 20, 62, 130, 52, "hi", "余数" if k == 0 else "积的高半")
        lo = f.reg(x + 160, 62, 220, 52, "lo", "还没用的被除数 | 商" if k == 0 else "积的低半 | 还没用的乘数")
        f.box(x + 20, 176, 130, 46, "加减法器", role=role, size=13)
        f.reg(x + 210, 176, 130, 52, "m", "除数" if k == 0 else "被乘数")
        f.wire((x + 210, 200), "h", x + 150, role=role)
        if k == 0:
            f.wire((lo.x, 88), "h", hi.x2, role=role, width=2)
            f.text(x + 270, 130, "最高一位送进 hi", 11.5, "f-ink2")
            f.wire((x + 85, 114), "v", 176, role=role)
            f.text(x + 98, 146, "先左移", 11.5, "f-ink2", anchor="start")
            f.wire((x + 85, 222), "v", 262, "h", x + 366, "v", 114, role="ctl", width=2)
            f.text(x + 226, 278, "够减吗：这一位商，从右边补进 lo", 12, "t-ctl", weight=650)
            f.text(x + 200, 300, "每个周期得到商的一位，从最高位开始", 12, "f-ink2")
        else:
            f.wire((hi.x2, 88), "h", lo.x, role=role, width=2)
            f.text(x + 85, 130, "最低一位送进 lo", 11.5, "f-ink2")
            f.wire((x + 85, 176), "v", 140, role=role)
            f.text(x + 98, 158, "写回时右移", 11.5, "f-ink2", anchor="start")
            f.wire((x + 366, 114), "v", 262, "h", x + 85, "v", 222, role="ctl", width=2)
            f.text(x + 226, 278, "乘数的最低位：这一次加不加 m", 12, "t-ctl", weight=650)
            f.text(x + 200, 300, "每个周期用掉乘数的一位，从最低位开始", 12, "f-ink2")
    return f


@fig("mext_waw")
def waw():
    f = Fig(840, 318)
    f.text(10, 16, "如果让除法离开流水线，自己在一边慢慢算", 14, "f-ink", anchor="start", weight=700)
    rows = [("div  a0, a1, a2", 1, ["D", "X"]), ("add  a3, a4, a5", 2, ["D", "X", "M", "W"]), ("addi a0, zero, 1", 3, ["D", "X", "M", "W"]),
            ("add  a6, a0, a3", 4, ["D", "X", "M", "W"]), ("xor  a7, a4, a5", 5, ["D", "X", "M", "W"])]
    got = f.pipe(10, 44, rows, n=11, cw=56, rh=34, label_w=158)
    y = got[(0, 1)].y
    x3 = got[(0, 2)].x2 + 4
    f.rect(x3, y, 5 * 56 + 4, 26, "f-gold", 6, 'stroke-dasharray="4 3"')
    f.text(x3 + 2.5 * 56, y + 13, "除法器在后台算", 12, "t-gold", weight=650)
    wx = x3 + 5 * 56 + 8
    f.rect(wx, y, 50, 26, "f-hot", 5)
    f.text(wx + 25, y + 13, "W", 11, "t-hot", mono=True, weight=700)
    a = got[(2, 6)]
    f.wire((wx + 25, y + 26), "v", a.cy, "h", a.x2 + 3, role="hot", dash=True, width=1.8)
    f.text(wx + 40, y + 60, "次序反了：a0 最后剩下的是商，", 12, "t-hot", anchor="start", weight=650)
    f.text(wx + 40, y + 78, "可程序里最后写 a0 的是 addi", 12, "t-hot", anchor="start", weight=650)
    y0 = 252
    for k, (t, d) in enumerate((("WAW", "两条都写 a0，后写的那条必须是程序里靠后的那条"), ("结构 hazard", "同一个周期两条都要写寄存器堆，而写口只有一个"),
                                ("谁在等谁", "每个寄存器要多记一位：它的新值还没算好，用它的人得等"))):
        yy = y0 + k * 24
        f.pill(66, yy, t, role="hot" if k == 0 else "gold")
        f.text(124, yy, d, 12.5, "f-ink2", anchor="start")
    return f
