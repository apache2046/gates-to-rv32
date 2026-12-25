"""《多周期处理器》（multi）的手绘图。

MDP 画多周期的数据通路，画法和单周期那一章相同（线、部件、数值标签各有名字，live=True 给交互部件用）。
"""
from figlib import Fig
from figs.single import DP
from reg import fig


class MDP(DP):
    def __init__(self, live: bool = False):
        self.f = Fig(860, 516)
        self.s, self.new, self.live = 5, set(), live

    def draw(self):
        f = self.f
        # ── 取指、访存：一个存储器，一个口 ──
        self.b("pc", lambda: f.reg(40, 210, 46, 52, "PC", role="seq", size=13, mono=True))
        am = self.mux("amx", 124, 196, 80, ["pc", "a"])
        self.w("pc_m", (86, 236), "h", 106, "v", am["i"][0][1], "h", 124)
        self.b("mem", lambda: self.titled(176, 170, 112, 150, "mem", [
            (232, 190, "存储器", 13.5, "f-ink", "middle"), (232, 208, "指令和数据", 11.5, "f-ink2", "middle"), (182, 237, "地址", 11, "f-dim", "start"),
            (182, 296, "写入", 11, "f-dim", "start"), (282, 237, "读出", 11, "f-dim", "end")]))
        self.w("addr", am["o"], "h", 176)
        self.w("m_ir", (288, 236), "h", 330, dots=[(302, 236)])
        self.b("ir", lambda: f.reg(330, 210, 46, 52, "ir", role="seq", size=13, mono=True))
        # ── 状态机、译码器 ──
        self.b("fsm", lambda: self.titled(170, 34, 150, 52, "ctl", [(245, 51 if not self.live else 48, "状态机", 13.5, "f-ink", "middle")]
                                          + ([] if self.live else [(245, 70, "现在做到哪一步", 11.5, "f-ink2", "middle")])))
        self.b("dec", lambda: f.box(420, 46, 118, 52, "译码器", "这是哪一类指令", role="ctl", size=13.5))
        self.w("kind", (420, 58), "h", 320, role="ctl")
        for nm, x, y1, y2, lab, lx in (("valid", 200, 86, 170, "valid", 178), ("ready", 264, 170, 86, "ready", 287)):
            self.w(nm, (x, y1), "v", y2, role="ctl")
            f.text(lx, 146, lab, 11, "t-ctl", weight=650, mono=True)
        # ── 指令的各个字段 ──
        self.w("ir_t", (376, 236), "h", 392, arrow=False)
        self.w("ir_dec", (392, 236), "v", 74, "h", 420, dots=[(392, 236)])
        rm = self.mux("rmx", 408, 176, 60, ["", ""], w=24)
        f.text(399, 164, "rs1 / rs2", 11, "f-dim", mono=True, anchor="start")
        self.w("m_rs1", (302, 236), "v", rm["i"][0][1], "h", 408)
        self.w("ir_rs2", (392, 236), "v", rm["i"][1][1], "h", 408)
        self.w("ir_rd", (392, 236), "v", 290, "h", 450)
        f.text(436, 281, "rd", 11, "f-dim", mono=True)
        self.w("ir_imm", (392, 290), "v", 372, "h", 478, dots=[(392, 290)])
        self.b("regs", lambda: self.titled(450, 186, 104, 120, "seq", [(502, 252 if not self.live else 268, "寄存器堆", 13.5, "f-ink", "middle"),
                                                                       (502, 270 if not self.live else 286, "只有一个读口", 11.5, "f-ink2", "middle")]))
        self.w("raddr", rm["o"], "h", 450)
        self.b("imm", lambda: f.box(478, 353, 84, 38, "立即数生成", role="comb", size=12.5))
        # ── 第一个操作数 a ──
        self.w("rs_t", (554, 236), "h", 570, arrow=False, dots=[(570, 236)])
        xm = self.mux("xmx", 588, 206, 60, ["rs", "alu"], w=28)
        self.w("rs_a", (570, 236), "v", xm["i"][0][1], "h", 588)
        self.b("a", lambda: f.reg(630, 210, 40, 52, "a", role="seq", size=13, mono=True))
        self.w("a_in", xm["o"], "h", 630)
        self.w("a_t", (670, 236), "h", 684, arrow=False, dots=[(684, 236)])
        # ── ALU 和它的两个选择器 ──
        ma = self.mux("amux", 702, 160, 84, ["pc", "a", "0"])
        mb = self.mux("bmux", 702, 276, 84, ["rs", "imm", "4"])
        alu = self.b("alu", lambda: f.alu(752, 178, w=66, h=164))
        self.w("pc_alu", (98, 236), "v", 116, "h", 690, "v", ma["i"][0][1], "h", 702, dots=[(98, 236)])
        self.w("a_alu", (684, 236), "v", ma["i"][1][1], "h", 702)
        self.w("rs_alu", (570, 236), "v", mb["i"][0][1], "h", 702)
        self.w("imm_alu", (562, 372), "h", 676, "v", mb["i"][1][1], "h", 702)
        self.w("alu_a", ma["o"], "h", 742, "v", alu["a"][1], "h", 752)
        self.w("alu_b", mb["o"], "h", 742, "v", alu["b"][1], "h", 752)
        # ── 结果去哪里 ──
        self.w("y_t", (818, 260), "h", 838, arrow=False, dots=[(838, 260)])
        self.w("y_a", (838, 260), "v", 136, "h", 579, "v", xm["i"][1][1], "h", 588)
        self.w("y_pc", (838, 260), "v", 478, "h", 20, "v", 236, "h", 40)
        wm = self.mux("wmx", 410, 386, 62, ["mem", "alu"], w=32)
        self.w("m_wb", (302, 236), "v", wm["i"][0][1], "h", 410)
        self.w("y_wb", (394, 478), "v", wm["i"][1][1], "h", 410, dots=[(394, 478)])
        self.w("wb", wm["o"], "h", 464, "v", 306)
        self.w("rs_m", (570, 297), "v", 460, "h", 160, "v", 296, "h", 176, dots=[(570, 297)])
        self.w("a_m", (684, 236), "v", 500, "h", 110, "v", am["i"][1][1], "h", 124)
        self.w("cmp", (785, 194), "v", 104, role="ctl")
        self.b("take", lambda: f.reg(759, 56, 52, 48, "take", role="seq", size=12.5, mono=True))
        self.w("take", (785, 56), "v", 18, "h", 300, "v", 34, role="ctl")
        # ── 交互部件的数值标签 ──
        self.val("state", 245, 69, 70)
        self.val("pc", 63, 276, 60)
        self.val("maddr", 232, 253, 70)
        self.val("mdata", 232, 335, 100)
        self.val("rs", 550, 236, 84, "end")
        self.val("a", 650, 276, 60)
        self.val("imm", 520, 404, 70)
        self.val("aluop", 784, 236, 40)
        self.val("aluy", 786, 284, 56)
        self.val("wb", 512, 327, 90)
        self.val("take", 785, 118, 60)
        return f


@fig("multi_dp")
def dp():
    return MDP().draw()


@fig("multi_live")
def live():
    """交互部件用的一张，由 gens/multi.py 放进页面，不直接当图用。"""
    return MDP(live=True).draw()


@fig("multi_states")
def states():
    """五个状态，和从一个走到另一个的条件。"""
    f = Fig(820, 356)
    fe = f.state(96, 178, "FETCH", "取指", r=38, role="mem", start=False)
    de = f.state(286, 178, "DECODE", "读 rs1", r=38, role="ctl")
    ex = f.state(476, 178, "EXEC", "用 ALU", r=38, role="comb")
    me = f.state(690, 92, "MEM", "访存", r=38, role="mem")
    br = f.state(690, 264, "BRANCH", "改 PC", r=38, role="comb")
    f.arc(fe, de, "ready = 1", bend=0)
    f.arc(de, ex, "", bend=0)
    f.arc(ex, me, "", bend=0.04)
    f.arc(ex, br, "", bend=-0.04)
    f.arc(ex, fe, "", bend=0.2)
    f.text(556, 112, "取数、存数", 12, "f-ink2", weight=600)
    f.text(566, 252, "条件分支", 12, "f-ink2", weight=600)
    f.text(286, 286, "运算、lui、auipc、jal、jalr", 12, "f-ink2", weight=600)
    f.arc(de, fe, "fence", bend=-0.3, off=12)
    # 两条长的回程线：从 MEM、BRANCH 绕回 FETCH
    f.wire((690, 54), "v", 22, "h", 96, "v", 138, role=None)
    f.text(420, 12, "ready = 1", 11.5, "f-ink2", weight=600, mono=True)
    f.wire((690, 302), "v", 336, "h", 96, "v", 218, role=None)
    f.loop(fe, "", at="l", role="hot")
    f.loop(me, "", at="r", role="hot")
    f.text(24, 128, "ready = 0", 11.5, "t-hot", weight=600, mono=True, anchor="start")
    f.text(24, 144, "原地等", 11.5, "t-hot", weight=600, anchor="start")
    f.text(748, 40, "ready = 0", 11.5, "t-hot", weight=600, mono=True)
    f.text(748, 56, "原地等", 11.5, "t-hot", weight=600)
    return f


@fig("multi_prefetch")
def prefetch():
    """存储器端口的占用：EXEC 的时候端口空着，拿来取下一条。"""
    f = Fig(860, 356)
    x0, w, h = 150, 62, 30
    role = {"F": "mem", "D": "ctl", "E": "comb", "M": "mem"}
    name = {"F": "FETCH", "D": "DECODE", "E": "EXEC", "M": "MEM"}

    def lane(y, title, rows, port):
        f.text(20, y - 14, title, 13.5, weight=650, anchor="start")
        for i, (asm, start, steps) in enumerate(rows):
            yy = y + 4 + i * (h + 6)
            f.text(x0 - 12, yy + h / 2, asm, 12, "f-ink", anchor="end", mono=True, weight=600)
            for j, s in enumerate(steps):
                f.box(x0 + (start + j) * w + 2, yy, w - 4, h, name[s], role=role[s], size=11, mono=True, rx=5)
        yy = y + 10 + len(rows) * (h + 6)
        f.text(x0 - 12, yy + 9, "存储器端口", 12, "f-ink2", anchor="end")
        for j, s in enumerate(port):
            f.rect(x0 + j * w + 2, yy, w - 4, 18, "b-mem" if s != "." else "f-io", 4, 'stroke-width="1"' + ("" if s != "." else ' opacity=".5"'))
            f.text(x0 + (j + .5) * w, yy + 9, {"F": "取指", "M": "访存", ".": "空着"}[s], 11, "b-paper" if s != "." else "f-dim", weight=600)

    lane(34, "正文里的处理器：10 个周期", [("add", 0, "FDE"), ("addi", 3, "FDE"), ("lw", 6, "FDEM")], "F..F..F..M")
    lane(214, "带预取：8 个周期", [("add", 0, "FDE"), ("addi", 2, "FDE"), ("lw", 4, "FDEM")], "F.F.F..M")
    # 这个沿上发生两件事
    x = x0 + 3 * w
    f.line(x, 192, x, 326, role="hot", width=2, dash=True)
    f.text(x + 8, 200, "这个沿上，add 写它的 rd，addi 读它的 rs1", 12, "t-hot", weight=650, anchor="start")
    return f
