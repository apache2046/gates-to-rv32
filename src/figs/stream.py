"""第 stream 章（握手、FIFO 与仲裁）的手绘图。"""
from figlib import Fig
from reg import fig


@fig("st_wires")
def wires():
    f = Fig(860, 214)
    a = f.box(30, 30, 170, 150, "上游", "手里有数要送", role="comb", size=16)
    b = f.box(660, 30, 170, 150, "下游", "把数收下来", role="mem", size=16)
    for y, name, say, role, back in ((56, "valid", "我手里有一个数，data 上的值算数", "ctl", False),
                                     (106, "data", "数本身", "data", False),
                                     (156, "ready", "这个周期我收得下", "hot", True)):
        if back:
            f.wire((b.x, y), "h", a.x2, role=role, width=2.2)
        else:
            f.wire((a.x2, y), "h", b.x, role=role, bus=name == "data", width=2.2)
        f.text(214, y - 12, name, 13.5, f"t-{role}", mono=True, weight=700, anchor="start")
        f.text(280, y - 12, say, 12.8, "f-ink2", anchor="start")
    f.text(430, 200, "时钟沿到来时，valid 和 ready 都是 1，这个数就算交接了", 13, "f-ink", weight=650)
    return f


@fig("st_wait")
def wait():
    f = Fig(860, 236)
    f.group(12, 24, 404, 200, "规矩允许的", role="mem")
    v = f.box(44, 92, 120, 56, "valid", "上游决定", role="ctl", size=14.5, mono=True)
    r = f.box(264, 92, 120, 56, "ready", "下游决定", role="hot", size=14.5, mono=True)
    f.wire((v.x2, 106), "h", r.x, role="mem", width=2.4)
    f.text(214, 90, "可以看着它再定", 12.5, "t-mem", weight=650)
    f.wire((r.x, 136), "h", v.x2, role="hot", dash=True, width=1.8)
    f.text(214, 156, "不许看", 12.5, "t-hot", weight=650)
    f.text(214, 200, "只有一个方向在等，总有人先动", 12.8, "f-ink", weight=650)
    f.group(444, 24, 404, 200, "两边都等对方：死锁", role="hot")
    v = f.box(476, 92, 120, 56, "valid = 0", "", role="ctl", size=14, mono=True)
    r = f.box(696, 92, 120, 56, "ready = 0", "", role="hot", size=14, mono=True)
    f.wire((v.cx, v.y), "v", 70, "h", r.cx, "v", r.y, role="hot", width=2.2)
    f.wire((r.cx, r.y2), "v", 170, "h", v.cx, "v", v.y2, role="hot", width=2.2)
    f.text(646, 58, "“你先举 valid，我再给 ready”", 12.5, "t-hot", weight=650)
    f.text(646, 184, "“你先给 ready，我再举 valid”", 12.5, "t-hot", weight=650)
    f.text(646, 207, "谁都不肯先动，就永远不动", 12.8, "f-ink", weight=650)
    return f


@fig("st_regs")
def regs():
    f = Fig(880, 318)

    def panel(x, title, sub):
        f.group(x, 24, 278, 262, title, role="io")
        f.text(x + 139, 270, sub, 12.5, "f-ink", weight=650)
        f.text(x + 12, 73, "valid, data", 11.5, "f-ink2", mono=True, anchor="start")
        f.text(x + 12, 206, "ready", 11.5, "f-ink2", mono=True, anchor="start")

    # ── hsreg：去的方向有寄存器，回来的方向没有
    x = 8
    panel(x, "hsreg", "去的方向切断了，回来的没有")
    d = f.reg(x + 104, 62, 76, 46, "一格", role="seq", size=13.5)
    f.wire((x + 12, 85), "h", d.x, role="data", bus=True)
    f.wire((d.x2, 85), "h", x + 266, role="data", bus=True)
    g = f.box(x + 92, 204, 100, 36, "空着，或正被取走", role="ctl", size=11.5)
    f.wire((x + 266, 222), "h", g.x2, role="hot", width=2.4)
    f.wire((g.x, 222), "h", x + 12, role="hot", width=2.4)
    f.wire((x + 212, 85), "v", 150, "h", g.cx, "v", g.y, role="ctl", dash=True, width=1.4)
    f.dot(x + 212, 85, "ctl")
    f.text(x + 139, 252, "ready 直通", 12, "t-hot", weight=650)
    # ── skid：回来的方向有寄存器，去的方向没有
    x = 301
    panel(x, "skid", "回来的方向切断了，去的没有")
    m = f.mux(x + 190, 60, h=84, w=26, n=2, labels=["", ""])
    f.wire((x + 12, m["i"][0][1]), "h", x + 190, role="hot", width=2.8)
    k = f.reg(x + 88, 110, 76, 40, "备用格", role="seq", size=13)
    f.wire((x + 56, m["i"][0][1]), "v", k.cy, "h", k.x, role="data", width=1.6)
    f.dot(x + 56, m["i"][0][1], "data")
    f.wire((k.x2, k.cy), "h", x + 177, "v", m["i"][1][1], "h", x + 190, role="data", width=1.6)
    f.wire(m["o"], "h", x + 266, role="hot", width=2.8)
    f.text(x + 132, 50, "valid、data 直通", 12, "t-hot", weight=650)
    u = f.reg(x + 104, 200, 84, 44, "占用了没", role="seq", size=13)
    f.wire((x + 266, 222), "h", u.x2, role="ctl", width=1.8)
    f.wire((u.x, 222), "h", x + 12, role="ctl", width=1.8)
    f.wire((x + 203, m["s"][1]), "v", 176, "h", u.cx, "v", u.y, role="ctl", dash=True, width=1.4, arrow=False)
    # ── regslice：两个方向都有
    x = 594
    panel(x, "regslice", "两个方向都切断，要两格")
    m = f.mux(x + 118, 60, h=84, w=24, n=2, labels=["", ""])
    f.wire((x + 12, m["i"][0][1]), "h", x + 118, role="data", bus=True)
    s = f.reg(x + 36, 114, 66, 38, "第二格", role="seq", size=12.5)
    f.wire((x + 22, m["i"][0][1]), "v", s.cy, "h", s.x, role="data", width=1.6)
    f.dot(x + 22, m["i"][0][1], "data")
    f.wire((s.x2, s.cy), "h", x + 110, "v", m["i"][1][1], "h", x + 118, role="data", width=1.6)
    o = f.reg(x + 168, 80, 66, 44, "第一格", role="seq", size=12.5)
    f.wire(m["o"], "h", o.x, role="data", bus=True)
    f.wire((o.x2, 102), "h", x + 266, role="data", bus=True)
    u = f.reg(x + 104, 200, 84, 44, "有几个", role="seq", size=13)
    f.wire((x + 266, 222), "h", u.x2, role="ctl", width=1.8)
    f.wire((u.x, 222), "h", x + 12, role="ctl", width=1.8)
    f.text(440, 304, "红色：没有寄存器，一个周期之内从一头走到另一头", 12.8, "t-hot", weight=650)
    return f


@fig("st_fsm")
def fsm():
    f = Fig(860, 262)
    e = f.state(140, 122, "EMPTY", "0 个", r=40, role="io", start=True)
    b = f.state(430, 122, "BUSY", "1 个", r=40, role="mem")
    u = f.state(720, 122, "FULL", "2 个", r=40, role="hot")
    f.arc(e, b, "进一个", bend=0.2, role="data", size=12.5)
    f.arc(b, e, "只出不进", bend=0.2, role="ctl", size=12.5)
    f.arc(b, u, "只进不出", bend=0.2, role="data", size=12.5)
    f.arc(u, b, "出一个", bend=0.2, role="ctl", size=12.5)
    f.loop(b, "不进不出，或者一进一出", at="t", size=12.5)
    for s, x, i, o in ((e, 140, "1", "0"), (b, 430, "1", "1"), (u, 720, "0", "1")):
        f.text(x, 210, f"in_ready = {i}", 12.5, "f-ink", mono=True, weight=650)
        f.text(x, 230, f"out_valid = {o}", 12.5, "f-ink", mono=True, weight=650)
    return f


@fig("st_fifo")
def fifo():
    f = Fig(860, 402)
    rows = [("空", "io", ["", "", "", ""], 0b000, 0b000, "完全相同"),
            ("里面有 3 个", "mem", ["A5", "", "A3", "A4"], 0b101, 0b010, "101 − 010 = 011，差 3"),
            ("满", "hot", ["A5", "A6", "A3", "A4"], 0b110, 0b010, "低两位相同，最高位不同：差 4")]
    x0, cw = 250, 82
    for i, (name, role, vals, w, r, say) in enumerate(rows):
        y = 52 + i * 128
        f.text(24, y + 20, name, 16, "f-ink", weight=700, anchor="start")
        bs = f.cells(x0, y, [(v or " ", "mem" if v else "io") for v in vals], cw=cw, h=40, size=14)
        for k, b in enumerate(bs):
            f.text(b.x + 11, y + 32, str(k), 10, "f-dim", mono=True)
        for ptr, col, up, nm in ((r, "ctl", True, "rd_ptr"), (w, "data", False, "wr_ptr")):
            cx = bs[ptr & 3].cx
            if up:
                f.wire((cx, y - 22), "v", y - 1, role=col, width=2)
                f.text(cx, y - 32, nm, 12.5, f"t-{col}", mono=True, weight=700)
            else:
                f.wire((cx, y + 62), "v", y + 41, role=col, width=2)
                f.text(cx, y + 73, nm, 12.5, f"t-{col}", mono=True, weight=700)
        for k, (nm, ptr, col) in enumerate((("rd_ptr", r, "ctl"), ("wr_ptr", w, "data"))):
            yy = y - 6 + k * 26
            f.text(622, yy, f"{nm} =", 12.5, f"t-{col}", mono=True, weight=700, anchor="start")
            f.text(690, yy, f"{ptr >> 2}", 14.5, "t-hot", mono=True, weight=700, anchor="start")
            f.text(702, yy, f"{ptr & 3:02b}", 14.5, "f-ink", mono=True, weight=700, anchor="start")
        f.text(622, y + 48, say, 12.8, "f-ink", weight=650, anchor="start")
    f.text(128, 392, "", 12)
    f.text(740, 16, "多出来的那一位", 12, "t-hot", weight=650)
    f.wire((694, 22), "v", 34, role="hot", width=1.4)
    return f


@fig("st_sum")
def sumfirst():
    f = Fig(860, 304)
    i = f.box(30, 112, 96, 64, "fork2", "一份给两家", role="ctl", size=14, mono=True)
    f.wire((4, 144), "h", i.x, role="data", bus=True)
    q = f.group(230, 40, 250, 84, "FIFO：等着的那一路，深度 2", role="mem")
    f.cells(272, 66, [("01", "mem"), ("02", "mem")], cw=66, h=38, size=14)
    w = f.group(230, 170, 250, 84, "求和的那一路：要凑 4 个", role="comb")
    f.cells(250, 196, [("01", "comb"), ("02", "comb"), ("03", "comb"), ("?", "hot")], cw=52, h=38, size=14)
    f.wire((i.x2, 130), "h", 176, "v", 85, "h", 230, role="data", bus=True)
    f.wire((i.x2, 158), "h", 176, "v", 215, "h", 230, role="data", bus=True)
    m = f.mux(610, 102, h=84, w=34, n=2, labels=["", ""])
    f.wire((480, 85), "h", 560, "v", m["i"][0][1], "h", 610, role="data", bus=True)
    f.wire((480, 215), "h", 560, "v", m["i"][1][1], "h", 610, role="data", bus=True)
    f.wire(m["o"], "h", 704, role="data", bus=True)
    f.text(716, m["o"][1] - 9, "先要校验和，", 12.8, "f-ink", weight=650, anchor="start")
    f.text(716, m["o"][1] + 10, "再要数据", 12.8, "f-ink", weight=650, anchor="start")
    for x, y, n, s in ((640, 60, "①", "出口等校验和"), (356, 276, "②", "校验和等第 4 个字节"),
                       (104, 244, "③", "03 有一家没收，不能换 04"), (356, 20, "④", "FIFO 满了，等出口来取")):
        f.text(x, y, f"{n} {s}", 12.8, "t-hot", weight=650)
    f.text(716, 222, "① 等 ②，② 等 ③，", 12.8, "f-ink2", anchor="start")
    f.text(716, 242, "③ 等 ④，④ 又等 ①", 12.8, "f-ink2", anchor="start")
    return f


@fig("st_rr")
def rr():
    f = Fig(860, 268)
    x0, cw = 330, 62
    rows = [("谁在请求", "in_valid", "101101", None, "0、2、3、5 号有数要送"),
            ("上一次选了 2 号，它和它前面的盖住", "mask", "111000", None, "3 号到 5 号先轮"),
            ("先在露出来的里面找", "later", "101000", None, "两样都是 1 的留下"),
            ("取编号最小的那一个", "grant", "001000", 3, "3 号中选"),
            ("收下之后，下一次的盖法", "下一个 mask", "110000", None, "轮到 4 号、5 号")]
    for k in range(6):
        f.text(x0 + k * cw + cw / 2, 14, str(5 - k), 12, "f-ink2", mono=True, weight=700)
    for i, (say, name, bits, hot, note) in enumerate(rows):
        y = 26 + i * 48
        f.text(212, y + 16, say, 12.5, "f-ink2", anchor="end")
        f.text(224, y + 16, name, 12.5, "f-ink", mono=not name.startswith("下"), weight=700, anchor="start")
        cells = []
        for k, b in enumerate(bits):
            n = 5 - k
            role = "gold" if hot == n else ("mem" if b == "1" else "io")
            cells.append((b, role))
        f.cells(x0, y, cells, cw=cw, h=32, size=14)
        f.text(x0 + 6 * cw + 14, y + 16, note, 12.5, "f-ink2", anchor="start")
    return f


@fig("st_credit")
def credit():
    f = Fig(860, 270)
    t = f.box(24, 74, 150, 118, "", role="comb")
    f.text(99, 96, "发送端", 14.5, "f-ink", weight=700)
    f.text(99, 122, "名额还剩 left 个", 12.5, "f-ink2")
    f.text(99, 146, "发一个，减 1", 12.5, "f-ink2")
    f.text(99, 168, "还一个，加 1", 12.5, "f-ink2")
    r = f.box(610, 74, 226, 118, "", role="mem")
    f.text(723, 96, "接收端：8 格", 14.5, "f-ink", weight=700)
    f.cells(627, 118, [("", "gold")] * 3 + [("", "io")] * 5, cw=24, h=30, size=12)
    f.text(723, 170, "一定有空位，不用 ready", 12.5, "f-ink2")
    for y, role, name, back in ((104, "data", "valid、data", False), (164, "ctl", "credit：腾出了一格", True)):
        xs = [334, 466]
        if back:
            f.wire((610, y), "h", xs[1] + 44, role=role, width=2)
            f.wire((xs[1], y), "h", xs[0] + 44, role=role, width=2)
            f.wire((xs[0], y), "h", 174, role=role, width=2)
        else:
            f.wire((174, y), "h", xs[0], role=role, bus=True)
            f.wire((xs[0] + 44, y), "h", xs[1], role=role, bus=True)
            f.wire((xs[1] + 44, y), "h", 610, role=role, bus=True)
        for x in xs:
            f.reg(x, y - 17, 44, 34, "", role="seq")
        f.text(186, y - 13, name, 12.5, f"t-{role}", weight=650, anchor="start")
    f.wire((836, 133), "h", 858, role="data", bus=True)
    f.text(392, 58, "路上只有寄存器，没有握手", 12.8, "f-ink2")
    f.text(392, 222, "从发出一个，到它的名额回到手里，一共 8 个周期。", 13, "f-ink", weight=650)
    f.text(392, 244, "名额不到 8 个，手里就会空，线就会闲着。", 13, "f-ink", weight=650)
    return f
