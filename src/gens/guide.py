"""学习指南和首页共用的几个生成器：全书地图、学习计划、摸底测验。数据都来自登记表 src/book.py。"""
from __future__ import annotations

import json
from html import escape

import markup
from genlib import data_block, gen

SKIP = ("ref", "tools")
# 地图上的名字最多两行，在哪里断开由人来定；没有列出的就一行写完
FOLD = {k: v.split("|") for k, v in {
    "toolbox": "装好工具，|第一个电路", "gates": "从晶体管|到逻辑门", "latchff": "锁存器|与触发器", "bits": "位、向量|与数",
    "alu": "比较、移位|与 ALU", "muldiv": "乘、除|与小数", "calc": "七段显示|计算器",
    "clocked": "时钟、寄存器|与 <=", "timing": "时钟能|跑多快", "fsmd": "状态机|加数据通路", "debug": "出了错|怎么追", "mem": "存储器|与寄存器堆", "tinycpu": "四条指令|的处理器", "stream": "握手、FIFO|与仲裁",
    "simulator": "仿真器|怎么工作", "testbench": "自检、随机|与覆盖率", "oop": "面向对象|的测试台", "cocotb": "用 Python|写测试台",
    "isa": "RV32I|指令集", "iss": "指令集模拟器|与工具链", "single": "单周期|处理器", "multi": "多周期|处理器", "cpuverif": "把处理器|测到放心",
    "pipe1": "五级流水|（上）", "pipe2": "五级流水|（下）", "trap": "异常、中断|与特权级", "newinsn": "给处理器|加指令",
    "mext": "乘除法与|多周期部件", "cache1": "cache|（上）", "cache2": "cache|（下）",
    "bus": "总线|与互连", "soc": "SoC|与 C 程序", "periph": "外设、DMA|与中断控制器", "kernel": "写一个|小内核", "gdb": "用 GDB|调试处理器",
    "accel": "自定义指令与|矩阵加速器", "game": "做一台|游戏机",
    "fpga": "FPGA|里有什么", "closure": "布局布线|与时序收敛", "board": "上板|与板上调试",
    "tapeout": "芯片的一生|与工艺库", "spice": "晶体管级|仿真", "stdcell": "综合到|标准单元", "sta": "静态|时序分析", "cdc": "跨时钟域|与复位",
    "gds": "从网表|到版图", "signoff": "签核与|开源流片", "tinychip": "一颗自己的|小芯片", "readcores": "读懂|开源处理器",
    "silicon": "半导体|与晶体管", "fab": "晶圆厂里的|几百步", "analog": "基准、稳压|与锁相环", "node": "先进|工艺", "pdn": "供电、串扰|与电迁移", "padring": "整颗芯片：|焊盘与封口",
    "package": "封装|（上）", "advpkg": "封装（下）|2.5D 与 3D", "pcb": "电路板|怎样做出来", "schematic": "画原理图", "pcblayout": "布局|与布线", "si": "信号与|电源完整性", "bringup": "打样、焊接|与上电",
    "computer": "一台自己的|小电脑"}.items()}


def _chapters(pg) -> list[dict]:
    book = pg.book
    return [{"id": c["id"], "no": c["no"], "lb": c["label"], "t": c["short"], "s": FOLD.get(c["id"], [c["short"]]), "p": c["part"], "k": c["kind"], "m": c["minutes"], "x": c.get("exmin", 200 if c["kind"] == "chapter" else 0),
             "h": book.href(pg.ch["id"], c["id"]) if c["ready"] else None, "n": [x for x in c["needs"] if x in book.by_id]}
            for c in book.chapters if c["part"] not in SKIP]


def _course_data(pg) -> str:
    """地图和计划用同一份数据，一页里只嵌一次。"""
    if getattr(pg, "_course_data", False):
        return ""
    pg._course_data = True
    parts = [{"id": p["id"], "no": p["no"], "t": p["title"]} for p in pg.book.parts if p["id"] not in SKIP]
    return data_block("course-data", {"parts": parts, "ch": _chapters(pg)})


def _widget(pg, name: str, title: str, args: dict | None = None) -> str:
    pg.widgets.add(name)
    pg.stats["widget"] += 1
    hd = f'<div class="hd"><span class="tag">动手试</span>{markup.inline(title, pg)}</div>' if title else ""
    return (f'<div class="widget" data-w="{name}" data-args="{escape(json.dumps(args or {}, ensure_ascii=False))}">{hd}'
            '<div class="w-body"><noscript>这个部件需要浏览器开启 JavaScript。</noscript></div></div>')


@gen("skillmap")
def skillmap(pg, pos, kw, cap):
    """全书地图：每章一个圆点，悬停显示要先学什么、能接着学什么，学完的变绿。"""
    return _course_data(pg) + _widget(pg, "skillmap", cap)


@gen("planner")
def planner(pg, pos, kw, cap):
    """按目标和每周小时数排出每一周学哪几章。"""
    return _course_data(pg) + _widget(pg, "planner", cap)


@gen("placement")
def placement(pg, pos, kw, cap):
    """摸底测验。题目写在这里：每题挂在一章上，答错就从那一章开始。"""
    q = [
        ("gates", "两输入与非门（NAND）的输入是 1 和 0，输出是？", ["1", "0", "不确定的值 x"], "与非是“与”再取反。1 与 0 得 0，取反得 1。"),
        ("latchff", "上升沿触发的 D 触发器，`D` 在一个时钟上升沿之后 5 ns 才变化。`Q` 什么时候跟着变？",
         ["下一个上升沿", "马上", "5 ns 之后"], "触发器只在时钟沿看一眼输入。这一次变化要等下一个上升沿才被看到。"),
        ("bits", "`logic [3:0] a = 4'b1010;` 把 `a` 当成补码表示的有符号数，它是多少？",
         ["−6", "10", "−2"], "最高位的权是 −8：−8 + 2 = −6。同样四位，当无符号数看才是 10。"),
        ("comb", "`always_comb if (en) y = d;` 综合出来是什么？",
         ["锁存器", "选择器", "触发器"], "`en` 为 0 时没有说 `y` 该是什么，只好“保持原来的值”，这就是锁存器。多半不是你想要的。"),
        ("clocked", "`always_ff @(posedge clk) begin b <= a; c <= b; end`，一个上升沿过后，`c` 得到的是？",
         ["这个沿之前的 `b`", "这个沿之前的 `a`", "这个沿之后的 `b`"], "`<=` 先把右边全部按旧值算好，再一起更新。所以这是两级移位，不是一条直通线。"),
        ("timing", "布局布线报告了保持时间（hold）违例。把时钟频率降低一半，能解决吗？",
         ["不能，保持时间和时钟周期无关", "能", "要降到四分之一才行"], "保持时间要求数据在时钟沿之后再稳定一小会儿，路径太短才会违例。放慢时钟并不会让路径变长。"),
        ("stream", "valid / ready 握手，哪种做法会让两个模块互相等死？",
         ["发送方看到 ready 才拉高 valid，接收方看到 valid 才拉高 ready", "发送方先拉高 valid，再等 ready", "接收方平时就把 ready 拉高"],
         "两边都在等对方先动。规矩是：发送方有数据就拉高 valid，不许等 ready。"),
        ("formal", "有界检查（BMC）深度 20，没有找到反例。这说明什么？",
         ["从复位出发 20 个周期之内不会出错", "这个设计在任何时候都是对的", "随机试了 20 组输入都通过了"], "它确实试遍了所有输入，但只走了 20 步。第 21 步会不会错，要靠归纳证明。"),
        ("pipe2", "五级流水，forwarding 齐全。`lw x1, 0(x2)` 后面紧跟 `add x3, x1, x4`，还要停几个周期？",
         ["1", "0", "2"], "load 的数据在 MEM 级结束才拿到，而 add 在同一个周期就要用，来不及，只能停一个周期。"),
        ("trap", "定时器中断到来，`mepc` 里存的是什么？",
         ["还没有执行、回来以后要从它继续的那条指令的地址", "中断处理程序的地址", "定时器的比较值"], "处理程序的地址在 `mtvec`。`mret` 靠 `mepc` 回到被打断的地方。"),
        ("cache1", "两路组相联的 cache，每路 2 KB，一行 16 字节。index 有几位？",
         ["7", "8", "11"], "每路 2048 ÷ 16 = 128 行，也就是 128 个 set，log2(128) = 7。"),
        ("sta", "静态时序分析报告某条路径 slack = −0.3 ns，意思是？",
         ["数据比要求的时刻晚到了 0.3 ns", "还有 0.3 ns 的余量", "时钟偏斜是 0.3 ns"], "slack 是要求时间减去到达时间。负数就是迟到了，要把这条路改快，或者放慢时钟。"),
    ]
    items = []
    for ch, text, opts, why in q:
        c = pg.book.by_id[ch]
        items.append({"ch": ch, "lb": c["label"], "t": c["short"], "h": pg.book.href(pg.ch["id"], ch) if c["ready"] else None,
                      "q": markup.inline(text, pg), "o": [markup.inline(x, pg) for x in opts], "w": markup.inline(why, pg)})
    return data_block("placement-data", items) + _widget(pg, "placement", cap)
