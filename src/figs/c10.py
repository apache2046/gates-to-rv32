"""第 10 章的手绘图：单周期数据通路。同一套坐标画五个阶段，最后一张供交互部件高亮。"""
from figlib import Fig
from reg import fig


class DP:
    """The single-cycle datapath, drawn up to a given stage (1 … 5).

    Every wire sits in <g class="dp-w" data-w="name">, every block in <g class="dp-b" data-b="name">,
    so the page widget can light up what one instruction uses.
    """

    def __init__(self, stage: int, new: tuple[str, ...] = ()):
        self.f = Fig(980, 532)
        self.s = stage
        self.new = set(new)

    # ── helpers ──
    def w(self, name, start, *steps, role="data", dots=(), **kw):
        f = self.f
        f.raw(f'<g class="dp-w" data-w="{name}">')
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
            self.f.badge(box.x + 2, box.y + 2, "新", role="hot", r=9)
        return out

    def mux(self, name, x, y, h, labels, w=30, sel_top=False):
        """Multiplexer block with its input names written inside."""
        f = self.f
        m = self.b(name, lambda: f.mux(x, y, h=h, w=w, n=len(labels), labels=[""] * len(labels), sel_top=sel_top))
        for (ix, iy), lab in zip(m["i"], labels):
            f.text(ix + w / 2, iy, lab, 9.5, "t-ctl", weight=700, mono=not any(ord(c) > 255 for c in lab))
        return m

    def ctl(self, x, y, text, to=None):
        """A control signal from the decoder: purple pill with a short stub into the block."""
        f = self.f
        if to:
            f.line(x, y, to[0], to[1], role="ctl", width=1.3, dash=True)
        f.pill(x, y, text, role="ctl", size=10.5, mono=True)

    # ── the picture ──
    def draw(self):
        f, s = self.f, self.s
        # 取指
        pc = self.b("pc", lambda: f.reg(74, 238, 46, 44, "PC", role="seq", size=13, mono=True))
        imem = self.b("imem", lambda: f.box(156, 214, 96, 92, "指令", "存储器", role="mem", size=13))
        add4 = self.b("add4", lambda: f.adder(150, 150, 15))
        f.text(150, 180, "4", 12, "f-ink", mono=True, weight=700)
        self.w("pc", (120, 260), "h", 156, dots=[(134, 260)])
        self.w("pc", (134, 260), "v", 150, "h", 135)
        if s >= 4:
            pcm = self.mux("pcmux", 26, 226, 68, ["+4", "跳"], w=28, sel_top=True)
            self.w("pc4_pc", (165, 150), "h", 190, "v", 20, "h", 10, "v", pcm["i"][0][1], "h", 26, dots=[(190, 20)] if s >= 5 else [])
            self.w("pcnext", pcm["o"], "h", 74)
            self.w("target", (660, 281), "v", 508, "h", 18, "v", pcm["i"][1][1], "h", 26, dots=[(660, 281)])
        else:
            self.w("pc4_pc", (165, 150), "h", 190, "v", 20, "h", 40, "v", 260, "h", 74)
        # 指令的各个字段
        self.w("insn", (252, 260), "h", 276, dots=[(276, 260)])
        self.w("insn", (276, 260), "v", 70, "h", 320)
        dec = self.b("dec", lambda: f.box(320, 44, 120, 52, "译码器", "控制信号", role="ctl", size=13))
        regs = self.b("regs", lambda: f.box(330, 214, 120, 120, "寄存器堆", role="seq", size=13.5))
        for y, lab, nm in ((236, "rs1", "f_rs1"), (270, "rs2", "f_rs2"), (304, "rd", "f_rd")):
            self.w(nm, (276, y), "h", 330, dots=[(276, y)] if y != 260 else [])
            f.text(303, y - 8, lab, 9.5, "f-dim", mono=True)
        self.w("insn", (276, 260), "v", 304, arrow=False)
        self.ctl(390, 196, "reg_we", to=(390, 214))
        if s >= 2:
            self.w("insn", (276, 304), "v", 422, "h", 330, dots=[(276, 304)])
            self.b("imm", lambda: f.box(330, 400, 92, 44, "立即数生成", role="comb", size=12.5))
        # 执行
        alu = self.b("alu", lambda: f.alu(560, 206, w=76, h=150))
        self.ctl(602, 378, "alu_op", to=(602, 344))
        if s >= 4:
            am = self.mux("amux", 500, 212, 68, ["rs1", "pc", "0" if s >= 5 else ""], sel_top=True)
            self.w("rs1", (450, 244), "h", 470, "v", am["i"][0][1], "h", 500, dots=[(470, 244)])
            self.w("pc_a", (134, 260), "v", 486, "h", 491, "v", am["i"][1][1], "h", 500)
            self.w("alu_a", am["o"], "h", 545, "v", alu["a"][1], "h", 560)
            self.ctl(515, 194, "a_sel", to=(515, 218))
            cmp_ = self.b("cmp", lambda: f.box(560, 118, 90, 40, "比较器", role="comb", size=12.5))
            self.w("cmp_in", (470, 244), "v", 130, "h", 560)
            self.w("cmp_in", (462, 300), "v", 146, "h", 560)
            self.w("take", (605, 118), "v", 106, "h", 40, "v", 231, role="ctl")
            f.text(330, 116, "take = jump | (branch & cond)", 10.5, "t-ctl", mono=True, weight=600)
        else:
            self.w("rs1", (450, 244), "h", 540, "v", alu["a"][1], "h", 560)
        if s >= 2:
            bm = self.mux("bmux", 500, 292, 56, ["rs2", "imm"])
            self.w("rs2", (450, 300), "h", 476, "v", bm["i"][0][1], "h", 500, dots=[(462, 300)] if s >= 3 else [])
            self.w("imm", (422, 422), "h", 484, "v", bm["i"][1][1], "h", 500)
            self.w("alu_b", bm["o"], "h", 545, "v", alu["b"][1], "h", 560)
            self.ctl(515, 368, "b_sel", to=(515, 343))
        else:
            self.w("rs2", (450, 300), "h", 540, "v", alu["b"][1], "h", 560)
        # 访存与写回
        if s >= 3:
            dm = self.b("dmem", lambda: f.box(720, 236, 120, 120, "数据", "存储器", role="mem", size=13))
            self.w("alu_dmem", (636, 281), "h", 720, dots=[(660, 281)] if s < 4 else [])
            self.w("rs2_dmem", (462, 300), "v", 392, "h", 700, "v", 330, "h", 720)
            f.text(708, 272, "地址", 9.5, "f-dim")
            f.text(708, 322, "数据", 9.5, "f-dim")
            self.ctl(780, 216, "mem_we", to=(780, 236))
            wm = self.mux("wbmux", 900, 232, 92, ["alu", "mem", "pc+4" if s >= 5 else ""], w=36, sel_top=True)
            self.w("alu_wb", (660, 281), "v", 196, "h", 872, "v", wm["i"][0][1], "h", 900)
            self.w("dmem_wb", (840, 300), "h", 860, "v", wm["i"][1][1], "h", 900)
            if s >= 5:
                self.w("pc4_wb", (190, 20), "h", 884, "v", wm["i"][2][1], "h", 900)
            self.w("wb", wm["o"], "h", 958, "v", 462, "h", 436, "v", 334)
            self.ctl(918, 212, "wb_sel", to=(918, 238))
        else:
            self.w("wb", (636, 281), "h", 958, "v", 462, "h", 436, "v", 334)
        # 文字标注
        f.text(462, 236, "rs1 的值", 9.5, "f-dim", anchor="start") if s < 4 else None
        f.text(648, 272, "结果", 9.5, "f-dim", anchor="start")
        f.text(670, 472, "写回 rd", 10.5, "f-ink2")
        return f


def _fig(stage, new=()):
    return DP(stage, new).draw()


@fig("c10_dp1")
def dp1():
    return _fig(1)


@fig("c10_dp2")
def dp2():
    return _fig(2, ("imm", "bmux"))


@fig("c10_dp3")
def dp3():
    return _fig(3, ("dmem", "wbmux"))


@fig("c10_dp4")
def dp4():
    return _fig(4, ("pcmux", "amux", "cmp"))


@fig("c10_datapath")
def datapath():
    return _fig(5)


@fig("c10_cycle")
def cycle():
    """One clock period of the single-cycle CPU: everything combinational has to settle before the next edge."""
    f = Fig(800, 214)
    x0, x1 = 70, 730
    f.line(x0, 50, x0, 170, role="seq", width=1.6, dash=True)
    f.line(x1, 50, x1, 170, role="seq", width=1.6, dash=True)
    f.text(x0, 36, "时钟沿：PC 更新", 11.5, "t-seq", weight=650)
    f.text(x1, 36, "时钟沿：写寄存器、写存储器、PC 再更新", 11.5, "t-seq", weight=650, anchor="end")
    segs = [("取指", "读指令存储器", "mem", 150), ("译码 + 读寄存器", "", "seq", 130), ("ALU", "加法、移位", "comb", 150), ("访存", "读数据存储器", "mem", 150), ("写回选择", "", "ctl", 66)]
    x = x0 + 7
    for name, sub, role, w in segs:
        f.box(x, 84, w - 4, 46, name, sub or None, role=role, size=12.5)
        x += w
    f.brace(x0 + 7, x1 - 7, 144, "这些延迟加起来，必须小于一个时钟周期", up=False, role="hot", size=12)
    f.text(400, 196, "最慢的指令（取数：五段全走一遍）决定了所有指令的时钟周期", 12, "f-ink2")
    return f
