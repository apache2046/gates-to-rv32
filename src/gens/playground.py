"""RV32 实验台：把指令表、示例程序、练习从它们各自的源头取来，嵌进页面。

指令表只有一份，在 tools/rvasm.py、rv_rvc.py、rvsim.py 里；这里原样导出给 src/widgets/playground_*.js 用，
所以那边加一条指令或一个 CSR，重新构建页面就有了。两边的行为是否一致由 tools/test_playground.py 核对。
示例程序和练习是 labs/playground/ 里的真实文件，在命令行里也能跑。
"""
from __future__ import annotations

import re
from math import gcd
from pathlib import Path

import markup
from genlib import data_block, gen, table

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "labs" / "playground"
WIDGETS = ROOT / "src" / "widgets"
SCRIPTS = ["playground_asm", "playground_sim", "playground_pipe", "playground_say", "playground_tasks", "playground_view"]


def isa_tables() -> dict:
    """汇编器和模拟器的全部数据表，键名是 JavaScript 一侧用的。"""
    import rv_rvc
    import rvasm
    import rvsim
    return {
        "abi": list(rvasm.ABI_NAMES), "regs": rvasm.REGISTERS, "csrs": rvasm.CSRS,
        "opcodes": {name: list(row) for name, row in rvasm.OPCODES.items()}, "arity": rvasm.ARITY,
        "pseudo": {f"{name}/{n}": forms for (name, n), forms in rvasm.PSEUDO.items()}, "pcrel": sorted(rvasm.PCREL),
        "insnOpcodes": rvasm.INSN_OPCODES, "dataSizes": rvasm.DATA_SIZES, "ignored": sorted(rvasm.IGNORED),
        "rvc": rv_rvc.TABLE, "rvcNonzeroImm": sorted(rv_rvc.NONZERO_IMM), "rvcNonzeroReg": rv_rvc.NONZERO_REG,
        "insns": {name: list(row) for name, row in rvsim.INSNS.items()}, "kinds": {name: list(row) for name, row in rvsim.KINDS.items()},
        "csrNames": {str(num): name for num, name in rvsim.CSR_NAMES.items()}, "otherCsrs": {str(num): name for num, name in rvsim.OTHER_CSRS.items()},
        "causes": {str(num): text for num, text in rvsim.CAUSE_NAMES.items()},
    }


# ───────────────────────── 示例程序 ─────────────────────────
# 每个：文件名、标题、看什么（行内标记）、打开时的样子（ref 数据区先看哪个标号，reg 寄存器用什么格式显示，pipe 流水线从第几个周期看起）、停机时应有的结果
EXAMPLES = [
    ("first", "第一个程序", [
        "点“单步”四次，看哪个寄存器变色。每执行一条，pc 加 4，因为一条指令占 4 个字节。",
        "把编辑器切到“汇编结果”：`li` 不是真指令，汇编器把它写成了 `addi t0, x0, 3`。",
        "停在 `add` 这一行时看右边的机器码：三个寄存器号各占 5 位，位置和别的指令都一样。"], {}, {"a0": 5}),
    ("arraysum", "数组求和", [
        "存储器窗口已经对准 `nums`。`t0` 每圈加 4，正好指向下一个字；−3 在存储器里是 `fffffffd`。",
        "下面的流水线里，`lw` 后面紧跟着用 `t2` 的 `add`，每圈停 1 个周期。把 `add` 和 `addi` 两行对调，stall 就没有了。"], {"mem": "nums"}, {"a0": 50}),
    ("strlen", "字符串的长度", [
        "字符一个占 1 个字节，所以用 `lbu`，地址每次加 1。结尾的 0 不算在长度里。",
        "结果是 11，不是 7：“自学”两个字用 UTF-8 编码，各占 3 个字节。在存储器窗口里切到“字节”数一数。",
        "`call` 和 `ret` 时盯住 `ra`：去的时候存进返回地址，回来时靠它。"], {"mem": "text", "unit": "byte"}, {"a0": 11}),
    ("call", "函数调用与栈", [
        "存储器窗口跟着 `sp` 走。进入 `far` 时 `sp` 往下挪 16，`ra` 和 `s0` 的旧值存在里面，返回之前原样取回。",
        "`far` 调用 `abs` 两次，`ra` 被改了两次。删掉存取 `ra` 的那两行再运行：`far` 的 `ret` 回不到主程序，又跳回第二个 `call` 后面，接着就读到了 RAM 外面，机器停下报错。",
        "每一次 `call` 和 `ret`，流水线都要白费 2 个周期：看“五级流水”下面的账本。"], {"mem": "sp"}, {"a0": 42}),
    ("fib", "递归", [
        "把速度调到每秒 30 条再运行，看 `sp` 一层一层往下、又一层一层回来。每一层用 16 个字节，最深的时候有 5 层。",
        "停在 `call fib` 上点“步过”：整个调用一次做完，停在它的下一条。",
        "25 次调用，算的却只是 fib(6)：fib(4) 被算了 2 遍，fib(3) 被算了 3 遍。递归好写，不一定快。"], {"mem": "sp"}, {"a0": 8}),
    ("bubble", "冒泡排序", [
        "存储器窗口已经切到有符号数。在 `pass` 那一行设断点，每点一次“运行”就走完一趟：最大的数沉到最后。",
        "交换两个数要两次读、两次写：RV32I 没有直接交换存储器内容的指令。",
        "把 `ble` 改成 `bleu` 再运行：负数被当成很大的无符号数，全排到了后面。"], {"mem": "nums", "mfmt": "dec"}, {"s1": 0}),
    ("hazards", "三种 hazard", [
        "往下看“五级流水”。开关全开时，结果都对，多花的周期只有两种：一次 stall、一次 flush。",
        "只关 forwarding：① 的三条都用了 `t0` 的旧值 100，② 也没拿到新值。只关 load-use stall：② 的 `a3` 用的是 `lw` 算出的*地址*。只关 flush：③ 后面的两条被执行了。",
        "点图上标红的格子，下面会说清它用错了哪个值、对的值当时在哪里。"], {}, {"a0": 6, "a1": 7, "a2": 8, "a3": 1001, "a4": 0}),
    ("branch", "循环与分支的代价", [
        "两种写法都得到 78。流水线的账本里，`bnez t0, one` 白费 ‹branch/one› 个周期，`bnez t0, three` 只白费 ‹branch/three› 个。",
        "写法二一圈做三个数的事，叫*循环展开*。代价是代码变长，而且要求总数是 3 的倍数。"], {}, {"a0": 78, "a1": 78}),
    ("mul", "移位相加做乘法", [
        "寄存器已经切到二进制。单步看 `a1` 左移、`a2` 右移：`a2` 最低位是 1 的那几轮，`a1` 被加进 `a0`。这就是竖式乘法。",
        "圈数取决于乘数里最高的那个 1 在第几位。把两个数对调（11 × 13），圈数不变；换成 13 × 1000 再看。"], {"fmt": "bin"}, {"a0": 143}),
    ("puthex", "打印十六进制", [
        "输出在右下角的“串口”里。程序往 `0x1000_0000` 写一个字节，那里就多一个字符：这叫存储器映射 I/O。",
        "数字 0 – 9 和字母 A – F 在字符表里不挨着，所以 10 以上要多加 7。去掉那一行，看 `B` 变成了什么。"], {}, {"s2": -4}),
    ("echo", "从串口收字符", [
        "先点“运行”，再到右下角的输入框里敲几个字母，按回车发送。敲一个句点，程序就停。",
        "没有输入的时候，它一直在读状态寄存器的那三行里转：这叫*轮询*，简单，但处理器什么别的也干不了。"], {}, {}),
    ("trap", "一次 trap 的来回", [
        "这个程序用到 CSR。单步走过 `ecall`：pc 跳到 `handler`，`mepc` 记下从哪里来，`mcause` 记下为什么来（11 = M 态的 `ecall`）。",
        "删掉给 `mepc` 加 4 的那一行：`mret` 又回到 `ecall`，打印停不下来。",
        "下面的流水线只实现了 RV32I，遇到 `csrw` 会当成非法指令停下。会处理 trap 的流水线在 [[trap]]。"], {"csr": True}, {"a0": 75}),
]


# ───────────────────────── 练习 ─────────────────────────
def _s32(v: int) -> int:
    return (v & 0xFFFF_FFFF ^ 0x8000_0000) - 0x8000_0000


def _case(name: str, put: dict, **want) -> dict:
    return {"name": name.replace("-", "−"), "set": put, "want": want}


def _tasks() -> list[dict]:
    """每道：id、星数、标题、题目、提示、几组输入和应有的结果。结果在这里用 Python 算出来，不靠参考答案。"""
    def tree(nodes: dict, root) -> int:
        return 0 if not root else nodes[root][0] + tree(nodes, nodes[root][1]) + tree(nodes, nodes[root][2])
    trees = [("五个节点", {"n1": [5, "n2", "n3"], "n2": [3, 0, "n4"], "n3": [8, "n5", 0], "n4": [4, 0, 0], "n5": [1, 0, 0]}, "n1"),
             ("一条向右的链", {"n1": [1, 0, "n2"], "n2": [20, 0, "n3"], "n3": [300, 0, "n4"], "n4": [-4, 0, "n5"], "n5": [50, 0, 0]}, "n1"),
             ("只有根", {"n3": [-7, 0, 0]}, "n3"), ("空树", {}, 0)]
    arrays = [[4, -1, 0, -9, 7], [], [-3], [1, 2, 3, 4, 5, 6, 7, 8], [-1, -2, -3, -4, -5, -6, -7, -0x8000_0000]]
    keep = {"s0": 111, "s1": 222, "sp": 0x10000}
    return [
        {"id": "line", "stars": 1, "title": "不用乘法算 5x + 7", "text": "`x` 已经读进 `t0`。算出 5 × x + 7，放进 `a0`。不许用乘法指令，也不需要循环。",
         "hints": ["乘以 2 的幂就是左移。5x 可以拆成哪两个这样的数相加？"],
         "cases": [_case(f"x = {x}", {"x": [x]}, regs={"a0": _s32(5 * x + 7)}) for x in (3, 0, -10, 1000, 0x4000_0000)]},
        {"id": "larger", "stars": 1, "title": "两个数里大的那个", "text": "`x` 和 `y` 是有符号数，已经读进 `a0`、`a1`。让 `a0` 等于大的那个。",
         "hints": ["先假设 `a0` 就是答案。什么时候需要改？", "有符号比较用 `bge` / `blt`，不是带 u 的那几条。"],
         "cases": [_case(f"x = {x}，y = {y}", {"x": [x, y]}, regs={"a0": max(x, y)}) for x, y in ((3, 9), (9, 3), (-5, 2), (-5, -7), (0x7FFF_FFFF, -1), (4, 4))]},
        {"id": "negatives", "stars": 1, "title": "数一数有几个负数", "text": "`nums` 里有 `n` 个有符号数，数出其中负数的个数，放进 `a0`。`n` 可能是 0。",
         "hints": ["循环要在取数*之前*判断还剩几个，否则 `n` 是 0 时会多取一个。", "`sltz t2, t2` 在 `t2` 是负数时得 1，否则得 0：可以直接加进去，不用跳转。"],
         "cases": [_case(f"{len(a)} 个数", {"n": [len(a)], "nums": (a + [-1] * 8)[:8]}, regs={"a0": sum(v < 0 for v in a)}) for a in arrays]},
        {"id": "upper", "stars": 2, "title": "小写变大写", "text": "把 `text` 里的小写字母原地改成大写，别的字符不动。字符串以 0 结尾。",
         "hints": ["`'a'` 是 97，`'A'` 是 65，差 32。一个字符只有落在 `'a'` 到 `'z'` 之间才改。", "用 `lbu` 取、用 `sb` 写回。用 `sw` 会把后面三个字符一起冲掉。"],
         "cases": [_case(f'"{s}"', {"text": s}, strings={"text": s.upper()}) for s in ("hello, RV32", "a{z}`", "Zz", "", "no 1 can stop me")]},
        {"id": "ones", "stars": 2, "title": "数出 1 的个数", "text": "数出 `x` 的二进制里有几个 1，放进 `a0`。",
         "hints": ["最直接的办法：看最低位，加进去，右移一位，转 32 圈。用 `srli`，不能用 `srai`。", "`x & (x − 1)` 会把最低的那个 1 去掉。用它，有几个 1 就转几圈。"],
         "cases": [_case(f"x = {x:#x}", {"x": [x]}, regs={"a0": bin(x).count("1")}) for x in (0x1234_5678, 0, 0xFFFF_FFFF, 0x8000_0001, 0x8000_0000)]},
        {"id": "reverse", "stars": 2, "title": "把数组倒过来", "text": "把 `nums` 里的 `n` 个数原地倒过来，第一个和最后一个对调，依此类推。`n` 可能是 0 或 1。",
         "hints": ["两个指针，一个从头往后，一个从尾往前，碰上就停。", "最后一个元素的地址是 `nums + 4 × (n − 1)`。地址之间比大小用无符号的 `bgeu`。"],
         "cases": [_case(f"{len(a)} 个数", {"n": [len(a)], "nums": a + [99] * (8 - len(a))}, words={"nums": a[::-1] + [99] * (8 - len(a))}) for a in ([1, 2, 3, 4, 5], [6, -7], [8], [], [1, 2, 3, 4, 5, 6, 7, 8])]},
        {"id": "gcd", "stars": 2, "title": "最大公约数，写成函数", "text": "写出函数 `gcd`：参数在 `a0`、`a1`，返回它们的最大公约数。主程序调用之后还要用 `s0`、`s1` 和 `sp`，它们必须原样不变。不许用除法指令。",
         "hints": ["辗转相除：gcd(a, 0) = a，gcd(a, b) = gcd(b, a 除以 b 的余数)。没有除法，余数可以靠反复减 b 得到。", "只用 `t` 和 `a` 开头的寄存器，就什么都不用保存。"],
         "cases": [_case(f"gcd({x}, {y})", {"x": [x], "y": [y]}, regs={"a0": gcd(x, y), **keep}) for x, y in ((48, 18), (17, 5), (9, 0), (21, 21), (270, 192))]},
        {"id": "decimal", "stars": 2, "title": "打印十进制", "text": "把无符号数 `x` 用十进制打印到串口（地址 `0x1000_0000`），前面不要多余的 0；`x` 是 0 时打印一个 `0`。不许用除法指令。",
         "hints": ["从最高位开始：能减几次 1000000000，那一位就是几；然后换 100000000……把这些数放在一张表里。", "用一个寄存器记住“已经打印过非 0 的数字没有”。个位不管是几都要打印。"],
         "cases": [_case(f"x = {x}", {"x": [x]}, uart=str(x)) for x in (2026, 0, 7, 1000, 4_294_967_295)]},
        {"id": "tree", "stars": 3, "title": "递归：二叉树求和", "text": "每个节点是三个字：值、左孩子的地址、右孩子的地址，没有孩子就是 0。写出递归函数 `sum`，返回整棵树的值加起来是多少。",
         "hints": ["空树（地址是 0）的和是 0，这是递归的出口。", "调用左边之后还要用到这个节点的地址，调用右边之后还要用到左边的和：它们要么放进 `s` 寄存器，要么放在栈上。用了 `s` 寄存器，就得先把旧值存好。"],
         "cases": [_case(name, {"root": [root], **nodes}, regs={"a0": tree(nodes, root), "sp": 0x10000}) for name, nodes, root in trees]},
        {"id": "schedule", "stars": 3, "title": "在流水线上快起来", "text": "程序已经是对的，但在五级流水线上要 ‹ex/schedule› 个周期。改写它，让 `a0` 的结果不变，周期数减到 60 以内。元素固定是 8 个。",
         "hints": ["先看“五级流水”下面的账本，周期花在哪两种地方。", "stall：在 `lw` 和用它的指令之间，塞一条本来就要做的、不相干的指令。跳转：一圈做两个元素，就少跳一半。", "每个数都乘 2 再加 1，再求和。能不能先求和，最后只乘一次、加一次？"],
         "cases": [_case(name, {"nums": a}, regs={"a0": sum(2 * v + 1 for v in a)}, cycles=60) for name, a in (("原来的数", [4, 9, 2, 7, 5, 1, 8, 6]), ("换一组数", [100, -3, 0, 55, -200, 7, 7, 31]))]},
    ]


TASKS = _tasks()


def pipeline_cost(text: str, limit: int = 200_000) -> dict:
    """五级流水要多少个周期，只看指令集模拟器的执行记录就能算：每条 1 个，开头装满流水线 4 个，load-use stall 1 个，跳转和成立的分支 2 个。
    页面上的模型是逐周期算的，这里是另一种算法；两边的总数由 tools/test_playground.py 核对。"""
    import rvasm
    import rvsim
    sim, stalls, flushes = rvsim.Sim("small", "rv32i"), 0, {}
    sim.load_words(rvasm.assemble(text).words)
    loaded = 0                                            # 上一条是 load 时，它写的寄存器
    while not sim.done and sim.count < limit:
        r = sim.step()
        i = rvsim.decode(r.insn)
        kind = rvsim.INSNS[i.name][0]
        reads = {i.rs1, i.rs2} if kind in "RSB" else {i.rs1} if kind in ("I", "SH", "L") else set()
        stalls += loaded != 0 and loaded in reads
        loaded = i.rd if i.name in rvsim.LOADS else 0
        if i.name in ("jal", "jalr") or r.next_pc != r.pc + 4 and i.name in rvsim.TAKEN:
            flushes[r.pc] = flushes.get(r.pc, 0) + 2
    return {"insns": sim.count, "stalls": stalls, "flush": flushes, "cycles": sim.count + 4 + stalls + sum(flushes.values())}


def numbers(text: str) -> str:
    """把说明文字里的 ‹练习› 换成它要的周期数，‹示例/标号› 换成跳回这个标号的分支白费的周期数：数字总是现算的。"""
    import rvasm

    def fill(m: re.Match) -> str:
        name, _, label = m.group(1).rpartition("/")
        if name in ("ex", "sol"):
            return str(pipeline_cost(source(m.group(1)))["cycles"])
        img = rvasm.assemble(source(name))
        at = [addr for addr, _, src in img.listing if re.search(rf"\b{label}\s*(#|$)", src) and not src.startswith(label)]
        return str(sum(pipeline_cost(source(name))["flush"].get(a, 0) for a in at))
    return re.sub(r"‹([\w/]+)›", fill, text)


def source(name: str) -> str:
    return (LAB / f"{name}.s").read_text(encoding="utf-8")


# 页面下半部分的表：这个例子讲什么，在哪一章细讲
ABOUT = {
    "first": ("`li`、`add`、`addi`、`ebreak`：最小的完整程序", "isa"), "arraysum": ("取数、循环、地址每次加 4", "isa"), "strlen": ("按字节取数，第一个函数", "isa"),
    "call": ("`ra` 为什么要存，`sp` 怎样借还，`s` 寄存器的约定", "isa"), "fib": ("一层套一层的调用，栈的深浅", "isa"), "bubble": ("两重循环，有符号与无符号比较", "isa"),
    "hazards": ("数据 hazard、load-use、控制 hazard 各一处", "pipe1"), "branch": ("跳转的代价，循环展开", "pipe2"), "mul": ("移位、取最低位、提前结束", "muldiv"),
    "puthex": ("往串口写字符，数字变成字符", "iss"), "echo": ("轮询，读设备的状态寄存器", "soc"), "trap": ("`ecall`、`mtvec`、`mepc`、`mret`", "trap"),
}


def page_data(pg) -> dict:
    """部件用的全部数据。说明文字在这里就变成 HTML，页面脚本不用再解析标记。"""
    def html(t: str) -> str:
        return markup.inline(numbers(t), pg)
    return {
        "ref": pg.book.href("playground", "rv32ref"),
        "tables": isa_tables(),
        "examples": [{"id": name, "title": title, "looks": [html(t) for t in looks], "text": source(name), **opt} for name, title, looks, opt, _ in EXAMPLES],
        "tasks": [{"id": t["id"], "stars": t["stars"], "title": t["title"], "html": html(t["text"]), "hints": [html(x) for x in t["hints"]], "cases": t["cases"],
                   "text": source(f"ex/{t['id']}"), "sol": source(f"sol/{t['id']}")} for t in TASKS],
    }


@gen("playground")
def playground(pg, pos, kw, cap):
    """实验台本身：样式、数据、容器。脚本是 src/widgets/playground*.js。"""
    pg.widgets.update(["playground", *SCRIPTS])
    pg.stats["widget"] += 1
    css = (WIDGETS / "playground.css").read_text(encoding="utf-8")
    return (f"<style>{css}</style>" + data_block("playground-data", page_data(pg))
            + '<div class="widget" data-w="playground" data-args="{}"><div class="w-body"><noscript>实验台需要浏览器开启 JavaScript。</noscript></div></div>')


def _open(name: str) -> str:
    return f'<button type="button" class="go" data-play="{name}">打开</button>'


@gen("playground_examples")
def examples(pg, pos, kw, cap):
    """示例程序的清单，点“打开”装进实验台。"""
    rows = [[title, markup.inline(ABOUT[name][0], pg), markup.inline(f"[[{ABOUT[name][1]}]]", pg), _open(name)] for name, title, *_ in EXAMPLES]
    return table(["程序", "讲什么", "细讲在", ""], rows, cls="pg-table")


@gen("playground_tasks")
def tasks(pg, pos, kw, cap):
    """十道练习的清单；通过的会打勾。"""
    rows = [[str(k), f'<span class="stars">{"★" * t["stars"]}</span>', t["title"], markup.inline(numbers(t["text"]), pg), f'<span class="pass" data-pass="{t["id"]}"></span>' + _open("task-" + t["id"])]
            for k, t in enumerate(TASKS, 1)]
    return table(["", "难度", "题目", "要求", ""], rows, align="r", cls="pg-table")


def sources() -> list[tuple[str, str]]:
    """全部示例、练习骨架和参考答案的源代码（测试用）。"""
    return [(name, source(name)) for name, *_ in EXAMPLES] + [(f"{kind}/{t['id']}", source(f"{kind}/{t['id']}")) for t in TASKS for kind in ("ex", "sol")]
