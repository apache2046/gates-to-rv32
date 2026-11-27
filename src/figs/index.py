"""首页的手绘图：全书的路线，以及一页教程是怎样生成的。"""
from figlib import Fig
from reg import fig

STOPS = [("数字逻辑", "门 · 触发器"), ("第一个电路", "二选一"), ("位与数", "四态 · 补码"), ("选择 · 译码", "七段译码器"), ("算术", "32 位 ALU"),
         ("触发器", "计数器"), ("状态机", "串口发送器"), ("存储器", "寄存器堆 · FIFO"), ("验证", "断言 · 形式"),
         ("指令集", "汇编器 · 模拟器"), ("单周期", "37 条指令"), ("CPU 验证", "对拍 · 随机"), ("五级流水", "切开数据通路"),
         ("冒险", "转发 · 冲刷"), ("陷入", "例外 · 中断"), ("SoC", "跑 C 程序"), ("FPGA", "时序 · 位流"),
         ("流片", "PRD · 工艺库"), ("标准单元", "面积 · 存储器"), ("时序分析", "关键路径 · 借时间"), ("跨时钟域", "同步器 · 异步 FIFO"),
         ("签核", "后端 · 清单")]
ROLES = ["io", "comb", "comb", "comb", "comb", "seq", "seq", "seq", "seq", "ctl", "ctl", "ctl", "ctl", "ctl", "mem", "mem", "mem",
         "gold", "gold", "gold", "gold", "gold"]
PARTS = [("第一篇　起步", 0, 3), ("第二篇　组合逻辑", 3, 5), ("第三篇　时序逻辑", 5, 9), ("第四篇　RV32I 处理器", 9, 14), ("第五篇　从核到系统", 14, 17),
         ("第六篇　走向芯片", 17, len(STOPS))]
ROW_START = [0, 9, 17]                          # 每一行从第几章开始；每一篇都完整地落在一行里


@fig("index_road")
def road():
    f = Fig(800, 456)
    bw, pitch, x0 = 72, 84, 26
    rows = (52, 196, 340)

    def row(k):
        return max(r for r, s in enumerate(ROW_START) if k >= s)

    def left(k):
        return x0 + pitch * (k - ROW_START[row(k)])

    for title, a, b in PARTS:
        y = rows[row(a)]
        f.group(left(a) - 4, y - 16, left(b - 1) + bw + 4 - (left(a) - 4), 96, title, role="io", size=11.5)
    boxes = []
    for k, ((name, made), role) in enumerate(zip(STOPS, ROLES)):
        y = rows[row(k)]
        b = f.box(left(k), y + 8, bw, 46, name, role=role, size=12)
        f.text(left(k) + 7, y + 16, f"{k}", 9.5, "f-ink2", anchor="start", mono=True, weight=700)
        f.text(b.cx, y + 66, made, 9.5, "f-ink2")
        boxes.append(b)
    for k in range(len(boxes) - 1):
        a, b = boxes[k], boxes[k + 1]
        if row(k) == row(k + 1):
            f.wire(a.r, "h", b.x, role="ink", width=1.4)
        else:                                   # 换行：从这一行的末尾绕到下一行的开头
            ymid = (rows[row(k)] + rows[row(k + 1)]) / 2 + 38
            f.wire(a.r, "h", 786, "v", ymid, "h", 12, "v", b.cy, "h", b.x, role="ink", width=1.4)
    f.text(400, 444, "每一章做出一样东西，后面接着用：第 4 章的 ALU、第 6 章的串口、第 7 章的寄存器堆，都原样装进了后面的处理器和 SoC；"
           "最后一篇综合的还是这颗处理器。", 11, "f-ink2")
    return f


@fig("index_build")
def build():
    f = Fig(800, 150)
    a = f.box(20, 40, 176, 56, "labs/ cpu/ soc/ fpga/", "随课代码", role="comb", size=12, mono=True)
    b = f.box(234, 40, 124, 56, "build.py", "逐条运行命令", role="ctl", size=13, mono=True)
    tools = f.box(226, 114, 140, 30, "iverilog · yosys · …", role="paper", size=10.5, mono=True)
    c = f.box(404, 22, 150, 40, "终端输出", role="mem", size=12.5)
    d = f.box(404, 74, 150, 40, "波形 · 原理图 · 图表", role="mem", size=12.5)
    e = f.box(604, 40, 176, 56, "book/*.html", "你正在读的网页", role="seq", size=13, mono=True)
    f.wire(a.r, "h", b.x, role="ink")
    f.wire(tools.t, "v", b.y2, role="ink", both=True)
    f.wire(b.r, "h", 381, "v", c.cy, "h", c.x, role="ink")
    f.wire(b.r, "h", 381, "v", d.cy, "h", d.x, role="ink")
    f.wire(c.r, "h", 579, "v", e.cy, "h", e.x, role="ink")
    f.wire(d.r, "h", 579, "v", e.cy, "h", e.x, role="ink", arrow=False)
    f.text(692, 118, "命令失败或结果不符 → 构建报错", 10.5, "t-hot", weight=650)
    return f
