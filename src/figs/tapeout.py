"""“芯片的一生与工艺库”的手绘图。"""
import math

from figlib import Fig
from reg import fig


@fig("tapeout_life")
def life():
    f = Fig(860, 452)
    f.text(20, 20, "在电脑里", 14, "f-ink", anchor="start", weight=700)
    up = [("需求", "PRD", "要什么", "gold"), ("架构", "架构规格", "分成哪几块", "gold"), ("设计与验证", "RTL、验证报告", "每一块怎么做", "comb"),
          ("综合", "门级网表 .v", "变成标准单元", "comb"), ("布局布线", "版图 .def .gds", "单元摆在哪", "ctl"), ("签核", "一叠检查报告", "真的可以做了", "ctl")]
    w, gap = 122, 21
    for i, (name, out, sub, role) in enumerate(up):
        x = 14 + i * (w + gap)
        f.box(x, 40, w, 92, "", role=role, rx=11)
        f.text(x + w / 2, 61, name, 14.5, "f-ink", weight=700)
        f.text(x + w / 2, 83, sub, 12, "f-ink2")
        f.pill(x + w / 2, 111, out, role=role, size=11)
        if i < 5:
            f.wire((x + w + 2, 86), "h", x + w + gap - 2, width=2)
    x_last = 14 + 5 * (w + gap) + w / 2
    f.wire((x_last, 132), "v", 196, role="hot", width=2.4)
    f.text(x_last - 14, 158, "流片（tape-out）：把 GDS 交给工厂", 13, "t-hot", anchor="end", weight=700)
    f.text(x_last - 14, 177, "从这里开始，改一个字都要重新花钱", 12, "f-ink2", anchor="end")
    f.text(20, 184, "在工厂里", 14, "f-ink", anchor="start", weight=700)
    down = [("量产", "", "开始卖", "mem"), ("点亮", "测试记录", "第一次上电", "mem"), ("封装、成品测试", "芯片", "切开，装进外壳", "seq"),
            ("晶圆测试", "好坏分布图", "扎针，挑出坏的", "seq"), ("晶圆制造", "晶圆", "一层一层印上去", "seq"), ("掩膜", "几十块掩膜", "版图变成底片", "seq")]
    for i, (name, out, sub, role) in enumerate(down):
        x = 14 + i * (w + gap)
        f.box(x, 200, w, 92, "", role=role, rx=11)
        f.text(x + w / 2, 221, name, 14.5, "f-ink", weight=700)
        f.text(x + w / 2, 243, sub, 12, "f-ink2")
        if out:
            f.pill(x + w / 2, 271, out, role=role, size=11)
        if i < 5:
            f.wire((x + w + gap - 2, 246), "h", x + w + 2, width=2)
    # 越晚越贵：四级台阶
    f.text(20, 326, "发现同一个错误，要付的代价", 14, "f-ink", anchor="start", weight=700)
    steps = [("写需求时", "改一行字", 8), ("写 RTL 时", "改代码，重跑测试", 22), ("画版图时", "后端重来，几天到几周", 44), ("流片以后", "几个月，再加一套掩膜", 78)]
    for i, (head, sub, h) in enumerate(steps):
        x = 20 + i * 207
        f.rect(x, 446 - h, 199, h, "f-hot", 4, 'stroke-width="1.2"')
        f.text(x + 99, 446 - h - 32, head, 13, "f-ink", weight=700)
        f.text(x + 99, 446 - h - 13, sub, 12, "f-ink2")
    return f


@fig("tapeout_onereq")
def onereq():
    f = Fig(860, 268)
    cols = [("产品需求（PRD）", "R2", "gold", ["一路串口，115200 波特", "每一位的宽度误差 ≤ 2%"], "要什么，怎样算达到"),
            ("架构规格", "A3", "comb", ["50 000 000 ÷ 115 200", "= 434.03 → 取 434"], "落到这颗芯片的数字上"),
            ("微架构规格", "M3", "comb", ["每一位恰好 434 个周期", "一帧 4340 个周期"], "每个周期发生什么"),
            ("验证计划", "V3", "mem", ["只看 tx 这一根线", "按位宽采样，读回字节"], "用什么办法，什么算通过")]
    w, gap = 190, 28
    for i, (doc, ident, role, lines, sub) in enumerate(cols):
        x = 8 + i * (w + gap)
        f.box(x, 40, w, 128, "", role=role, rx=11)
        f.text(x + w / 2, 20, doc, 14, "f-ink", weight=700)
        f.pill(x + 30, 40, ident, role=role, solid=True, mono=True, size=12)
        for k, t in enumerate(lines):
            f.text(x + w / 2, 82 + k * 24, t, 13, "f-ink", weight=600)
        f.text(x + w / 2, 144, sub, 12, "f-ink2")
        if i < 3:
            f.wire((x + w + 3, 104), "h", x + w + gap - 3, width=2)
    x3 = 8 + 3 * (w + gap) + w / 2
    f.wire((x3, 168), "v", 232, "h", 8 + w / 2, "v", 172, role="mem", dash=True)
    f.text(430, 214, "需求追踪：从每一条需求出发，都能顺着编号走到一项检查；从每一项检查往回，都能走到一条需求", 12.5, "t-mem", weight=600)
    f.text(430, 252, "少了哪一环，这条需求就没人管，或者这项检查不知道在查什么", 12.5, "f-ink2")
    return f


def _slab(f, x, y, w, h, role, rx=0, op=None):
    f.raw(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx}" class="f-{role}" stroke-width="1"{f" opacity={chr(34)}{op}{chr(34)}" if op else ""}/>')


@fig("tapeout_litho")
def litho():
    f = Fig(860, 262)
    names = [("① 长一层材料", "整片晶圆同时长"), ("② 涂光刻胶", "一层感光的胶"), ("③ 隔着掩膜曝光", "光穿过透明处"), ("④ 显影", "照到的地方洗掉"), ("⑤ 刻蚀", "没有胶挡着的被吃掉"), ("⑥ 去胶", "图形留下来了")]
    w, gap = 126, 18
    for i, (name, sub) in enumerate(names):
        x = 8 + i * (w + gap)
        f.text(x + w / 2, 18, name, 13.5, "f-ink", weight=700)
        f.text(x + w / 2, 38, sub, 11.5, "f-ink2")
        base = 212
        _slab(f, x, base - 38, w, 38, "io")
        a, b = x + 40, x + 86                                    # 透明窗口的左右边
        film = i < 4
        if film:
            _slab(f, x, base - 54, w, 16, "hot")
        else:
            _slab(f, x, base - 54, 40, 16, "hot")
            _slab(f, b, base - 54, w - 86, 16, "hot")
        if i in (1, 2):
            _slab(f, x, base - 72, w, 18, "ctl")
        if i == 2:
            _slab(f, a, base - 72, 46, 18, "gold")
            _slab(f, x, base - 128, 40, 9, "io")
            _slab(f, b, base - 128, w - 86, 9, "io")
            for k in range(4):
                f.wire((a + 6 + k * 11.3, base - 154), "v", base - 76, role="gold", width=1.5)
            f.text(x + 16, base - 142, "掩膜", 11, "f-ink2")
        if i in (3, 4):
            _slab(f, x, base - 72, 40, 18, "ctl")
            _slab(f, b, base - 72, w - 86, 18, "ctl")
        if i == 4:
            for k in range(3):
                f.wire((a + 9 + k * 14, base - 96), "v", base - 43, role="data", width=1.5)
        if i < 5:
            f.wire((x + w + 2, base - 20), "h", x + w + gap - 2, width=1.8)
    lx = 216
    for role, t in (("io", "硅片"), ("hot", "要做成图形的材料"), ("ctl", "光刻胶"), ("gold", "被光照到的胶")):
        f.raw(f'<rect x="{lx}" y="236" width="14" height="14" rx="3" class="f-{role}"/>')
        f.text(lx + 20, 243, t, 12, "f-ink2", anchor="start")
        lx += 40 + 12.5 * len(t)
    return f


def _wafer(f, x, y, w, stage):
    """一对互补晶体管（左 N 右 P）的剖面，画到第 stage 步为止。(x, y) 是硅表面的左端。"""
    deep = 74
    _slab(f, x, y, w, deep, "io")                                                  # P 型衬底
    n0, n1, p0, p1 = x + 26, x + w / 2 - 12, x + w / 2 + 12, x + w - 26            # 两块有源区的左右边
    if stage >= 2:
        _slab(f, x + 8, y + 1, w / 2 - 10, 54, "mem", op=.55)                      # P 阱
        _slab(f, x + w / 2 + 2, y + 1, w / 2 - 10, 54, "comb", op=.8)              # N 阱
    for a, b in ((x, n0), (n1, p0), (p1, x + w)):                                  # 浅沟槽隔离
        _slab(f, a, y, b - a, 22, "paper")
    if stage >= 4:
        for a, b, role in ((n0, n1, "data"), (p0, p1, "seq")):
            m = (a + b) / 2
            _slab(f, a, y, m - 13 - a, 13, role)
            _slab(f, m + 13, y, b - m - 13, 13, role)
    if stage >= 3:
        for a, b in ((n0, n1), (p0, p1)):
            m = (a + b) / 2
            f.raw(f'<rect x="{m - 15:g}" y="{y - 3:g}" width="30" height="3" class="b-gold"/>')
            _slab(f, m - 13, y - 23, 26, 20, "hot")
    if stage >= 5:
        for a, b in ((n0, n1), (p0, p1)):
            m = (a + b) / 2
            for c in ((a + m - 13) / 2, (m + 13 + b) / 2):
                f.raw(f'<rect x="{c - 3.5:g}" y="{y - 40:g}" width="7" height="40" class="b-ink" opacity=".75"/>')
        f.raw(f'<path d="M{x:g},{y - 40:g} H{x + w:g}" class="b-none s-line" stroke-width="1"/>')
    if stage >= 6:
        nl, nr = (n0 + (n0 + n1) / 2 - 13) / 2, ((n0 + n1) / 2 + 13 + n1) / 2
        pl, pr = (p0 + (p0 + p1) / 2 - 13) / 2, ((p0 + p1) / 2 + 13 + p1) / 2
        for a, b in ((nl - 10, nl + 10), (nr - 8, pl + 8), (pr - 10, pr + 10)):
            _slab(f, a, y - 52, b - a, 12, "ctl", 2)
        mid = (nr + pl) / 2
        f.raw(f'<rect x="{mid - 3.5:g}" y="{y - 66:g}" width="7" height="14" class="b-ink" opacity=".75"/>')
        _slab(f, x + 30, y - 78, w - 60, 12, "ctl", 2)
    return (n0 + n1) / 2, (p0 + p1) / 2


@fig("tapeout_six")
def six():
    f = Fig(860, 560)
    w, gx = 262, 31
    data = [("① 划出地盘", "ACT", "挖浅沟，填上氧化物：沟把相邻的晶体管隔开", 1),
            ("② 做阱", "PW  NW  VT", "往硅里打入杂质：左边 P 型，右边 N 型", 2),
            ("③ 做栅极", "G2  POLY", "先长极薄的氧化层，再铺多晶硅，刻成细条", 3),
            ("④ 做源极和漏极", "LDD  NP  PP", "栅极自己当挡板，两侧打入相反的杂质", 4),
            ("⑤ 打接触孔", "SAB  CT", "盖上绝缘层，打孔，填金属，通到硅表面", 5),
            ("⑥ 一层层连线", "M1  Via1  M2 …", "左右两个漏极接在一起，这就是反相器的输出", 6)]
    for i, (name, masks, sub, stage) in enumerate(data):
        x, y0 = 6 + (i % 3) * (w + gx), 6 + (i // 3) * 262
        f.text(x, y0 + 12, name, 14.5, "f-ink", anchor="start", weight=700)
        f.text(x + w, y0 + 12, masks, 11.5, "t-ctl", anchor="end", mono=True, weight=600)
        f.text(x, y0 + 34, sub, 11.5, "f-ink2", anchor="start")
        nx, px = _wafer(f, x, y0 + 138, w, stage)
        if stage == 1:
            f.text(nx, y0 + 192, "P 型硅片", 11.5, "f-ink2")
        if stage == 2:
            f.text(nx, y0 + 170, "P 阱", 12, "f-ink", weight=600)
            f.text(px, y0 + 170, "N 阱", 12, "f-ink", weight=600)
        if stage == 3:
            f.text(nx + 22, y0 + 124, "栅极", 11.5, "t-hot", anchor="start", weight=600)
        if stage == 4:
            f.text(nx, y0 + 98, "N 管", 12, "t-data", weight=700)
            f.text(px, y0 + 98, "P 管", 12, "t-seq", weight=700)
        if stage == 6:
            f.text(x + w / 2, y0 + 51, "输出 Y：第二层金属", 11, "t-ctl", weight=600)
    ly, lx = 534, 40
    for role, t in (("io", "硅片"), ("paper", "氧化物（绝缘）"), ("mem", "P 阱"), ("comb", "N 阱"), ("hot", "多晶硅"), ("data", "N 型源漏"), ("seq", "P 型源漏"), ("ctl", "金属")):
        f.raw(f'<rect x="{lx}" y="{ly - 7}" width="14" height="14" rx="3" class="f-{role}" stroke-width="1.2"/>')
        f.text(lx + 20, ly, t, 12, "f-ink2", anchor="start")
        lx += 34 + sum(12 if ord(c) > 0x2e80 else 8 for c in t)
    return f


@fig("tapeout_mpw")
def mpw():
    f = Fig(860, 330)
    colors = ["comb", "seq", "ctl", "mem", "data", "gold", "hot", "io"]

    def wafer(cx, cy, r, mixed):
        f.raw(f'<circle cx="{cx}" cy="{cy}" r="{r}" class="f-paper" stroke-width="1.5"/>')
        s = 22
        for i in range(-6, 6):
            for j in range(-6, 6):
                x, y = cx + i * s, cy + j * s
                if all(math.hypot(a - cx, b - cy) < r - 4 for a in (x, x + s) for b in (y, y + s)):
                    if not mixed:
                        f.raw(f'<rect x="{x + 1:g}" y="{y + 1:g}" width="{s - 2}" height="{s - 2}" rx="2" class="f-comb" stroke-width=".8"/>')
                    else:
                        for a in range(3):
                            for b in range(3):
                                f.raw(f'<rect x="{x + 1 + a * 6.7:g}" y="{y + 1 + b * 6.7:g}" width="6" height="6" class="b-{colors[(a + b * 3) % 8]}" opacity=".75"/>')

    for x0, title, sub, mixed in ((0, "自己包下一套掩膜", "几十块掩膜全归一个设计，一次至少买几片晶圆", False), (434, "多项目晶圆（MPW）：拼车", "很多设计排进同一套掩膜，掩膜的钱按面积分摊", True)):
        f.text(x0 + 212, 18, title, 15, "f-ink", weight=700)
        f.text(x0 + 212, 41, sub, 12, "f-ink2")
        f.rect(x0 + 14, 92, 150, 150, "f-paper", 6)
        if not mixed:
            for i in range(2):
                for j in range(2):
                    f.box(x0 + 22 + i * 70, 100 + j * 70, 64, 64, "A", role="comb", rx=4)
        else:
            k = 0
            for yy, hh, cells in ((100, 58, (44, 30, 52)), (164, 32, (30, 64, 32)), (202, 32, (52, 28, 46))):
                xx = x0 + 22
                for cw in cells:
                    f.box(xx, yy, cw, hh, "ABCDEFGHI"[k], role=colors[k % 8], rx=4, size=13)
                    xx += cw + 4
                    k += 1
        f.text(x0 + 89, 262, "一次曝光的范围", 12, "f-ink2")
        f.text(x0 + 89, 280, "（最大约 26 × 33 mm）", 11.5, "f-ink2")
        f.wire((x0 + 170, 167), "h", x0 + 200, width=2)
        wafer(x0 + 306, 167, 98, mixed)
        f.text(x0 + 306, 282, "在晶圆上一格一格重复曝光", 12, "f-ink2")
    f.text(212, 312, "每片得到几百到几千颗，全是你的", 12.5, "t-comb", weight=650)
    f.text(646, 312, "每个设计分到几十颗到几百颗，够试用和验证", 12.5, "t-comb", weight=650)
    return f


@fig("tapeout_fpga_asic")
def fpga_asic():
    f = Fig(860, 330)
    f.text(214, 18, "FPGA：用一张可以改写的真值表", 15, "f-ink", weight=700)
    f.text(646, 18, "芯片：直接做出这个门", 15, "f-ink", weight=700)
    f.rect(8, 36, 412, 232, "f-paper", 12)
    f.rect(440, 36, 412, 232, "f-paper", 12)
    f.text(24, 58, "y = a & b", 13, "f-ink", anchor="start", mono=True, weight=700)
    f.text(456, 58, "y = a & b", 13, "f-ink", anchor="start", mono=True, weight=700)
    bits = [("1" if (i & 3) == 3 else "0") for i in range(16)]
    f.text(108, 82, "16 个存储位", 12, "t-mem", weight=650)
    for i, b in enumerate(bits):
        r, c = divmod(i, 2)
        f.rect(78 + c * 32, 94 + r * 18, 28, 16, "f-mem" if b == "1" else "f-io", 3)
        f.text(92 + c * 32, 102 + r * 18, b, 11, "f-ink", mono=True, weight=600)
    m = f.mux(196, 104, h=124, w=44, n=2, role="ctl", labels=["", ""])
    f.text(219, 166, "16 选 1", 11.5, "t-ctl", weight=650)
    for yy in (130, 166, 202):
        f.wire((144, yy), "h", 194, role="mem", arrow=False, width=1.4)
    f.text(218, 254, "a  b  0  0  当作地址", 12, "f-ink2")
    f.wire((218, 246), "v", 226, role="ctl")
    f.wire(m["o"], "h", 280, role="data")
    f.box(282, 128, 62, 76, "布线\n开关", role="gold", rx=6, size=12.5)
    f.wire((344, 166), "h", 402, role="data")
    f.text(384, 152, "y", 13, "f-ink", mono=True, weight=700)
    # 六个晶体管的与门：与非门 + 反相器
    y0 = 152
    for k, xx in enumerate((548, 618)):
        t = f.fet("p", xx, 106, s=.8)
        f.wire(t["t"], "v", 78, arrow=False)
        f.wire(t["b"], "v", y0 - 22, arrow=False)
        f.text(t["g"][0] - 10, 106, "ab"[k], 13, "f-ink", mono=True, weight=700)
    f.wire((548, y0 - 22), "h", 700, arrow=False)
    n1 = f.fet("n", 618, 162, s=.8)
    f.wire((618, y0 - 22), "v", n1["t"][1], arrow=False)
    n2 = f.fet("n", 618, 208, s=.8)
    f.wire(n1["b"], "v", n2["t"][1], arrow=False)
    f.wire(n2["b"], "v", 246, arrow=False)
    f.text(n1["g"][0] - 10, 162, "a", 13, "f-ink", mono=True, weight=700)
    f.text(n2["g"][0] - 10, 208, "b", 13, "f-ink", mono=True, weight=700)
    p3, n3 = f.fet("p", 762, 112, s=.8), f.fet("n", 762, 196, s=.8)
    f.wire(p3["t"], "v", 78, arrow=False)
    f.wire(p3["b"], "v", n3["t"][1], arrow=False)
    f.wire(n3["b"], "v", 246, arrow=False)
    f.wire((700, y0 - 22), "v", 112, "h", p3["g"][0], arrow=False)
    f.wire((700, y0 - 22), "v", 196, "h", n3["g"][0], arrow=False)
    f.wire((762, 154), "h", 836, role="data")
    f.text(822, 140, "y", 13, "f-ink", mono=True, weight=700)
    f.line(520, 78, 790, 78, role="hot", width=2.4)
    f.line(590, 246, 790, 246, role="io", width=2.4)
    f.text(806, 78, "电源", 11.5, "t-hot", anchor="start", weight=600)
    f.text(806, 246, "地", 11.5, "t-io", anchor="start", weight=600)
    f.text(214, 290, "光是 16 个存储位（每位 6 个管）就有 96 个晶体管", 12.5, "f-ink2")
    f.text(214, 310, "改一个错：重新下载一次，几秒钟", 12.5, "t-mem", weight=650)
    f.text(646, 290, "6 个晶体管，信号少走很多路", 12.5, "f-ink2")
    f.text(646, 310, "改一个错：重新做掩膜、重新生产，几个月", 12.5, "t-hot", weight=650)
    return f


@fig("tapeout_views")
def views():
    f = Fig(860, 306)
    c = f.box(14, 108, 128, 88, "", role="comb", rx=10)
    f.text(78, 138, "nand2_1", 14.5, "f-ink", mono=True, weight=700)
    f.text(78, 162, "同一个单元", 12, "f-ink2")
    f.text(78, 180, "五份描述", 12, "f-ink2")
    rows = [(".lib", "Liberty", "功能、面积、每个引脚的电容、延迟表、功耗", "综合、时序分析", "gold"),
            (".lef", "外形", "宽、高、引脚在哪、哪里不许走线", "布局布线", "ctl"),
            (".gds", "版图", "每一层掩膜上的图形", "合成整颗芯片的版图，做掩膜", "seq"),
            (".spice", "晶体管网表", "几个晶体管，怎么连，各多宽", "电路仿真、版图和网表核对", "data"),
            (".v", "行为模型", "给仿真器看的门", "门级仿真", "mem")]
    for i, (ext, name, what, who, role) in enumerate(rows):
        y = 8 + i * 60
        b = f.box(196, y, 452, 48, "", role=role, rx=9)
        f.text(212, y + 24, ext, 15, "f-ink", anchor="start", mono=True, weight=700)
        f.text(278, y + 24, name, 13.5, "f-ink", anchor="start", weight=700)
        f.text(364, y + 24, what, 12.3, "f-ink2", anchor="start")
        f.wire(c.r, "h", 168, "v", b.cy, "h", b.x, role=role)
        f.text(664, y + 24, who, 12.5, "f-ink", anchor="start", weight=600)
    return f


@fig("tapeout_icg")
def icg():
    f = Fig(860, 316)
    f.text(210, 18, "直接“与”：使能一抖，时钟就多出一个沿", 14, "f-ink", weight=700)
    f.text(646, 18, "门控单元：先用锁存器把使能稳住", 14, "f-ink", weight=700)
    f.rect(6, 34, 412, 272, "f-paper", 12)
    f.rect(440, 34, 414, 272, "f-paper", 12)
    g = f.gate("and", 236, 56, s=1.1)
    f.text(104, g["a"][1], "clk", 13, "f-ink", mono=True, weight=700)
    f.text(104, g["b"][1], "en", 13, "f-ink", mono=True, weight=700)
    f.wire((122, g["a"][1]), "h", g["a"][0], role="seq", arrow=False)
    f.wire((122, g["b"][1]), "h", g["b"][0], role="ctl", arrow=False)
    f.wire(g["o"], "h", 340, role="seq")
    f.text(362, g["o"][1], "gclk", 13, "f-ink", mono=True, weight=700)
    lat = f.box(560, 76, 76, 46, "锁存器", role="ctl", size=13)
    f.text(598, 134, "clk 为低时透明", 11, "f-ink2")
    h = f.gate("and", 706, 60, s=1.1)
    f.text(488, 99, "en", 13, "f-ink", mono=True, weight=700)
    f.wire((504, 99), "h", 560, role="ctl")
    f.wire(lat.r, "h", 676, "v", h["b"][1], "h", h["b"][0], role="ctl", arrow=False)
    f.text(488, 57, "clk", 13, "f-ink", mono=True, weight=700)
    f.wire((506, 57), "h", 684, "v", h["a"][1], "h", h["a"][0], role="seq", arrow=False)
    f.wire((598, 57), "v", 76, role="seq")
    f.dot(598, 57, "seq")
    f.wire(h["o"], "h", 796, role="seq")
    f.text(822, h["o"][1], "gclk", 13, "f-ink", mono=True, weight=700)
    # 示意波形：每格半个周期；en 在 clk 为高时抖了一下
    for x0, latched in ((70, False), (504, True)):
        cell = 38
        f.wave(x0, 156, "10101010", cell=cell, h=20, role="seq", name="clk")
        d = f"M{x0},208 H{x0 + 2.35 * cell:g} V188 H{x0 + 2.65 * cell:g} V208 H{x0 + 5.3 * cell:g} V188 H{x0 + 8 * cell:g}"
        f.raw(f'<path d="{d}" class="f-wire s-ctl" style="stroke-width:1.9"/>')
        f.text(x0 - 10, 198, "en", 13, "f-ink", mono=True, weight=700, anchor="end")
        if latched:
            f.raw(f'<path d="M{x0},240 H{x0 + 5.35 * cell:g} V220 H{x0 + 8 * cell:g}" class="f-wire s-ctl" style="stroke-width:1.9"/>')
            f.text(x0 - 10, 230, "锁存后", 12, "f-ink", anchor="end", weight=650)
            f.raw(f'<path d="M{x0},272 H{x0 + 6 * cell} V252 H{x0 + 7 * cell} V272 H{x0 + 8 * cell}" class="f-wire s-seq" style="stroke-width:1.9"/>')
            f.text(x0 - 10, 262, "gclk", 13, "f-ink", mono=True, weight=700, anchor="end")
        else:
            f.raw(f'<path d="M{x0},240 H{x0 + 2.35 * cell:g} V220 H{x0 + 2.65 * cell:g} V240 H{x0 + 6 * cell} V220 H{x0 + 7 * cell} V240 H{x0 + 8 * cell}" class="f-wire s-seq" style="stroke-width:1.9"/>')
            f.raw(f'<rect x="{x0 + 2.25 * cell:g}" y="214" width="{.5 * cell:g}" height="32" rx="4" class="b-none s-hot" stroke-width="1.6"/>')
            f.text(x0 - 10, 230, "gclk", 13, "f-ink", mono=True, weight=700, anchor="end")
            f.wire((x0 + 2.5 * cell, 268), "v", 250, role="hot")
            f.text(x0 + 2.5 * cell, 278, "多出来的窄脉冲", 11.5, "t-hot", weight=650)
    f.text(646, 292, "en 在 clk 为高时怎么抖，都传不过去", 11.5, "t-mem", weight=650)
    return f
