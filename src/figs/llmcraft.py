"""llmcraft 一章的手绘图。"""
from figlib import Fig
from reg import fig


# ───────────────────────── 1 一轮 ─────────────────────────
@fig("llmcraft_round")
def round_():
    f = Fig(860, 316)
    f.box(24, 92, 150, 78, "出主意", "读过的书，看懂的网表", role="data")
    f.box(236, 92, 150, 78, "做出来", "RTL、网表、坐标、程序", role="comb")
    f.box(448, 92, 164, 78, "裁判", "功能、规则、面积、延迟", role="hot")
    f.box(676, 60, 160, 54, "留下", "成了新的对手", role="mem")
    f.box(676, 150, 160, 54, "丢掉", "写进日记：为什么输", role="io")
    f.wire((174, 131), "h", 236, role="data", width=2)
    f.wire((386, 131), "h", 448, role="comb", width=2)
    f.wire((612, 118), "h", 644, "v", 87, "h", 676, role="mem", width=2)
    f.wire((612, 144), "h", 644, "v", 177, "h", 676, role="io", width=2)
    f.text(99, 72, "大语言模型", 13, "t-data", weight=700)
    f.text(311, 72, "模型写，程序跑", 13, "t-comb", weight=700)
    f.text(530, 72, "程序，不听解释", 13, "t-hot", weight=700)
    f.wire((756, 204), "v", 262, "h", 99, "v", 170, role="gold", width=2)
    f.text(428, 284, "看懂赢在哪里、输在哪里，再出下一个主意", 13, "f-ink2")
    f.wire((756, 60), "v", 28, "h", 530, "v", 58, role="mem", width=1.8)
    f.text(640, 18, "下一个主意要赢的就是它", 12.5, "t-mem", weight=650)
    return f


# ───────────────────────── 2 为什么两个裁判会一起错 ─────────────────────────
@fig("llmcraft_same")
def same():
    f = Fig(860, 292)
    f.text(206, 18, "问的是同一个来源", 14, "t-hot", weight=700)
    f.box(26, 116, 120, 58, "网表", "两个单元推一根线", role="hot")
    f.box(214, 50, 170, 54, "等价证明", "挑一个驱动来算：相等", role="ctl")
    f.box(214, 186, 170, 54, "版图比对", "版图照着它画：一致", role="ctl")
    f.wire((146, 134), "h", 180, "v", 77, "h", 214, role="data", width=1.8)
    f.wire((146, 156), "h", 180, "v", 213, "h", 214, role="data", width=1.8)
    f.text(206, 268, "两票赞成，只算一票", 13, "f-ink2")
    f.line(430, 14, 430, 280, role="line", width=1.2)
    f.text(648, 18, "问的是不同的问题", 14, "t-mem", weight=700)
    f.box(456, 116, 120, 58, "网表", "两个单元推一根线", role="hot")
    f.box(652, 34, 184, 48, "算得对吗", "全部输入和自己的定义比", role="mem")
    f.box(652, 98, 184, 48, "接得对吗", "每根线恰好一个驱动", role="mem")
    f.box(652, 162, 184, 48, "报得对吗", "面积和延迟自己量", role="mem")
    f.wire((576, 134), "h", 612, "v", 58, "h", 652, role="data", width=1.8)
    f.wire((576, 145), "h", 632, "v", 122, "h", 652, role="data", width=1.8)
    f.wire((576, 156), "h", 612, "v", 186, "h", 652, role="data", width=1.8)
    f.text(744, 234, "“接得对吗”说不", 13, "t-hot", weight=700)
    f.text(648, 268, "三票来自三个方向，一票反对就够", 13, "f-ink2")
    return f
