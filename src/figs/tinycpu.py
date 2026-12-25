"""四条指令的处理器（tinycpu）的手绘图。

数据通路用同一套坐标画五个阶段：还没有做的部分画成淡影。最后一张（tinycpu_dp5）同时是部件 tinycpu 的画布：
每根线放在 <g class="dp-w" data-w="名字">，每个零件放在 <g class="dp-b" data-b="名字">，
会变的数值是 <text class="dp-v" data-v="名字">，部件往里填字；带 dp-s 的字、带 dp-new 的标记在部件里隐藏。
"""
import sys

from env import ROOT
from figlib import Fig
from reg import fig

SETS = ("set", "add", "out", "jne")


class Datapath:
    def __init__(self, stage: int):
        self.f, self.stage = Fig(860, 420), stage

    # ── 小工具：since 是这个零件在第几步出现，没到就画成淡影 ──
    def _open(self, tag: str, since: int) -> None:
        self.f.raw(f"<g {tag}" + (' opacity=".13"' if since > self.stage else "") + ">")

    def wire(self, name, since, start, *steps, role="data", dots=(), **kw):
        self._open(f'class="dp-w" data-w="{name}"', since)
        self.f.wire(start, *steps, role=role, **kw)
        for x, y in dots:
            self.f.dot(x, y, role)
        self.f.raw("</g>")

    def block(self, name, since, draw, badge=None):
        self._open(f'class="dp-b" data-b="{name}"', since)
        draw(self.f)
        self.f.raw("</g>")
        if badge and since == self.stage and since > 1:
            self.f.raw('<g class="dp-new">')
            self.f.badge(*badge, "新", role="hot", r=9)
            self.f.raw("</g>")

    def label(self, since, x, y, s, cls="f-ink2", anchor="start", size=11.5, mono=False, weight=600, live=True):
        """静态的字。live=False：部件里不显示（那里有实际的数值）"""
        self._open('class="dp-t"', since)
        self.f.text(x, y, s, size, cls + ("" if live else " dp-s"), anchor=anchor, mono=mono, weight=weight)
        self.f.raw("</g>")

    def value(self, name, x, y, anchor="middle", size=13):
        self.f.raw(f'<text class="dp-v m" data-v="{name}" x="{x}" y="{y}" dy=".35em" font-size="{size}" text-anchor="{anchor}"></text>')

    def signal(self, name, since, x, y, to):
        """译码器给出的控制信号：紫色小牌子，加一小段虚线接到用它的地方"""
        self._open(f'class="dp-w" data-w="{name}"', since)
        self.f.line(x, y, *to, role="ctl", width=1.4, dash=True)
        self.f.pill(x, y, name, role="ctl", size=11, mono=True)
        self.f.raw("</g>")

    def vmux(self, name, since, x, y, w, h, names, badge):
        """竖放的选择器：宽边朝上进，窄边朝下出"""
        def draw(f):
            s = 13
            f.raw(f'<path d="M{x},{y} H{x + w} L{x + w - s},{y + h} H{x + s} Z" class="f-ctl" stroke-width="1.5" stroke-linejoin="round"/>')
            for k, n in enumerate(names):
                f.text(x + w * (k + .5) / len(names) + (4 if k == 0 else -4), y + h / 2, n, 10.8, "t-ctl", weight=700, mono=n.isascii())
        self.block(name, since, draw, badge)

    # ── 整张图 ──
    def draw(self):
        f, n = self.f, self.stage
        W, B, L, V = self.wire, self.block, self.label, self.value
        # 左边一列：PC、加 1、选下一个 PC
        B("pc", 1, lambda g: g.reg(60, 210, 72, 56, "", role="seq"))
        f.text(96, 226, "PC", 14, "f-ink", weight=700, mono=True)
        L(1, 96, 246, "4 位", anchor="middle", live=False)
        V("pc", 96, 247, size=15)
        B("inc", 1, lambda g: g.adder(150, 100, 15, "+1"))
        W("pc", 1, (132, 237), "h", 186, dots=[(150, 237)])
        W("pc_inc", 1, (150, 237), "v", 117)
        if n >= 5:
            W("pc1", 1, (135, 100), "h", 116, "v", 136)
            W("target", 5, (312, 182), "v", 22, "h", 76, "v", 136)
            self.vmux("pcmux", 5, 56, 138, 80, 26, ["跳", "+1"], (136, 138))
            W("next", 5, (96, 164), "v", 210)
            L(5, 82, 11, "target：要跳到哪里", cls="t-data", size=11)
        else:
            W("pc1", 1, (135, 100), "h", 116, "v", 151, "h", 96, "v", 210)
        V("target", 70, 114, "end")
        V("pc1", 122, 122, "start")
        L(1, 88, 188, "下一个 PC", anchor="end", size=11)
        V("next", 104, 188, "start")
        # 取指
        B("rom", 1, lambda g: g.box(186, 192, 104, 90, "", role="mem"))
        f.text(238, 212, "程序 ROM", 13.5, "f-ink", weight=700)
        f.text(238, 232, "16 条，每条 8 位", 11, "f-ink2")
        V("insn", 238, 260, size=13.5)
        L(1, 238, 258, "第 pc 条", anchor="middle", live=False)
        W("insn", 1, (290, 237), "h", 312 if n > 1 else 344, arrow=n == 1)
        if n == 1:
            f.line(326, 243, 326, 296, role="data", width=1.2, dash=True)
            f.text(326, 308, "insn：这个周期要执行的指令，8 位", 12.5, "t-data", weight=650)
        # 拆开指令：一根竖着的总线，各段从它上面引出去
        W("insn", 2, (312, 60), "v", 237 if n == 2 else 272, arrow=False, dots=[(312, 237)])
        W("op", 2, (312, 60), "h", 352, role="ctl", dots=[(312, 60)])
        L(2, 332, 49, "op", mono=True, anchor="middle", cls="t-ctl")
        V("op", 332, 74)
        W("rd", 2, (312, 202), "h", 452, dots=[(312, 202)])
        W("ra", 3, (312, 237), "h", 452)
        W("rb", 3, (312, 272), "h", 452)
        for since, y, s, name in ((2, 202, "写哪个", "rd"), (3, 237, "读哪个", "ra"), (3, 272, "读哪个", "rb")):
            L(since, 322, y - 10, s, size=11)
            L(since, 360, y - 10, name, mono=True, cls="t-data")
            V(name, 440, y - 10, "end")
        # 译码
        def decoder(g):
            g.box(352, 32, 44 + 44 * 4 + 8, 54, "", role="ctl")
            g.text(376, 59, "译码", 13.5, "f-ink", weight=700)
        B("dec", 2, decoder, (352, 32))
        for k, s in enumerate(SETS):
            self._open(f'class="dp-op" data-op="{s}"', k + 2)
            f.rect(401 + 44 * k, 46, 41, 26, "f-paper", 6, 'style="stroke:var(--ctl)" stroke-width="1.2"')
            f.text(421.5 + 44 * k, 59, s, 12.5, "t-ctl", weight=700, mono=True)
            f.raw("</g>")
        # 寄存器堆
        B("regs", 2, lambda g: g.group(452, 176, 136, 150, "", role="mem"), (588, 176))
        for k in range(4):
            y = 187 + 33 * k
            self._open(f'class="dp-r" data-r="{k}"', 2)
            f.rect(464, y, 112, 28, "f-mem", 6, 'stroke-width="1.4"')
            f.text(474, y + 14, f"r{k}", 13, "t-mem", anchor="start", weight=700, mono=True)
            f.raw("</g>")
            V(f"r{k}", 566, y + 14, "end", 14)
        # 写回：常数或者和
        if n >= 3:
            W("imm", 2, (312, 108), "h", 500, "v", 122, dots=[(312, 108)])
            self.vmux("wbmux", 3, 480, 124, 80, 26, ["imm", "a+b"], (560, 124))
            W("wdata", 3, (520, 150), "v", 176)
        else:
            W("imm", 2, (312, 108), "h", 500, "v", 137, "h", 520, "v", 176, dots=[(312, 108)])
        L(2, 322, 97, "imm", mono=True, cls="t-data")
        L(2, 348, 97, "高 4 位补 0", size=11)
        V("imm", 474, 97, "end")
        V("wdata", 530, 163, "start")
        self.signal("we", 2, 478, 162, (478, 176))
        self.signal("is_set", 3, 598, 137, (556, 137))
        # 算
        W("a", 3, (588, 196), "h", 716)
        W("b", 3, (588, 250), "h", 704 if n >= 4 else 716, arrow=n < 4, dots=[(606, 250)] * (n >= 5) + [(704, 250)] * (n >= 4))
        if n >= 4:
            W("b_add", 3, (704, 250), "h", 716)
        L(3, 616, 186, "a", mono=True, cls="t-data")
        V("a", 632, 186, "start")
        L(3, 616, 240, "b", mono=True, cls="t-data")
        V("b", 632, 240, "start")
        B("add", 3, lambda g: g.alu(716, 178, 62, 90, "+"), (716, 178))
        W("sum", 3, (778, 223), "h", 804, "v", 102, "h", 540, "v", 122)
        L(3, 650, 91, "a + b", mono=True, cls="t-data")
        V("sum", 694, 91, "start")
        # 输出口
        W("b_out", 4, (704, 250), "v", 366, "h", 736)
        B("out", 4, lambda g: g.reg(736, 338, 92, 56, "", role="seq"), (736, 338))
        self._open('class="dp-t"', 4)
        f.text(782, 354, "输出口", 13, "f-ink", weight=700)
        f.raw("</g>")
        L(4, 782, 375, "out_data", anchor="middle", mono=True, size=11, live=False)
        V("out", 782, 375, size=15)
        W("out_pin", 4, (828, 366), "h", 855)
        self.signal("is_out", 4, 782, 316, (782, 338))
        # 比较，决定跳不跳
        W("b_cmp", 5, (606, 250), "v", 286, "h", 636)
        W("r0", 5, (588, 308), "h", 636)
        L(5, 612, 298, "r0", mono=True, cls="t-data", anchor="middle", size=11)
        B("cmp", 5, lambda g: g.box(636, 274, 54, 46, "≠ ？", role="comb", size=14), (690, 274))
        W("ne", 5, (663, 320), "v", 346, role="ctl")
        V("ne", 672, 333, "start", 12)
        B("and", 5, lambda g: g.box(642, 346, 42, 30, "与", role="ctl", size=13))
        self.signal("is_jne", 5, 663, 402, (663, 376))
        W("taken", 5, (642, 361), "h", 26, "v", 151, "h", 60, role="ctl")
        L(5, 330, 350, "taken：要不要跳", cls="t-ctl", size=11.5)
        V("taken", 427, 350, "start")
        return f


def _asm(name: str) -> list[tuple[str, str]]:
    """labs/tinycpu/prog/<name>.asm → [(机器码两位十六进制, 汇编)]：图上的字节由随课的汇编器给出，不手抄"""
    lab = str(ROOT / "labs" / "tinycpu")
    if lab not in sys.path:
        sys.path.insert(0, lab)
    import tinyasm
    prog = tinyasm.assemble(open(f"{lab}/prog/{name}.asm", encoding="utf-8").read(), tinyasm.load_isa(f"{lab}/isa.txt"))
    return [(f"{int(bits.replace(' ', ''), 2):02x}", " ".join(text.split())) for bits, text in prog]


@fig("tinycpu_idea")
def idea():
    f = Fig(840, 292)
    f.text(196, 20, "一件事，一块电路", 14.5, "f-ink", weight=700)
    f.text(620, 20, "一块电路，换程序", 14.5, "f-ink", weight=700)
    rows = [("1 加到 10", "55", "sum"), ("12 × 13", "156", "mul_loop"), ("Fibonacci", "1 1 2 3 5 …", "fib")]
    shapes = [[("i", "seq"), ("+", "comb"), ("和", "seq")], [("次数", "seq"), ("积", "seq"), ("+13", "comb"), ("= 12", "comb")], [("a", "seq"), ("b", "seq"), ("+", "comb")]]
    for k, ((what, res, prog), parts) in enumerate(zip(rows, shapes)):
        y = 44 + k * 74
        f.rect(20, y, 272, 60, "f-paper", 10)
        w = 236 / len(parts)
        for j, (t, role) in enumerate(parts):
            f.box(38 + j * w, y + 15, w - 14, 30, t, role=role, size=12.5, rx=5)
            if j:
                f.wire((38 + j * w - 14, y + 30), "h", 38 + j * w, role="data")
        f.wire((292, y + 30), "h", 320, role="data")
        f.text(326, y + 22, what, 12, "f-ink2", anchor="start")
        f.text(326, y + 40, res, 12.5, "f-ink", anchor="start", weight=700, mono=True)
    f.text(196, 278, "要做的事写在接线里", 12.5, "f-ink2")
    f.line(420, 12, 420, 284, role="line", width=1.2, dash=True)
    cpu = f.box(664, 92, 104, 112, "", role="comb")
    f.text(716, 134, "处理器", 15, "f-ink", weight=700)
    f.text(716, 160, "接线不变", 12, "f-ink2")
    for k, (what, res, prog) in enumerate(rows):
        y = 44 + k * 74
        code = _asm(prog)
        f.rect(440, y, 180, 60, "f-mem" if k == 0 else "f-paper", 8, 'stroke-width="1.4"')
        f.text(452, y + 15, f"程序：{what}", 12, "f-ink", anchor="start", weight=650)
        f.text(452, y + 34, " ".join(h for h, _ in code[:8]), 11.2, "t-mem" if k == 0 else "f-ink2", anchor="start", mono=True, weight=600)
        f.text(452, y + 49, " ".join(h for h, _ in code[8:]), 11.2, "t-mem" if k == 0 else "f-ink2", anchor="start", mono=True, weight=600)
    f.wire((620, 74), "h", 642, "v", 148, "h", 664, role="mem", width=2.2)
    f.wire(cpu.r, "h", 790, role="data")
    f.text(798, 148, "55", 15, "f-ink", anchor="start", weight=700, mono=True)
    f.text(620, 278, "要做的事写在 ROM 里，换一件事就换几个数", 12.5, "f-ink2")
    return f


@fig("tinycpu_model")
def model():
    f = Fig(840, 292)
    prog = _asm("sum3")
    f.text(170, 18, "程序 ROM：最多 16 条，只能读", 13, "f-ink", weight=700)
    names = {4: "loop", 8: "stop"}
    for k, (_, text) in enumerate(prog):
        y = 34 + k * 27
        now = k == 4
        f.rect(92, y, 200, 25, "f-gold" if now else "f-mem", 4, 'stroke-width="1.1"')
        f.text(82, y + 12.5, str(k), 12, "f-dim", anchor="end", mono=True)
        f.text(104, y + 12.5, text, 12.8, "f-ink", anchor="start", mono=True, weight=600)
        if k in names:
            f.text(58, y + 12.5, names[k] + ":", 11.5, "f-ink2", anchor="end", mono=True)
    f.wire((392, 154), "h", 296, role="seq", width=2.2)
    f.box(392, 128, 76, 52, "", role="seq")
    f.text(430, 143, "PC", 13, "f-ink", weight=700, mono=True)
    f.text(430, 163, "4", 16, "t-seq", weight=700, mono=True)
    f.text(430, 198, "现在执行第几条", 12, "f-ink2")
    f.text(612, 18, "四个寄存器，各 8 位", 13, "f-ink", weight=700)
    use = ["加到几为止", "正在加的数", "和", "常数 1"]
    for k, v in enumerate((3, 0, 0, 1)):
        y = 34 + k * 44
        f.rect(548, y, 128, 36, "f-mem", 6, 'stroke-width="1.4"')
        f.text(560, y + 18, f"r{k}", 13.5, "t-mem", anchor="start", weight=700, mono=True)
        f.text(664, y + 18, str(v), 15, "f-ink", anchor="end", weight=700, mono=True)
        f.text(688, y + 18, use[k], 12, "f-ink2", anchor="start")
    f.reg(548, 224, 128, 46, "输出口", role="seq", size=13)
    f.wire((676, 247), "h", 716, role="data")
    f.text(724, 247, "外面看得见的数", 12, "f-ink2", anchor="start")
    f.text(430, 252, "机器记得住的，", 12, "f-ink2")
    f.text(430, 270, "就是这几样东西", 12, "f-ink2")
    return f


@fig("tinycpu_formats")
def formats():
    f = Fig(840, 262)
    x, w = 214, 46
    rows = [("set rd, imm", [(7, 6, "op", "ctl", "00"), (5, 4, "rd", "seq", "dd"), (3, 0, "imm", "gold", "iiii")], "常数 4 位：0 到 15"),
            ("add rd, ra, rb", [(7, 6, "op", "ctl", "01"), (5, 4, "rd", "seq", "dd"), (3, 2, "ra", "data", "aa"), (1, 0, "rb", "data", "bb")], "三个寄存器编号，正好用完"),
            ("out rb", [(7, 6, "op", "ctl", "10"), (5, 2, "空着", "io", "0000"), (1, 0, "rb", "data", "bb")], "4 位没有用到，填 0"),
            ("jne rb, target", [(7, 6, "op", "ctl", "11"), (5, 2, "target", "gold", "tttt"), (1, 0, "rb", "data", "bb")], "目标 4 位：第 0 到 15 条")]
    for i in range(8):
        f.text(x + (i + .5) * w, 14, str(7 - i), 11, "f-dim", mono=True)
    for k, (form, fields, note) in enumerate(rows):
        y = 28 + k * 54
        f.text(x - 18, y + 21, form, 14, "f-ink", anchor="end", weight=700, mono=True)
        f.bits(x, y, fields, total=8, bit_w=w, h=42, numbers=False, size=13)
        f.text(x + 8 * w + 18, y + 21, note, 12.5, "f-ink2", anchor="start")
    f.text(420, 250, "颜色相同的字段含义相同。rb 总在最低两位，rd 总在第 5、4 位", 12.5, "f-ink2")
    return f


@fig("tinycpu_row")
def row():
    f = Fig(840, 306)
    heads, now, nxt = ["PC", "r0", "r1", "r2", "r3"], ["4", "3", "1", "1", "1"], ["5", "3", "2", "1", "1"]
    f.text(176, 20, "寄存器：表里的一行", 14, "f-ink", weight=700)
    for k, (h, v) in enumerate(zip(heads, now)):
        x = 36 + k * 58
        f.text(x + 25, 64, h, 12.5, "f-ink2", mono=True, weight=650)
        f.reg(x, 78, 50, 44, v, role="seq" if k == 0 else "mem", size=15, mono=True)
    f.text(176, 146, "4 + 4 × 8 = 36 只触发器", 12.5, "f-ink2")
    logic = f.box(470, 58, 214, 116, "", role="comb")
    f.text(577, 80, "组合逻辑：怎样得到下一行", 13, "f-ink", weight=700)
    for k, t in enumerate(("取出第 4 条", "认出是 add r1, r1, r3", "算 1 + 1 = 2")):
        f.text(577, 104 + k * 21, t, 12.5, "f-ink2")
    rom = f.box(738, 82, 84, 68, "程序", "ROM", role="mem", size=14)
    f.wire((738, 116), "h", 684, role="data", both=True)
    f.wire((322, 100), "h", 470, role="data", width=2)
    f.text(396, 88, "现在这一行", 12, "t-data", weight=650)
    f.wire((577, 174), "v", 226, "h", 322, role="data", width=2)
    f.text(500, 214, "算好的下一行，等在门口", 12, "t-data", weight=650)
    for k, v in enumerate(nxt):
        x = 36 + k * 58
        f.box(x, 206, 50, 38, v, role="gold" if v != now[k] else "io", size=15, mono=True, dash=True)
    f.wire((176, 200), "v", 158, role="seq", width=2.4)
    f.text(188, 180, "时钟沿：一起换进去", 12, "t-seq", weight=650, anchor="start")
    f.text(420, 282, "表里的一行是状态，“怎样得到下一行”是下一状态逻辑：处理器就是一台状态机", 13, "f-ink", weight=650)
    return f


@fig("tinycpu_who")
def who():
    f = Fig(840, 300)
    p = f.box(20, 104, 120, 62, "同一段程序", "机器码", role="mem", size=13.5)
    a = f.box(206, 38, 176, 62, "你的处理器", "仿真，留下一份记录", role="comb", size=13.5)
    b = f.box(206, 170, 176, 62, "标准答案", "照着指令表写的 Python", role="io", size=13.5)
    f.wire(p.r, "h", 172, "v", a.cy, "h", a.x, role="mem")
    f.wire(p.r, "h", 172, "v", b.cy, "h", b.x, role="mem")
    c = f.box(436, 98, 118, 74, "逐条比较", "PC、寄存器、输出", role="ctl", size=13.5)
    f.wire(a.r, "h", 410, "v", 120, "h", c.x, role="data")
    f.wire(b.r, "h", 410, "v", 150, "h", c.x, role="data")
    ends = [(20, "第 n 条不一样", "先查硬件", "看第 n 条用到哪些线", "hot"), (114, "每条都一样，结果却不是你要的", "先查程序", "它忠实地做了你写的事", "gold"),
            (208, "标准答案也做不下去", "先查程序", "用了没有赋过值的寄存器", "gold")]
    for y, cond, res, sub, role in ends:
        f.wire(c.r, "h", 578, "v", y + 41, "h", 604, role=role)
        f.text(606, y + 8, cond, 12, "f-ink2", anchor="start", weight=600)
        f.box(606, y + 20, 214, 48, "", role=role)
        f.text(713, y + 35, res, 14, "f-ink", weight=700)
        f.text(713, y + 54, sub, 11.8, "f-ink2")
    f.text(300, 286, "只看最后送出的数，分不清是谁错；逐条比，一眼就看出从哪里开始错", 12.5, "f-ink2")
    return f


@fig("tinycpu_cycle")
def cycle():
    f = Fig(840, 262)
    x0, x1 = 78, 772
    f.raw(f'<path d="M20,46 H{x0} V20 H{(x0 + x1) / 2} V46 H{x1} V20 H822" class="s-seq" fill="none" stroke-width="2.2"/>')
    for x, t in ((x0, "时钟沿：PC 变成 4"), (x1, "下一个时钟沿")):
        f.line(x, 14, x, 248, role="seq", width=1.4, dash=True)
    f.text(x0 + 8, 62, "时钟沿：PC 换成新的", 12, "t-seq", anchor="start", weight=650)
    f.text(x1 - 8, 62, "下一个时钟沿：等在门口的一起换进去", 12, "t-seq", anchor="end", weight=650)
    lanes = [("add", 84, [("取指", "ROM", "mem", 92), ("读寄存器", "r1 和 r3", "mem", 104), ("加", "a + b", "comb", 84), ("选", "要 a + b", "ctl", 92)], "等在 r1 门口"),
             ("jne", 172, [("取指", "ROM", "mem", 92), ("读寄存器", "r1", "mem", 104), ("比", "和 r0 等不等", "comb", 110), ("选", "跳还是 +1", "ctl", 100)], "等在 PC 门口")]
    for name, y, parts, end in lanes:
        f.text(20, y + 24, name, 14, "f-ink", anchor="start", weight=700, mono=True)
        x, prev = 104, x0
        for t, sub, role, w in parts:
            f.wire((prev, y + 24), "h", x, role="data")
            f.box(x, y, w, 48, t, sub, role=role, size=13)
            prev, x = x + w, x + w + 24
        f.wire((prev, y + 24), "h", x1 - 2, role="data", dash=True)
        f.text((prev + x1) / 2, y + 12, end, 12, "t-data", weight=650)
    f.text(425, 146, "没有谁在喊“下一步”：上一个零件的输出稳定了，下一个零件的输出跟着稳定", 12.2, "f-ink2")
    f.text(425, 240, "全部走完，时钟沿才可以来。最长的一条路决定时钟能多快", 12.2, "f-ink2")
    return f


@fig("tinycpu_twostep")
def twostep():
    f = Fig(840, 232)
    x, w, y, h = 132, 152, 52, 44
    names = ["FETCH", "EXEC", "FETCH", "EXEC"]
    for k, s in enumerate(names):
        f.rect(x + k * w, 22, w - 6, 24, "f-seq" if s == "FETCH" else "f-comb", 5, 'stroke-width="1.2"')
        f.text(x + k * w + w / 2 - 3, 34, s, 12.5, "t-seq" if s == "FETCH" else "t-comb", weight=700, mono=True)
    rows = [("存储器", ["取第 0 条", None, "取第 1 条", None], "mem"),
            ("加法器", ["0 + 1", "a + b", "1 + 1", "a + b"], "comb"),
            ("寄存器堆", [None, "读，写", None, "读，写"], "gold")]
    for j, (who, cells, role) in enumerate(rows):
        yy = y + 6 + j * (h + 6)
        f.text(x - 14, yy + h / 2, who, 13, "f-ink", anchor="end", weight=650)
        for k, t in enumerate(cells):
            if t:
                f.box(x + k * w, yy, w - 6, h, t, role=role, size=13)
            else:
                f.rect(x + k * w, yy, w - 6, h, "f-paper", 6, 'stroke-dasharray="4 4"')
                f.text(x + k * w + w / 2 - 3, yy + h / 2, "闲着", 12, "f-dim")
    for a, t in ((0, "第 0 条指令"), (2, "第 1 条指令")):
        f.line(x + a * w, 214, x + (a + 2) * w - 6, 214, role="line", width=1.4)
        f.text(x + (a + 1) * w - 3, 225, t, 12, "f-ink2")
    return f


@fig("tinycpu_dp1")
def dp1():
    return Datapath(1).draw()


@fig("tinycpu_dp2")
def dp2():
    return Datapath(2).draw()


@fig("tinycpu_dp3")
def dp3():
    return Datapath(3).draw()


@fig("tinycpu_dp4")
def dp4():
    return Datapath(4).draw()


@fig("tinycpu_dp5")
def dp5():
    return Datapath(5).draw()
