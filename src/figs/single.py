"""《单周期处理器》（single）的手绘图。

DP 用同一套坐标画数据通路的五个阶段；第 5 阶段加 live=True 就是交互部件里的那一张：
每根线包在 <g class="dp-w" data-w="名字">，每个部件包在 <g class="dp-b" data-b="名字">，数值标签是 <g class="dp-v" data-v="名字">。
"""
from figlib import Fig
from reg import fig


class DP:
    """单周期数据通路。stage = 1 … 5；new 是这一步新加的部件和线的名字，画得重一些。"""

    def __init__(self, stage: int, new: tuple[str, ...] = (), live: bool = False):
        self.f = Fig(860, 540 if stage > 1 else 440)
        self.s = stage
        self.new = set(new)
        self.live = live

    # ── 小工具 ──
    def w(self, name, start, *steps, role="data", dots=(), **kw):
        f = self.f
        f.raw(f'<g class="dp-w" data-w="{name}">')
        if name in self.new:
            kw.setdefault("width", 2.6)
        elif self.new:
            kw.setdefault("width", 1.4)
        f.wire(start, *steps, role=role, **kw)
        for d in dots:
            f.dot(d[0], d[1], role)
        f.raw("</g>")

    def b(self, name, draw):
        self.f.raw(f'<g class="dp-b" data-b="{name}">')
        out = draw()
        self.f.raw("</g>")
        if name in self.new:
            box = out["box"] if isinstance(out, dict) else out
            self.f.badge(box.x + 1, box.y + 1, "新", role="hot", r=10)
        return out

    def titled(self, x, y, w, h, role, texts):
        """方框，里面的字放在指定的位置（交互部件里要和方框一起变淡，所以画在同一个组里）。"""
        box = self.f.box(x, y, w, h, "", role=role)
        for tx, ty, s, size, cls, anchor in texts:
            self.f.text(tx, ty, s, size, cls, anchor=anchor, weight=650 if cls == "f-ink" else None)
        return box

    def mux(self, name, x, y, h, labels, w=30, sel_top=False):
        f = self.f
        m = self.b(name, lambda: f.mux(x, y, h=h, w=w, n=len(labels), labels=[""] * len(labels), sel_top=sel_top))
        for (ix, iy), lab in zip(m["i"], labels):
            f.text(ix + w / 2, iy, lab, 11, "t-ctl", weight=700, mono=lab.isascii())
        return m

    def ctl(self, name, x, y, to):
        """译码器给出的控制信号：紫色标签，虚线接到它管的地方。"""
        f = self.f
        f.raw(f'<g class="dp-c" data-c="{name}">')
        f.line(x, y, to[0], to[1], role="ctl", width=1.3, dash=True)
        f.pill(x, y, name, role="ctl", size=11, mono=True)
        f.raw("</g>")

    def val(self, name, x, y, w, anchor="middle"):
        """交互部件用的数值标签：先占好位置，内容由部件填。"""
        if not self.live:
            return
        x0 = x - w / 2 if anchor == "middle" else x if anchor == "start" else x - w
        self.f.raw(f'<g class="dp-v" data-v="{name}" data-a="{anchor}"><rect x="{x0:g}" y="{y - 9:g}" width="{w:g}" height="18" rx="4" class="b-paper"/>'
                   f'<text x="{x:g}" y="{y:g}" dy=".35em" font-size="11.5" text-anchor="{anchor}" class="f-ink m" font-weight="700"></text></g>')

    # ── 整张图 ──
    def draw(self):
        f, s = self.f, self.s
        # 取指
        pc = self.b("pc", lambda: f.reg(76, 246, 46, 52, "PC", role="seq", size=13, mono=True))
        self.b("imem", lambda: f.box(150, 226, 88, 92, "指令", "存储器", role="mem", size=13))
        self.b("add4", lambda: f.adder(152, 168, 15))
        f.text(152, 196, "4", 12, "f-ink", mono=True, weight=700)
        self.w("pc", (122, 272), "h", 150, dots=[(136, 272)])
        self.w("pc_4", (136, 272), "v", 168, "h", 137)
        if s >= 4:
            pm = self.mux("pcmux", 24, 238, 68, ["+4", "跳"], w=28, sel_top=True)
            self.w("pc4_p", (167, 168), "h", 188, "v", 22, "h", 10, "v", pm["i"][0][1], "h", 24, dots=[(188, 22)] if s >= 5 else [])
            self.w("pcnext", pm["o"], "h", 76)
            self.w("alu_p", (650, 289), "v", 522, "h", 12, "v", pm["i"][1][1], "h", 24, dots=[(650, 289)])
        else:
            self.w("pc4_p", (167, 168), "h", 188, "v", 22, "h", 40, "v", 272, "h", 76)
        # 指令的各个字段
        self.w("insn", (238, 272), "h", 262, dots=[(262, 272)], arrow=False)
        self.w("insn_d", (262, 272), "v", 74, "h", 300)
        self.b("dec", lambda: f.box(300, 48, 132, 52, "译码器", "给出控制信号", role="ctl", size=13))
        self.b("regs", lambda: self.titled(312, 222, 112, 120, "seq", [(368, 278, "寄存器堆", 13.5, "f-ink", "middle")]))
        for y, lab, nm in ((246, "rs1", "f_rs1"), (284, "rs2", "f_rs2"), (322, "rd", "f_rd")):
            self.w(nm, (262, y), "h", 312, dots=[(262, y)])
            f.text(286, y - 9, lab, 11, "f-dim", mono=True)
        self.w("insn", (262, 272), "v", 322, arrow=False)
        self.ctl("reg_we", 368, 202, (368, 222))
        if s >= 2:
            self.w("insn_i", (262, 322), "v", 454, "h", 312)
            self.b("imm", lambda: f.box(312, 432, 92, 44, "立即数生成", role="comb", size=12.5))
        # 执行
        alu = self.b("alu", lambda: f.alu(548, 214, w=74, h=150))
        self.ctl("alu_op", 588, 386, (588, 352))
        if s >= 4:
            am = self.mux("amux", 486, 216, 68, ["rs1", "pc", "0" if s >= 5 else ""], sel_top=True)
            self.w("rs1", (424, 246), "h", 466, arrow=False)
            self.w("rs1_a", (466, 246), "v", am["i"][0][1], "h", 486, dots=[(466, 246)])
            self.w("pc_a", (136, 272), "v", 490, "h", 476, "v", am["i"][1][1], "h", 486)
            self.w("alu_a", am["o"], "h", 532, "v", alu["a"][1], "h", 548)
            self.ctl("a_sel", 505, 194, (501, 220))
            self.b("cmp", lambda: f.box(548, 128, 92, 40, "比较器", role="comb", size=12.5))
            self.w("rs1_c", (466, 246), "v", 138, "h", 548)
            self.w("rs2_c", (440, 310), "v", 158, "h", 548)
            self.w("take", (594, 128), "v", 114, "h", 38, "v", 242, role="ctl")
            if not self.live:
                f.text(446, 126, "take：要不要跳", 11, "t-ctl", weight=600)
        else:
            self.w("rs1", (424, 246), "h", 532, "v", alu["a"][1], "h", 548)
        if s >= 2:
            bm = self.mux("bmux", 486, 306, 56, ["rs2", "imm"])
            self.w("rs2", (424, 310), "h", 440, arrow=False)
            self.w("rs2_b", (440, 310), "h", 452, "v", bm["i"][0][1], "h", 486, dots=[(440, 310)] if s >= 3 else [])
            self.w("imm", (404, 454), "h", 462, "v", bm["i"][1][1], "h", 486)
            self.w("alu_b", bm["o"], "h", 532, "v", alu["b"][1], "h", 548)
            self.ctl("b_sel", 512, 384, (501, 357))
        else:
            self.w("rs2", (424, 310), "h", 532, "v", alu["b"][1], "h", 548)
        # 访存与写回
        if s >= 3:
            self.b("dmem", lambda: self.titled(676, 236, 96, 124, "mem", [
                (724, 254, "数据存储器", 13, "f-ink", "middle"), (681, 289, "地址", 11, "f-dim", "start"),
                (681, 338, "写入", 11, "f-dim", "start"), (767, 286, "读出", 11, "f-dim", "end")]))
            self.w("alu_m", (622, 289), "h", 676, dots=[(650, 289)] if s < 4 else [])
            self.w("rs2_d", (440, 310), "v", 406, "h", 664, "v", 338, "h", 676)
            self.ctl("mem_we", 724, 216, (724, 236))
            wm = self.mux("wbmux", 796, 240, 92, ["alu", "mem", "+4" if s >= 5 else ""], w=36, sel_top=True)
            self.w("alu_w", (650, 289), "v", 196, "h", 780, "v", wm["i"][0][1], "h", 796)
            self.w("dmem_wb", (772, wm["i"][1][1]), "h", 796)
            if s >= 5:
                self.w("pc4_w", (188, 22), "h", 788, "v", wm["i"][2][1], "h", 796)
            self.w("wb", wm["o"], "h", 848, "v", 506, "h", 414, "v", 342)
            self.ctl("wb_sel", 822, 214, (814, 246))
        else:
            self.w("wb", (622, 289), "h", 700, "v", 506 if s > 1 else 416, "h", 414, "v", 342)
        if not self.live:
            f.text(740 if s >= 3 else 640, 495 if s > 1 else 405, "写回 rd", 11.5, "f-ink2")
        # 交互部件的数值标签
        self.val("pc", 99, 313, 60)
        self.val("next", 99, 332, 118)
        self.val("take", 446, 127, 90)
        self.val("rs1", 420, 246, 84, "end")
        self.val("rs2", 420, 310, 84, "end")
        self.val("imm", 358, 487, 92)
        self.val("aluop", 584, 262, 56)
        self.val("aluy", 586, 316, 60)
        self.val("mem", 724, 316, 88)
        self.val("wb", 610, 493, 190)
        return f


@fig("single_dp1")
def dp1():
    return DP(1).draw()


@fig("single_dp2")
def dp2():
    return DP(2, ("imm", "bmux", "insn_i", "alu_b")).draw()


@fig("single_dp3")
def dp3():
    return DP(3, ("dmem", "wbmux", "alu_m", "rs2_d", "alu_w", "dmem_wb")).draw()


@fig("single_dp4")
def dp4():
    return DP(4, ("pcmux", "amux", "cmp", "pc_a", "rs1_c", "rs2_c", "take", "alu_p", "pcnext")).draw()


@fig("single_dp5")
def dp5():
    return DP(5, ("pc4_w",)).draw()


@fig("single_live")
def live():
    """交互部件用的一张：完整的数据通路，带数值标签。由 gens/single.py 放进页面，不直接当图用。"""
    return DP(5, live=True).draw()


@fig("single_loop")
def loop():
    """状态在时钟沿上更新，两个沿之间由组合逻辑算出下一个状态。"""
    f = Fig(780, 250)
    f.group(24, 28, 216, 186, "状态", role="seq")
    pc = f.reg(48, 52, 168, 40, "PC", role="seq")
    rg = f.reg(48, 104, 168, 40, "32 个寄存器", role="seq")
    f.reg(48, 156, 168, 40, "存储器", role="mem")
    c = f.box(326, 52, 316, 144, "", role="comb")
    f.text(484, 84, "一大片组合逻辑", 15, weight=650)
    f.text(484, 124, "取指 · 译码 · 读寄存器 · 运算 · 访存 · 选结果", 12.5, "f-ink2")
    f.text(484, 158, "根据现在的状态，算出这条指令做完以后的状态", 12, "f-dim")
    f.wire((240, 124), "h", 326, role="data", bus=True)
    f.text(283, 108, "现在的状态", 11.5, "f-ink2")
    f.wire((642, 124), "h", 708, "v", 234, "h", 132, "v", 216, role="data", bus=True)
    f.text(706, 70, "下一个状态", 11.5, "f-ink2")
    f.text(706, 86, "（在时钟沿装入）", 11, "f-dim")
    return f


@fig("single_lsu")
def lsu():
    """存数和取数时，字节在 4 条通道上怎样走。数值取自 step3.s 的运行。"""
    f = Fig(860, 330)
    cw = 58
    # 左：sb
    f.text(30, 22, "存数：sb t2, 1(t0)，t2 = 0x12，地址 0x201", 13.5, weight=650, anchor="start")
    x = 108
    for k in range(4):
        f.text(x + cw * k + cw / 2, 50, f"第 {3 - k} 字节", 11, "f-dim")
    rows = [("rs2", [("00", "io"), ("00", "io"), ("00", "io"), ("12", "data")], 64),
            ("wdata", [("12", "data")] * 4, 118),
            ("wstrb", [("0", "io"), ("0", "io"), ("1", "ctl"), ("0", "io")], 172),
            ("原来", [("ff", "mem")] * 4, 226),
            ("写完", [("ff", "mem"), ("ff", "mem"), ("12", "data"), ("ff", "mem")], 280)]
    for lab, vals, y in rows:
        f.text(98, y + 15, lab, 12, "f-ink", anchor="end", mono=lab.isascii(), weight=650)
        f.cells(x, y, vals, cw=cw, h=30)
    f.wire((x + cw * 3.5, 94), "v", 116, role="data")
    for k in range(3):
        f.wire((x + cw * 3.5, 104), "h", x + cw * (k + .5), "v", 116, role="data", width=1.3)
    f.text(x + 4 * cw + 14, 133, "每条通道", 11, "f-ink2", anchor="start")
    f.text(x + 4 * cw + 14, 148, "都复制一份", 11, "f-ink2", anchor="start")
    f.text(x + 4 * cw + 14, 187, "只写第 1 条", 11, "t-ctl", anchor="start")
    f.wire((x + cw * 2.5, 256), "v", 278, role="data")
    # 右：lb
    f.line(442, 14, 442, 320, role="io", width=1, dash=True)
    f.text(462, 22, "取数：lb a2, 3(t0)，地址 0x203", 13.5, weight=650, anchor="start")
    x2 = 540
    for k in range(4):
        f.text(x2 + cw * k + cw / 2, 50, f"第 {3 - k} 字节", 11, "f-dim")
    f.text(530, 79, "读出的字", 12, "f-ink", anchor="end", weight=650)
    f.cells(x2, 64, [("f8", "data"), ("01", "mem"), ("12", "mem"), ("ff", "mem")], cw=cw, h=30)
    f.text(530, 161, "右移 24 位", 12, "f-ink", anchor="end", weight=650)
    f.cells(x2, 146, [("00", "io"), ("00", "io"), ("00", "io"), ("f8", "data")], cw=cw, h=30)
    f.wire((x2 + cw * .5, 94), "v", 120, "h", x2 + cw * 3.5, "v", 144, role="data")
    f.text(x2 + cw * 2, 110, "要的字节落到最低位", 11, "f-ink2")
    f.text(530, 243, "lb", 12, "f-ink", anchor="end", weight=650, mono=True)
    f.cells(x2, 228, [("ff", "hot"), ("ff", "hot"), ("ff", "hot"), ("f8", "data")], cw=cw, h=30)
    f.text(530, 295, "lbu", 12, "f-ink", anchor="end", weight=650, mono=True)
    f.cells(x2, 280, [("00", "io"), ("00", "io"), ("00", "io"), ("f8", "data")], cw=cw, h=30)
    f.wire((x2 + cw * 3.5, 176), "v", 226, role="data")
    f.text(x2 + cw * 1.5, 204, "高位补符号位（f8 的最高位是 1）", 11, "t-hot")
    f.text(x2 + cw * 1.5, 269, "高位补 0", 11, "f-ink2")
    return f


@fig("single_twoways")
def twoways():
    """同一张控制信号表，两种读法。"""
    f = Fig(840, 366)
    x, y, rh = 150, 60, 28
    cols = ["reg_we", "a_sel", "b_sel", "alu_op", "wb_sel", "mem_we", "branch", "jump"]
    cw = [76, 66, 66, 72, 72, 76, 72, 62]
    rows = [("寄存器运算", ["1", "rs1", "rs2", "照抄", "alu", "0", "0", "0"]),
            ("常数运算", ["1", "rs1", "imm", "照抄", "alu", "0", "0", "0"]),
            ("取数", ["1", "rs1", "imm", "加", "mem", "0", "0", "0"]),
            ("存数", ["0", "rs1", "imm", "加", "–", "1", "0", "0"]),
            ("条件分支", ["0", "pc", "imm", "加", "–", "0", "1", "0"]),
            ("jal", ["1", "pc", "imm", "加", "pc+4", "0", "0", "1"]),
            ("jalr", ["1", "rs1", "imm", "加", "pc+4", "0", "0", "1"]),
            ("lui", ["1", "0", "imm", "加", "alu", "0", "0", "0"]),
            ("auipc", ["1", "pc", "imm", "加", "alu", "0", "0", "0"])]
    cx = x
    for c, w in zip(cols, cw):
        f.text(cx + w / 2, y - 12, c, 11.5, "f-ink2", mono=True, weight=650)
        cx += w
    for i, (name, vals) in enumerate(rows):
        yy = y + i * rh
        f.text(x - 12, yy + rh / 2, name, 12.5, "f-ink", anchor="end", weight=600, mono=name.isascii())
        cx = x
        for j, (v, w) in enumerate(zip(vals, cw)):
            role = "comb" if i == 3 else "ctl" if j == 0 else None
            f.rect(cx, yy, w, rh, f"f-{role}" if role else "f-paper", 0, 'stroke-width="1"')
            f.text(cx + w / 2, yy + rh / 2, v, 12, "f-ink", mono=v.isascii(), weight=650 if role else None)
            cx += w
    f.rect(x, y + 3 * rh, sum(cw), rh, "b-none s-comb", 4, 'stroke-width="2.4"')
    f.rect(x, y, cw[0], rh * len(rows), "b-none s-ctl", 4, 'stroke-width="2.4"')
    f.wire((x + sum(cw) + 34, y + 3.5 * rh), "h", x + sum(cw) + 4, role="comb")
    f.text(x + sum(cw) + 40, y + 3.5 * rh, "①", 15, "t-comb", anchor="start", weight=700)
    f.wire((x + cw[0] / 2, y + 9 * rh + 24), "v", y + 9 * rh + 3, role="ctl")
    f.text(x + cw[0] / 2, y + 9 * rh + 38, "②", 15, "t-ctl", weight=700)
    f.text(x + cw[0] + 8, y + 9 * rh + 22, "① 大 case：每个分支写一行，“存数指令，每个信号各是多少”", 12.5, "t-comb", anchor="start", weight=600)
    f.text(x + cw[0] + 8, y + 9 * rh + 42, "② 按位方程：每个式子写一列，“reg_we，哪几类指令是 1”", 12.5, "t-ctl", anchor="start", weight=600)
    return f


@fig("single_ports")
def ports():
    """一个周期要读两次存储器：三种接法。"""
    f = Fig(860, 268)

    def core(x):
        f.box(x, 92, 92, 88, "处理器", role="comb", size=13.5)
        f.text(x + 86, 112, "取指", 11, "f-dim", anchor="end")
        f.text(x + 86, 160, "访存", 11, "f-dim", anchor="end")

    f.text(136, 24, "两片存储器", 14, weight=650)
    f.text(136, 44, "哈佛结构", 12, "f-ink2")
    core(24)
    f.box(176, 70, 84, 50, "指令", "存储器", role="mem", size=12.5)
    f.box(176, 150, 84, 50, "数据", "存储器", role="mem", size=12.5)
    f.wire((116, 112), "h", 146, "v", 95, "h", 174, role="data", both=True)
    f.wire((116, 160), "h", 146, "v", 175, "h", 174, role="data", both=True)
    f.text(136, 232, "两边互不相干，", 12, "f-ink2")
    f.text(136, 250, "程序却不能当数据读写", 12, "f-ink2")

    f.text(430, 24, "一片，两个读口", 14, weight=650)
    f.text(430, 44, "这一章的测试台", 12, "f-ink2")
    core(318)
    f.box(470, 70, 84, 130, "存储器", "指令和数据", role="mem", size=12.5)
    f.wire((410, 112), "h", 468, role="data", both=True)
    f.wire((410, 160), "h", 468, role="data", both=True)
    f.text(430, 232, "程序就是数据，两样都能读", 12, "f-ink2")
    f.text(430, 250, "端口多一个，存储器贵一截", 12, "f-ink2")

    f.text(724, 24, "一片，一个口", 14, weight=650)
    f.text(724, 44, "冯·诺依曼结构", 12, "f-ink2")
    core(612)
    f.box(764, 92, 76, 88, "存储器", role="mem", size=12.5)
    f.wire((704, 112), "h", 728, "v", 136, "h", 762, role="hot")
    f.wire((704, 160), "h", 728, "v", 136, arrow=False, role="hot")
    f.dot(728, 136, "hot")
    f.text(724, 232, "最便宜，但一个周期只能", 12, "f-ink2")
    f.text(724, 250, "访问一次：单周期做不到", 12, "f-ink2")
    f.line(290, 14, 290, 256, role="io", width=1, dash=True)
    f.line(584, 14, 584, 256, role="io", width=1, dash=True)
    return f


@fig("single_syncread")
def syncread():
    """同步读的存储器晚一个周期给出指令。"""
    f = Fig(780, 214)
    x, c = 150, 96
    f.wave(x, 26, "pppppp", cell=c, name="clk", role="seq")
    f.wave(x, 66, "======", cell=c, name="pc", labels=["0", "4", "8", "12", "16", "20"], role="seq")
    f.wave(x, 106, "======", cell=c, name="异步读给出", labels=["第 0 条", "第 1 条", "第 2 条", "第 3 条", "第 4 条", "第 5 条"], role="data")
    f.wave(x, 146, "x=====", cell=c, name="同步读给出", labels=["第 0 条", "第 1 条", "第 2 条", "第 3 条", "第 4 条"], role="hot")
    f.rect(x + c, 60, c, 112, "b-none s-gold", 6, 'stroke-width="1.6" stroke-dasharray="5 4"')
    f.text(x + 1.5 * c, 192, "pc 已经是 4，手里的却是第 0 条指令", 12.5, "t-gold", weight=650)
    return f
