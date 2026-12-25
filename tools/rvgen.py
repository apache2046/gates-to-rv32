#!/usr/bin/env python3
"""rvgen —— 随机程序生成器：指令是随机的，但一定会停机，而且结果和处理器的快慢无关。

用法：
  python3 tools/rvgen.py --seed 7 --len 300 -o prog.s
        生成一个程序（汇编文本）
  python3 tools/rvgen.py --emit 目录 --count 20 --seed 1
        生成并汇编一批：r种子.s、r种子.hex
  python3 tools/rvgen.py --run --vvp tb.vvp --out 目录 --count 20
        生成一批，逐个在 RTL 上仿真，和 rvsim 逐条对照
被测的处理器
  --map small|platform    存储器地图，默认 small：ebreak 停机；platform：写关机口停机
  --isa 名字              能用哪些指令，例如 rv32im_zicsr；默认 small 是 rv32i，platform 是全部
旋钮（同一个种子、同样的旋钮，生成的程序永远相同）
  --len N                 大约多少条指令（默认 300）
  --mix 类=比例,…         各类指令的相对比例，没提到的用默认值；--mix list 打印全部类别和默认值
  --wide                  再加上平常没有的三类：back 往回跳的 jal；far 跳得很远，分支和 jal 的距离贴着编码的上限；
                          wrap 基址加偏移越过 2^32 绕回来。有 far 的程序会变长，最多约 23 KiB，几乎全是从不执行的空白
  --near P  --dist N      源寄存器有 P 的概率取自最近 N 条指令写过的寄存器（默认 0.4、4）：越大，数据相关越密
  --x0 P                  目的寄存器是 x0 的概率（默认 0.01）
  --data 字节数           数据区大小（默认 256；要试 cache 就给 64K）
  --hot P                 访存地址有 P 的概率取自最近用过的（默认 0.3）：越大，存了马上取的情形越多
  --compress P            有多大比例的指令块使用压缩指令（默认 0.5，要有 c；0 = 一条 16 位的也没有）
  --irq N                 打开定时器中断，handler 每次把下一次定在 N 个 tick 之后（要有 zicsr；太小就没空执行程序，至少 100）
  --self-irq              中断只由程序自己引起：写 msip，或者把 mtimecmp 写成 0。什么时候来，和处理器的快慢无关，
                          所以结果可以和别的模拟器直接比较
  --plic                  再加上外部中断：串口的“发送空”经过 PLIC（要有这两个设备）
  --inject N              不用自己的定时器：把 +irq=N 交给测试台，由它定期请求中断
  --timing P              读 cycle、time、mtime 的比例（默认 0：它们的读数因处理器而异，只有逐条对照时能用）
  --no-traps              不要会引发异常的指令
  --dummy-sc              handler 返回之前执行一条 sc.w，作废 lr 的预约（Linux 也这么做）：进 trap 时预约还在不在，
                          规范没有规定，和别的模拟器比较时要用它

程序的样子：先给寄存器装上初值，中间是一长串“块”，最后停机；后面放着 handler、几个小函数和数据区。
怎样做到“随机但安全”：
  * s0 永远指向数据区，s1 是循环计数器，有压缩指令时 sp 也指向数据区：随机指令不改写它们；
  * 只有块的第一条指令可以当跳转目标，块和块之间只往前跳；往回跳只出现在次数固定的循环里，
    或者各段代码恰好执行一次的地方（back、far），所以程序一定会结束；
  * 引发异常的指令由 handler 跳过；ecall 在 M 态和 U 态之间来回切换。handler 用完的寄存器全部还原。
"""
from __future__ import annotations

import argparse
import random
import re
import subprocess
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import rv_rvc  # noqa: E402
import rvasm  # noqa: E402
import rvsim  # noqa: E402

# 类别：(默认比例, 需要的扩展, 说明)
MIX = {
    "alu": (36, "", "算术、逻辑、移位、比较、lui、auipc"),
    "const": (6, "", "把 0、-1、0x80000000 这类特殊的数装进寄存器"),
    "load": (12, "", "读内存；有时紧跟在写同一个地方的指令后面"),
    "store": (10, "", "写内存"),
    "branch": (12, "", "往前的条件分支"),
    "jump": (4, "", "往前的 jal、jalr（目标的最低位有时故意是 1）"),
    "call": (3, "", "调用一个小函数，再返回"),
    "loop": (3, "", "次数固定的小循环"),
    "window": (2, "", "让 s0 指向数据区的另一处（数据区大于 4 KiB 时）"),
    "fence": (1, "", "fence"),
    "muldiv": (8, "m", "乘除法"),
    "amo": (4, "a", "amoadd.w 这类原子读改写"),
    "lrsc": (3, "a", "lr.w 和 sc.w；有时地址不同，sc 应当失败"),
    "stack": (1, "c", "sp 加减 16 的倍数，再还原"),
    "hint": (1, "c", "目的寄存器是 x0 的压缩指令：什么都不做"),
    "patch": (1, "zifencei", "改写后面的一条指令，执行 fence.i，再执行它"),
    "csr": (6, "zicsr", "读写 CSR，包括不存在的和只读的"),
    "illegal": (1, "zicsr", "非法指令：合法的机器码翻转一两位，或保留的压缩编码"),
    "misaligned": (1, "zicsr", "不对齐的读写"),
    "fault": (0.5, "zicsr", "访问不存在的地址，或者跳过去"),
    "badjump": (0.5, "zicsr", "跳到不是 4 字节对齐的地址（没有压缩指令时才是异常）"),
    "ecall": (1, "zicsr", "ecall：在 M 态和 U 态之间切换"),
    "ebreak": (0.5, "zicsr", "ebreak（大地图里是断点异常）"),
    "soft": (0.5, "zicsr", "给自己发一个软件中断，有时和定时器中断一起（用了 --irq 或 --self-irq 时）"),
    "external": (0.5, "zicsr", "打开串口的发送中断，引来一个外部中断（用了 --plic 时）"),
    "wfi": (0.5, "zicsr", "wfi（用了 --irq 时）"),
    "back": (0, "", "往回跳的 jal：打乱了次序的几段代码，或者用 jal 跳回开头的循环"),
    "far": (0, "", "跳得很远的分支和 jal，距离贴着编码的上限"),
    "wrap": (0, "", "基址加偏移越过 2^32，绕到地址的另一头"),
}
WIDE = {"back": 4, "far": 2, "wrap": 4}                          # --wide 时这三类的比例
# far 用的指令：(往回最多跳多少字节, 机器码占几个字节)。往前最多是它减 2
FAR = {"b": (4096, 4), "cb": (256, 2), "cj": (2048, 2)}
TRAPPING = ("illegal", "misaligned", "fault", "badjump", "ecall", "ebreak")
CORNERS = [0, 1, -1, 2, -2, 0x7FFF_FFFF, -0x8000_0000, 0x7FFF, 0x8000, 0xFF, 0x80, 0x5555_5555]
COMPARES = "beq bne blt bge bltu bgeu".split()
WIDTH = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4, "sb": 1, "sh": 2, "sw": 4}
AMOS = [n for n in rvsim.AMOS if n != "sc.w"]
HOLES = [0x4000_0000, 0x5432_1000, 0x7FFF_F000, 0xC000_0000, 0xFFFF_F000]          # 什么都没有的地址
MSIP, MTIMECMP, MTIME, FINISHER = 0x0200_0000, 0x0200_4000, 0x0200_BFF8, 0x0010_0000
PLIC, UART = 0x0C00_0000, 0x1000_0000


@dataclass
class Knobs:
    length: int = 300
    map: str = "small"
    isa: str = ""
    mix: dict = field(default_factory=dict)
    near: float = 0.4
    dist: int = 4
    x0: float = 0.01
    data: int = 256
    hot: float = 0.3
    compress: float = 0.5
    irq: int = 0
    self_irq: bool = False
    plic: bool = False
    inject: int = 0
    timing: float = 0.0
    traps: bool = True
    dummy_sc: bool = False
    wide: bool = False


class Generator:
    """generate() 的状态。每一类指令是一个同名的方法，返回一个块：几行汇编。"""

    def __init__(self, seed: int, k: Knobs):
        if k.data < 256 or k.data % 64:
            raise ValueError("--data 至少 256，而且是 64 的倍数")
        self.k, self.rng = k, random.Random(seed)
        self.sim = rvsim.Sim(k.map, k.isa or None)               # 只用来问“这条指令合不合法”
        self.ext, self.platform = self.sim.ext, k.map == "platform"
        self.interrupts = bool(k.irq or k.self_irq or k.inject or k.plic)
        self.handler = "zicsr" in self.ext and (k.traps or self.interrupts)
        fixed = ["zero", "s0", "s1"] + (["sp"] if "c" in self.ext else [])
        self.free = [r for r in rvsim.ABI if r not in fixed]     # 可以当目的寄存器的
        self.small = [r for r in self.free if r in ("s0", "s1", "a0", "a1", "a2", "a3", "a4", "a5")]
        self.recent: deque[str] = deque(maxlen=max(k.dist, 1))   # 最近写过的寄存器
        self.used: deque[int] = deque(maxlen=4)                  # 最近用过的地址（相对 s0）
        self.squeeze = False                                     # 这个块要不要压缩
        self.blocks: list[list[str]] = []
        self.reach = min(k.data, 4096) // 2                      # s0 前后各能到多远
        self.rvc = "c" in self.ext and k.compress > 0
        self.trips = {kind: [] for kind in FAR if kind == "b" or self.rvc}       # far 的每一趟回到第几块
        self.weights = self._weights()

    def _weights(self) -> dict[str, float]:
        for name in self.k.mix:
            if name not in MIX:
                raise ValueError(f"--mix 里没有 {name} 这一类（有：{' '.join(MIX)}）")
        off = set() if self.k.traps else set(TRAPPING)
        off |= {"ebreak", "fault"} if not self.platform else set()
        off |= {"badjump"} if "c" in self.ext else set()
        off |= {"window"} if self.k.data <= 4096 else set()
        off |= {"hint"} if self.k.compress == 0 else set()
        off |= {"soft"} if not (self.k.irq or self.k.self_irq) else set()
        off |= {"wfi"} if not self.k.irq else set()
        off |= {"external"} if not self.k.plic else set()
        # 大地图的 RAM 不在地址的两头，绕过去只能引发异常
        off |= {"wrap"} if self.platform and not (self.handler and self.k.traps) else set()
        usual = {name: WIDE.get(name, w) if self.k.wide else w for name, (w, _, _) in MIX.items()}
        return {name: self.k.mix.get(name, usual[name]) for name, (_, ext, _) in MIX.items()
                if name not in off and (not ext or ext in self.ext)}

    # ---- 随机数：只用 random()，它的数列在各个 Python 版本里都一样
    def rand(self, n: int) -> int:
        return int(self.rng.random() * n)

    def pick(self, items):
        return items[self.rand(len(items))]

    def chance(self, p: float) -> bool:
        return self.rng.random() < p

    # ---- 操作数
    def src(self) -> str:
        if self.recent and self.chance(self.k.near):
            return self.pick(self.recent)
        return self.pick(self.small if self.squeeze and self.chance(0.6) else rvsim.ABI)

    def dest(self, avoid: tuple = ()) -> str:
        if self.chance(self.k.x0):
            return "zero"
        pool = self.small if self.squeeze and self.chance(0.6) else self.free
        rd = self.pick([r for r in pool if r not in avoid])
        self.recent.append(rd)
        return rd

    def temp(self, avoid: tuple = ()) -> str:
        """随便借一个寄存器放地址：不能是 x0。"""
        rd = self.pick([r for r in self.free if r not in avoid])
        self.recent.append(rd)
        return rd

    def offset(self, size: int) -> int:
        """相对 s0 的偏移，按 size 对齐，不出数据区。"""
        if self.used and self.chance(self.k.hot):
            at = self.pick(self.used)
        else:
            at = self.rand(2 * self.reach) - self.reach
        self.used.append(at)
        return at // size * size

    def ahead(self) -> str:
        """前面几块之内的一个跳转目标。"""
        return f"B{len(self.blocks) + 1 + self.rand(4)}"

    # ---- 单条的、不改变控制流的指令
    def tiny(self, avoid: tuple = ()) -> list[str]:
        """一定能写成 16 位的指令。"""
        rd = self.pick([r for r in self.small if r not in avoid])
        rs, any_rs, any_rd, n = self.pick(self.small), self.src(), self.dest(avoid), self.rand(32)
        kind = self.rand(10)
        if kind != 7:
            self.recent.append(rd)
        return [[f"{self.pick(['sub', 'xor', 'or', 'and'])} {rd}, {rd}, {rs}",
                 f"add {rd}, {rd}, {any_rs}", f"mv {any_rd}, {rs}",
                 f"addi {rd}, {rd}, {self.pick([n + 1 - 32, max(n, 1)])}",
                 f"li {any_rd}, {self.pick([n, n - 32])}",
                 f"{self.pick(['srli', 'srai', 'slli'])} {rd}, {rd}, {max(n, 1)}",
                 f"andi {rd}, {rd}, {self.pick([n, n - 32])}",
                 f"sw {rs}, {4 * n}(s0)", f"lw {rd}, {4 * n}(s0)",
                 f"addi {rd}, sp, {4 * (1 + self.rand(255))}"][kind]]

    def alu(self, avoid: tuple = ()) -> list[str]:
        if self.squeeze and self.chance(0.7):
            return self.tiny(avoid)
        kind, rs1 = self.rand(100), self.src()
        rd = self.dest(avoid)
        if kind < 45:
            return [f"{self.pick(rvsim.REGS)} {rd}, {rs1}, {self.src()}"]
        if kind < 75:
            imm = self.pick([0, 1, -1, 2047, -2048, self.rand(4096) - 2048, self.rand(64) - 32,
                             self.rand(64) - 32])
            return [f"{self.pick(rvsim.IMMS)} {rd}, {rs1}, {imm}"]
        if kind < 90:
            op = self.pick(rvsim.SHIFTS)
            return [f"{op} {rd}, {rs1}, {self.pick([0, 1, 31, self.rand(32), self.rand(32)])}"]
        hi20 = self.pick([self.rand(1 << 20), self.rand(32), 0xFFFFF])
        return [f"{'lui' if kind < 95 else 'auipc'} {rd}, {hi20}"]

    def const(self, avoid: tuple = ()) -> list[str]:
        value = self.pick(CORNERS) if self.chance(0.7) else self.rand(1 << 32) - (1 << 31)
        return [f"li {self.dest(avoid)}, {value}"]

    def load(self, avoid: tuple = ()) -> list[str]:
        if "c" in self.ext and self.chance(0.25):
            return [f"lw {self.dest(avoid)}, {4 * self.rand(min(self.k.data, 256) // 4)}(sp)"]
        op = self.pick(rvsim.LOADS + ["lw", "lw"])
        if self.chance(0.15):                                    # 刚写进去的马上读出来，宽度不一定相同
            st, at = self.pick(rvsim.STORES), self.offset(4)
            return [f"{st} {self.src()}, {at + self.rand(4) // WIDTH[st] * WIDTH[st]}(s0)",
                    f"{op} {self.dest(avoid)}, {at + self.rand(4) // WIDTH[op] * WIDTH[op]}(s0)"]
        return [f"{op} {self.dest(avoid)}, {self.offset(WIDTH[op])}(s0)"]

    def store(self, avoid: tuple = ()) -> list[str]:
        if "c" in self.ext and self.chance(0.25):
            return [f"sw {self.src()}, {4 * self.rand(min(self.k.data, 256) // 4)}(sp)"]
        op = self.pick(rvsim.STORES + ["sw"])
        return [f"{op} {self.src()}, {self.offset(WIDTH[op])}(s0)"]

    def muldiv(self, avoid: tuple = ()) -> list[str]:
        if self.chance(0.15):                                    # 两个特殊的数：0x80000000 ÷ -1、除以 0……
            x, y = self.pick([(-0x8000_0000, -1), (self.pick(CORNERS), 0),
                              (self.pick(CORNERS), self.pick(CORNERS))])
            a = self.temp(avoid)
            b = self.temp((*avoid, a))
            return [f"li {a}, {x}", f"li {b}, {y}",
                    f"{self.pick(rvsim.MULDIV)} {self.dest(avoid)}, {a}, {b}"]
        return [f"{self.pick(rvsim.MULDIV)} {self.dest(avoid)}, {self.src()}, {self.src()}"]

    def straight(self, *avoid: str) -> list[str]:
        """随便一条不改变控制流的指令；avoid 里的寄存器不能改。"""
        kinds = [self.alu, self.alu, self.alu, self.load, self.store,
                 self.const] + ([self.muldiv] if "m" in self.ext else [])
        return self.pick(kinds)(avoid)

    # ---- 控制流
    def branch(self) -> list[str]:
        if self.squeeze and self.chance(0.6):
            return [f"{self.pick(['beqz', 'bnez'])} {self.src()}, {self.ahead()}"]
        op, b = self.pick(COMPARES + ["slt", "sltu"]), self.src()
        block, a = [], self.src()
        if self.chance(0.1):                                     # 拿一个特殊的数来比：0x80000000、-1……
            a = self.temp()
            block = [f"li {a}, {self.pick(CORNERS)}"]
        a, b = self.pick([(a, b), (b, a)])
        return block + [f"{op} {self.dest()}, {a}, {b}" if op[0] == "s"
                        else f"{op} {a}, {b}, {self.ahead()}"]

    def jump(self) -> list[str]:
        kind = self.rand(4)
        if kind == 0:
            return [f"jal {self.dest()}, {self.ahead()}"]
        if kind == 1:
            return [f"{self.pick(['j', 'jal', 'call'])} {self.ahead()}"]
        t = self.temp()
        if kind == 2:
            return [f"la {t}, {self.ahead()}", f"{self.pick(['jr', 'jalr'])} {t}"]
        # 目标的最低位应当被清掉
        return [f"la {t}, {self.ahead()}", f"jalr {self.dest()}, {self.rand(2)}({t})"]

    def call(self) -> list[str]:
        return [f"{self.pick(['jal', 'call'])} F{self.rand(4)}"]

    def loop(self) -> list[str]:
        body = [line for _ in range(1 + self.rand(5)) for line in self.straight()]
        return [f"li s1, {2 + self.rand(4)}", "1: " + body[0], *body[1:], "addi s1, s1, -1",
                "bgtz s1, 1b"]

    # ---- 平常没有的三类（--wide）
    def link(self) -> str:
        """jal 把返回地址写进哪里：不写、写进 ra（这两种有压缩的写法），或者随便一个寄存器。"""
        return self.pick(["zero", "ra", self.dest(), self.dest()])

    def back(self) -> list[str]:
        if self.chance(0.6):                                     # 执行的次序是 2、1、3，每段一次
            (one, *more_one), (two, *more_two) = self.straight(), self.straight()
            return [f"jal {self.link()}, 2f", f"1: {one}", *more_one, f"jal {self.link()}, 3f",
                    f"2: {two}", *more_two, f"jal {self.link()}, 1b", "3: nop"]
        body = [line for _ in range(1 + self.rand(3)) for line in self.straight()]
        return [f"li s1, {1 + self.rand(4)}", "1: beqz s1, 2f", *body, "addi s1, s1, -1",
                f"jal {self.link()}, 1b", "2: nop"]

    def far(self) -> list[str]:
        """到 far_code() 里走一趟：跳到很远的地方，再跳回来，最后回到下一块。"""
        kinds = [n for n, homes in self.trips.items() if 32 * len(homes) + 64 < FAR[n][0]]
        if not kinds:                                            # 程序太长，两头都排满了
            return self.jump()
        kind = self.pick(kinds)
        self.trips[kind].append(len(self.blocks) + 1)
        return [f"jal {self.link()}, {kind}{len(self.trips[kind]) - 1}_go"]

    def leap(self, kind: str, target: str) -> list[str]:
        """一条跳得很远的指令，多半会跳。"""
        if kind == "cj":
            return [".option rvc", f"{self.pick(['c.j', 'c.jal'])} {target}", ".option norvc"]
        if kind == "cb":
            op = "c.bnez" if self.chance(0.75) else "c.beqz"
            return [".option rvc", f"{op} {self.pick(self.small)}, {target}", ".option norvc"]
        if self.chance(0.2):
            return [f"jal {self.link()}, {target}"]
        r = self.src()
        if self.chance(0.6):                                     # 自己和自己比：一定会跳
            return [f"{self.pick(['beq', 'bge', 'bgeu'])} {r}, {r}, {target}"]
        return [f"{self.pick(COMPARES)} {r}, {self.src()}, {target}"]

    def room(self, lines: list[str]) -> int:
        """放下这些代码和数据以后，RAM 里至少还剩多少字节。"""
        size = sum(8 if re.search(r"\b(li|la|call)\b", t) else 4 for t in lines if t[-1] != ":")
        return len(self.sim.ram) - size - self.k.data - 1024     # handler 和 save 不到 1 KiB

    def far_code(self, room: int) -> list[str]:
        """far 用到的代码，放在小函数后面。每一趟有前后两小段，各占 32 字节，隔着一段从不执行的空白：

            go:     往前跳到 there      距离是 ahead，多半就是上限 +4094（没有压缩指令时 +4092）
                    j out
            back:   一条运算
                    jal out
                    …… 空白 ……
            there:  几条运算
                    往回跳到 back       距离是 ahead + more，多半就是 -4096
            out:    回到主程序

        压缩的分支（cb，±256）和压缩的跳转（cj，±2048）各有自己的一处。room：RAM 里还剩多少字节。"""
        trips = {kind: homes for kind, homes in self.trips.items() if homes}
        if not trips:                                            # 不能动用随机数：平常的程序要和从前一样
            return []
        room -= sum(FAR[kind][0] + 32 * len(homes) for kind, homes in trips.items())
        step = 2 if self.rvc else 4
        gap = self.pick([n for n in (0, 4096, 8192, 16384) if n <= max(room, 0)])     # 主程序到这里也很远
        lines = [".option norvc"] if "c" in self.ext else []
        lines.append(f".zero {gap}")
        for kind, homes in trips.items():
            (limit, size), least = FAR[kind], 32 * len(homes)
            ahead, more = limit - step, step
            if room < 0:                                         # 放不下那么大的空白：照样来回，只是不远
                ahead, more = least, 0
            elif self.chance(0.4):                               # 不贴着上限，随便多远
                ahead = least + self.rand((limit - step - least) // step + 1) * step
                more = self.rand(min(16, limit - ahead) // step + 1) * step
            near, there = [], []
            for n, home in enumerate(homes):
                name = f"{kind}{n}"
                near += [f"{name}_go:", *self.leap(kind, f"{name}_there"), f"j {name}_out",
                         f".zero {4 - size}", f"{name}_back:", *self.alu(),
                         f"jal {self.link()}, {name}_out", ".zero 16"]
                there += [f"{name}_there:"]
                there += [self.alu()[0] for _ in range((8 + more) // 4)]
                there += [".option rvc", f"c.addi {self.pick(self.small)}, {1 + self.rand(31)}",
                          ".option norvc"] if more % 4 else []
                there += [*self.leap(kind, f"{name}_back"), f"{name}_out:", f"j B{home}",
                          f".zero {20 - more - size}"]
            lines += [".balign 4", *near, f".zero {ahead - least}", *there]
        return [t if t.endswith(":") else f"        {t}" for t in lines if t != ".zero 0"]

    def low_code(self) -> list[str]:
        """小地图的 RAM 从 0 开始。wrap 要用最低处的一小块：地址 4 是一个小函数，16 – 79 是数据。"""
        words = [f"{self.rand(1 << 32):#010x}" for _ in range(16)]
        lines = [".option norvc"] if "c" in self.ext else []
        lines += ["j start", *self.alu(("ra",)), "ret", "nop"]
        lines += [".word " + ", ".join(words[i:i + 8]) for i in (0, 8)]
        return [f"        {t}" for t in lines] + ["start:"]

    def wrap(self) -> list[str]:
        """at 是绕回来之后的地址，off 是偏移，两者之差就是基址。"""
        t, op = self.temp(), self.pick(rvsim.LOADS + rvsim.STORES)
        data = self.dest() if op in rvsim.LOADS else self.src()
        if self.platform:                                        # 两头都没有 RAM：应当引发异常，mtval = at
            at = 4 * self.rand(250)
            off = at + 1 + self.rand(1000)                       # 基址接近 2^32，加上正的偏移
            if self.chance(0.5):
                at = -4 - at
                off = at - self.rand(1000)                       # 基址很小，加上负的偏移
        elif self.chance(0.2):                                   # 跳转的目标也会绕回来；最低位应当被清掉
            off = 5 + self.rand(2000)
            return [f"li {t}, {4 + self.rand(2) - off}", f"jalr ra, {off}({t})"]
        else:
            at = 16 + self.rand(64) // WIDTH[op] * WIDTH[op]
            off = at + 1 + self.rand(2047 - at)
        return [f"li {t}, {at - off}", f"{op} {data}, {off}({t})"]

    # ---- 内存
    def window(self) -> list[str]:
        step = 1024 if self.chance(0.5) else 64                  # 相隔 1 KiB 的倍数，在 cache 里容易撞到同一组
        at = self.rand((self.k.data - 2 * self.reach) // step + 1) * step
        self.used.clear()
        return [f"la s0, data + {self.reach + at}"]

    def fence(self) -> list[str]:
        sets = ["".join(c for c in "iorw" if self.chance(0.5)) or "rw" for _ in range(2)]
        return [self.pick(["fence", "fence.tso", f"fence {sets[0]}, {sets[1]}"])]

    def amo(self) -> list[str]:
        t, at = self.temp(), self.offset(4)
        op = self.pick(AMOS) + self.pick(["", "", ".aq", ".rl", ".aqrl"])
        return [f"addi {t}, s0, {at}", f"{op} {self.dest()}, {self.src()}, ({t})"]

    def lrsc(self) -> list[str]:
        t, at = self.temp(), self.offset(4)
        block = [f"addi {t}, s0, {at}",
                 f"lr.w{self.pick(['', '.aq', '.aqrl'])} {self.dest((t,))}, ({t})"]
        for _ in range(self.rand(3)):
            block += self.straight(t)
        if self.chance(0.2):                                     # 换一个地址，或者不经过 lr 再来一次：应当失败
            block.append(self.pick([f"addi {t}, {t}, {4 if at < 0 else -4}",
                                    f"sc.w {self.dest((t,))}, {self.src()}, ({t})"]))
        return block + [f"sc.w{self.pick(['', '.rl', '.aqrl'])} {self.dest()}, {self.src()}, ({t})"]

    def patch(self) -> list[str]:
        t, v = self.temp(), "zero"
        while v in ("zero", t):
            v = self.temp()
        new = rvasm.encode_one(self.alu()[0] if not self.squeeze
                               else f"addi {self.dest()}, {self.src()}, {self.rand(2048)}")
        return [f"la {t}, 1f", f"li {v}, {new:#x}", f"sw {v}, 0({t})", "fence.i", ".balign 4",
                "1: .word 0x00000013"]

    def stack(self) -> list[str]:
        d = 16 * (1 + self.rand(31))                             # 中间只放不访存的指令：sp 这时指在别处
        return [f"addi sp, sp, {-d}"] + [t for _ in range(1 + self.rand(3))
                                         for t in self.const()] + [f"addi sp, sp, {d}"]

    # ---- 特殊的编码
    def hint(self) -> list[str]:
        return [f".insn {self.pick(HINTS):#06x}"]

    def illegal(self) -> list[str]:
        if "c" in self.ext and self.k.compress > 0 and self.chance(0.4):
            return [f".insn 2, {self.pick(RESERVED):#06x}"]
        while True:                                              # 合法的机器码翻转一两位，直到它不合法
            name = self.pick(list(rvsim.INSNS))
            kind, match = rvsim.INSNS[name]
            word = match | self.rand(1 << 32) & ~rvsim.KINDS[kind][0]
            for _ in range(1 + self.rand(2)):
                word ^= 1 << 2 + self.rand(30)
            insn = rvsim.decode(word)
            # 0x0B、0x2B 留给自定义指令
            if word & 0x5F != 0x0B and (insn is None or not self.sim.supports(insn)):
                return [f".insn {word:#010x}"]

    def misaligned(self) -> list[str]:
        op = self.pick(["lh", "lhu", "lw", "sh", "sw"])
        at = self.offset(4) + (1 + self.rand(3) if WIDTH[op] == 4 else 1 + 2 * self.rand(2))
        if "a" in self.ext and self.chance(0.3):
            t = self.temp()
            op = self.pick(["lr.w {0}, ({2})", "sc.w {0}, {1}, ({2})", "amoor.w {0}, {1}, ({2})"])
            return [f"addi {t}, s0, {min(at, 2047)}", op.format(self.dest(), self.src(), t)]
        return [f"{op} {self.dest() if op[0] == 'l' else self.src()}, {at}(s0)"]

    def fault(self) -> list[str]:
        t = self.temp()
        block = [f"li {t}, {self.pick(HOLES) + 4 * self.rand(256):#x}"]
        if self.chance(0.3):                                     # 跳进空洞：handler 到 save + 12 里取回来的地址
            u = self.temp((t,))
            v = self.temp((t, u))
            return block + [f"la {u}, save", f"la {v}, 1f", f"sw {v}, 12({u})",
                            f"jalr {self.dest()}, 0({t})", "1: nop"]
        op = self.pick(["lb {0}, 0({2})", "lw {0}, 0({2})", "sb {1}, 0({2})", "sw {1}, 0({2})"]
                       + (["lr.w {0}, ({2})", "sc.w {0}, {1}, ({2})", "amoadd.w {0}, {1}, ({2})"]
                          if "a" in self.ext else []))
        return block + [op.format(self.dest(), self.src(), t)]

    def badjump(self) -> list[str]:
        a, b = (rvsim.REG_INDEX[self.src()] for _ in range(2))
        off = 2 + 4 * self.rand(8)
        kind = self.rand(3)
        if kind == 0:                                            # 条件不成立就不是异常
            f3 = self.pick([0, 1, 4, 5, 6, 7])
            return [f".insn {rvasm.enc_b(rvsim.OP_BRANCH, f3, a, b, off):#010x}"]
        if kind == 1:
            return [f".insn {rvasm.enc_j(rvsim.OP_JAL, rvsim.REG_INDEX[self.dest()], off):#010x}"]
        t = self.temp()
        return [f"auipc {t}, 0", f"jalr {self.dest()}, {off + self.rand(2)}({t})"]

    # ---- 系统
    def csr(self) -> list[str]:
        if self.chance(self.k.timing):
            return self.timing()
        names = ["mstatus", "mie", "mtvec", "mepc", "mcause", "mtval", "misa", "minstret",
                 "minstreth", "mstatush",
                 "mvendorid", "marchid", "mimpid", "mhartid", "mconfigptr"]
        names += ["mcounteren", "menvcfg"] if "u" in self.ext else []
        names += ["instret", "instreth"] if "zicntr" in self.ext else []
        names += ["mip"] if not self.interrupts else []
        if self.interrupts and self.chance(0.2):                 # 开关中断：打开的那一刻，等着的中断立即进来
            return [f"{self.pick(['csrsi', 'csrsi', 'csrci'])} mstatus, 8"]
        kind = self.rand(10)
        if kind < 4 or not self.handler:
            return [f"csrr {self.dest()}, {self.pick(names)}"]
        if kind < 5 and self.k.traps:                            # 随便一个编号；或者写只读的
            return [self.pick([f"csrr {self.dest()}, {self.odd_csr():#x}",
                               f"csrw {self.odd_csr():#x}, {self.src()}",
                               f"csrrw {self.dest()}, mhartid, {self.src()}",
                               f"csrrsi {self.dest()}, mvendorid, {self.rand(32)}"])]
        if kind < 6:                                             # mie：定时器的那一位留着，wfi 靠它醒来
            t = self.temp()
            return [f"li {t}, {self.rand(4096) & (0xFFF if self.k.plic else 0x7FF) | 0x80:#x}",
                    f"csrrw {self.dest()}, mie, {t}"]
        if kind < 7:                                             # mcause 只写存在的原因：写别的编号，结果没有规定
            t, cause = self.temp(), self.pick([n & rvsim.MASK for n in rvsim.CAUSE_NAMES])
            return [f"li {t}, {cause:#x}", f"csrrw {self.dest()}, mcause, {t}"]
        name = self.pick(["mstatus", "mstatus", "mepc", "mtval", "minstret", "minstreth", "mip",
                          "mhpmcounter"]
                         + (["mcounteren"] if "u" in self.ext else []))
        name = "0xb1f" if name == "mhpmcounter" else name
        op = self.pick(["csrrw", "csrrs", "csrrc", "csrrwi", "csrrsi", "csrrci"])
        rd = "zero" if name == "mip" else self.dest()
        block = [f"{op} {rd}, {name}, {self.rand(32) if op.endswith('i') else self.src()}"]
        # 一半的时候马上读回来：哪些位写得进去，要在下一次 trap 把它盖掉之前看
        return block + ([f"csrr {self.dest()}, {name}"] if name != "mip" and self.chance(0.5)
                        else [])

    def odd_csr(self) -> int:
        """一个不存在的 CSR。"""
        while True:
            num = self.rand(4096)
            try:
                self.sim.csr_read(num)
            except rvsim.Trap:
                # 这两段在别的处理器上可能存在
                if num not in range(0xC03, 0xCA0) and num not in range(0x3A0, 0x3F0):
                    return num

    def timing(self) -> list[str]:
        if "zicntr" in self.ext and self.chance(0.5):
            return [f"csrr {self.dest()}, {self.pick(['cycle', 'time', 'cycleh', 'mcycle'])}"]
        t = self.temp()
        return [f"li {t}, {MTIME:#x}", f"lw {self.dest()}, {4 * self.rand(2)}({t})"]

    def ecall(self) -> list[str]:
        return ["ecall"]

    def ebreak(self) -> list[str]:
        return ["ebreak"]

    def soft(self) -> list[str]:
        t = self.temp()
        block = [f"li {t}, {MSIP:#x}", "li s1, 1", f"sw s1, 0({t})"]
        if self.chance(0.7):
            return block
        # 让定时器中断和软件中断同时等着，再打开：先响应谁，由规范定的优先级决定
        return ["csrci mstatus, 8", f"li {t}, {MTIMECMP:#x}",
                f"sw zero, 0({t})"] + block + ["csrsi mstatus, 8"]

    def external(self) -> list[str]:
        t = self.temp()
        return [f"li {t}, {UART:#x}", "li s1, 2", f"sb s1, 1({t})"]

    def wfi(self) -> list[str]:
        if "u" not in self.ext or not self.k.traps or self.chance(0.6):
            return ["wfi"]
        t = self.temp()                                          # 置 mstatus.TW，再到用户态：这时 wfi 应当引发异常
        return [f"li {t}, 1 << 21", f"csrs mstatus, {t}", "ecall", "wfi"]

    # ---- 拼成一个程序
    def program(self) -> list[str]:
        names = [n for n, w in self.weights.items() if w > 0]
        bounds, total = [], 0.0
        for n in names:
            total += self.weights[n]
            bounds.append(total)
        lines, count = self.start(), 0
        while count < self.k.length:
            self.squeeze = "c" in self.ext and self.chance(self.k.compress)
            r = self.rng.random() * total
            block = getattr(self, next(n for n, b in zip(names, bounds) if r < b))()
            self.blocks.append(([".option rvc"] if self.squeeze else [".option norvc"]
                                if "c" in self.ext else []) + block)
            count += len(block)
        for i, block in enumerate(self.blocks):
            lines += [f"B{i}:"] + [f"        {t}" if t[1:3] != ": "
                                   else f"{t[0]}:      {t[3:]}" for t in block]
        n = len(self.blocks)
        self.squeeze = False
        lines += [f"B{i}:     nop" for i in range(n, n + 5)]      # 跳过头的目标落在这几条 nop 上
        lines += self.stop()
        for i in range(4):                                       # 小函数：不碰 ra
            lines += [f"F{i}:"] + [f"        {t}" for _ in range(1 + self.rand(5))
                                   for t in self.straight("ra")] + ["        ret"]
        lines += self.far_code(self.room(lines))
        return lines + self.trap_handler() + self.data()

    def start(self) -> list[str]:
        lines = self.low_code() if self.weights.get("wrap") and not self.platform else []
        lines += [f"        la s0, data + {self.reach}"]
        if "c" in self.ext:
            lines.append("        la sp, data")
        if "zicsr" in self.ext:                                  # 这些寄存器复位之后是多少，规范大多没有规定：先都写成 0
            names = "mstatus mie mepc mcause mtval minstret minstreth".split()
            names += ["mcounteren"] if "u" in self.ext else []
            lines += [f"        csrw {name}, zero" for name in names]
        if self.handler:
            vectored = self.interrupts and self.chance(0.5)
            lines += [f"        la t0, {'vectors + 1' if vectored else 'handler'}",
                      "        csrw mtvec, t0",
                      "        la t0, save", "        csrw mscratch, t0"]
            # 复位之后 mtimecmp 是多少，规范没有说（有的处理器是 0，一打开就有中断）：
            # 程序自己定好第一次，或者定在永远到不了的时刻
            lines += [f"        li t0, {MTIMECMP:#x}",
                      f"        li t1, {0 if self.k.irq or self.k.self_irq else -1}",
                      "        sw t1, 4(t0)", f"        li t1, {self.k.irq or -1}",
                      "        sw t1, 0(t0)"]
        if self.k.plic:                                          # 串口是第 10 号中断源：优先级 1，打开，门槛 0
            lines += [f"        li t0, {PLIC:#x}", "        li t1, 1", "        sw t1, 40(t0)",
                      f"        li t0, {PLIC + 0x2000:#x}",
                      "        li t1, 1 << 10", "        sw t1, 0(t0)",
                      f"        li t0, {PLIC + 0x20_0000:#x}", "        sw zero, 0(t0)"]
        if self.interrupts:
            lines += [f"        li t0, {0x888 if self.k.plic else 0x88:#x}", "        csrw mie, t0"]
        for r in rvsim.ABI[1:]:
            if r != "s0" and (r != "sp" or "c" not in self.ext):
                value = self.pick(CORNERS) if self.chance(0.6) else self.rand(1 << 32) - (1 << 31)
                lines.append(f"        li {r}, {0 if r == 's1' else value}")
        # 全部寄存器都有了初值才打开中断：handler 要存寄存器，没写过的在 RTL 里是 x
        return lines + (["        csrsi mstatus, 8"] if self.interrupts else [])

    def stop(self) -> list[str]:
        if not self.platform:
            return ["        ebreak"]
        return [f"        li t0, {FINISHER:#x}", "        li t1, 0x5555", "        sw t1, 0(t0)",
                "stop:   j stop"]

    def trap_handler(self) -> list[str]:
        if not self.handler:
            return []
        timer = f"""
        li    t0, {MTIME:#x}          # 定时器：下一次在 {self.k.irq} 个 tick 以后
        lw    t1, 0(t0)
        li    t2, {self.k.irq}
        add   t1, t1, t2
        li    t0, {MTIMECMP:#x}
        sw    t1, 0(t0)""" if self.k.irq else f"""
        li    t0, {MTIMECMP:#x}          # 定时器：拨到很远
        li    t1, -1
        sw    t1, 0(t0)""" if self.k.self_irq else ""
        external = f"""
        addi  t0, t0, -16
        bnez  t0, 4f
        li    t0, {PLIC + 0x20_0004:#x}          # 11：外部中断。认领，关掉串口的中断，报告处理完毕
        lw    t1, 0(t0)
        li    t2, {UART:#x}
        sb    zero, 1(t2)
        sw    t1, 0(t0)
        j     leave
4:""" if self.k.plic else ""
        clear = "\n        sc.w  zero, zero, (sp)          # 作废 lr 的预约"
        clear = clear if self.k.dummy_sc and "a" in self.ext else ""
        return HANDLER.replace("@TIMER", external + timer).replace("@CLEAR",
                                                                   clear).strip("\n").split("\n")

    def data(self) -> list[str]:
        words = [self.pick(CORNERS) & rvsim.MASK if self.chance(0.2) else self.rand(1 << 32)
                 for _ in range(min(self.k.data // 4, 1024))]
        lines = ["        .data", "        .align 4", "data:"]
        lines += ["        .word " + ", ".join(f"{w:#010x}" for w in words[i:i + 8])
                  for i in range(0, len(words), 8)]
        return lines + [f"        .zero {self.k.data - 4 * len(words)}", "save:   .zero 16"]


# save 里放四个字：t0、t1、t2，以及跳进空洞之后回来的地址
HANDLER = """
        .option norvc
        .align 6
vectors:
        j     handler                   # 向量模式：异常走第 0 个入口，中断走第 3、7、11 个
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
        j     handler
handler:
        csrrw sp, mscratch, sp          # sp 和 mscratch 对换：sp 现在指向 save
        sw    t0, 0(sp)
        sw    t1, 4(sp)
        sw    t2, 8(sp)
        csrr  t0, mcause
        csrr  t1, mepc
        csrr  t2, mstatus
        bltz  t0, interrupt
        csrr  t2, mtval
        addi  t2, t0, -1
        beqz  t2, lost                  # 1：取指访问错误，这个地址上没有指令可以跳过
        lhu   t2, 0(t1)                 # 其余的：跳过引发异常的那条指令
        andi  t2, t2, 3
        addi  t2, t2, -3
        addi  t1, t1, 2
        bnez  t2, 1f
        addi  t1, t1, 2                 # 机器码的最低两位是 11：占 4 个字节
1:      csrw  mepc, t1
        li    t1, 0x1800
        addi  t2, t0, -8
        bnez  t2, 2f
        csrs  mstatus, t1               # 8：U 态的 ecall，回到 M 态
2:      addi  t2, t0, -11
        bnez  t2, leave
        csrc  mstatus, t1               # 11：M 态的 ecall，回到 U 态
        j     leave
lost:   lw    t1, 12(sp)
        csrw  mepc, t1
        j     leave
interrupt:
        slli  t0, t0, 1
        addi  t0, t0, -6
        bnez  t0, 3f
        li    t0, 0x02000000            # 3：软件中断，撤掉请求
        sw    zero, 0(t0)
        j     leave
3:@TIMER
leave:@CLEAR
        lw    t0, 0(sp)
        lw    t1, 4(sp)
        lw    t2, 8(sp)
        csrrw sp, mscratch, sp
        mret
"""


def _codes(want) -> list[int]:
    return [c for c in range(65536) if c & 3 != 3 and want(rv_rvc.expand(c))]


RESERVED = _codes(lambda e: e is None)                           # 保留的 16 位编码：非法指令
HINTS = _codes(lambda e: e is not None and e.rd == 0
               and (e.like in rvsim.REGS + rvsim.IMMS + rvsim.SHIFTS or e.like == "lui"))


def generate(seed: int, knobs: Knobs | None = None, **changes) -> str:
    """生成一个程序的汇编文本。generate(7, length=1000, map="platform") 这样改旋钮。"""
    k = knobs or Knobs(**changes)
    head = f"# 随机程序：种子 {seed}，约 {k.length} 条指令，{k.map} {k.isa}（由 tools/rvgen.py 生成）"
    return "\n".join([head] + Generator(seed, k).program()) + "\n"


def assemble(text: str, k: Knobs, name: str = "random.s") -> rvasm.Image:
    return rvasm.assemble(text, 0x8000_0000 if k.map == "platform" else 0, name)


def write_program(out: Path, seed: int, k: Knobs) -> Path:
    text = generate(seed, k)
    (out / f"r{seed}.s").write_text(text, encoding="utf-8")
    hexf = out / f"r{seed}.hex"
    hexf.write_text("".join(f"{w:08x}\n" for w in assemble(text, k, f"r{seed}.s").words))
    return hexf


def run_batch(a, k: Knobs, options: list[str]) -> int:
    from env import tool_env
    import rvcheck
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    total = nirq = ntrap = 0
    for seed in range(a.seed, a.seed + a.count):
        hexf = write_program(out, seed, k)
        trace, regs = out / f"r{seed}.trace", out / f"r{seed}.regs"
        for p in (trace, regs):
            p.unlink(missing_ok=True)
        run = subprocess.run(["vvp", "-n", a.vvp, f"+hex={hexf}", f"+trace={trace}",
                              f"+regs={regs}", f"+max={200 * k.length + 100000}"]
                             + ([f"+irq={k.inject}"] if k.inject else []), capture_output=True,
                             text=True, env=tool_env())
        command = ["python3 tools/rvgen.py --seed", str(seed), *options, "-o x.s"]
        again = "      重现：" + " ".join(command)
        if not trace.exists():
            print(f"FAIL  种子 {seed}：仿真没有产生记录\n{(run.stdout + run.stderr)[-300:]}\n{again}")
            return 1
        lines = trace.read_text().splitlines()
        check = [str(hexf), "--trace", str(trace), "--name", f"种子 {seed}", "--quiet", "--map",
                 k.map] + (["--isa", k.isa] if k.isa else [])
        if rvcheck.main(check + (["--regs", str(regs)] if regs.exists() else [])):
            print(again)
            return 1
        total += len(lines)
        nirq += sum(" I" in t for t in lines)
        ntrap += sum(" T" in t for t in lines)
    print(f"PASS  随机程序：{a.count} 个（种子 {a.seed} – {a.seed + a.count - 1}），共 {total} 条指令"
          + (f"、{ntrap} 次异常" if ntrap else "") + (f"、{nirq} 次中断" if nirq else "") + "，逐条与 rvsim 一致")
    return 0


def add_knobs(ap: argparse.ArgumentParser) -> None:
    def size(s: str) -> int:
        return int(s[:-1], 0) * 1024 if s[-1] in "kK" else int(s, 0)

    def mix(s: str) -> dict:
        if s == "list":
            for name, (weight, ext, text) in MIX.items():
                print(f"{name:<11}{weight:3}  {text}" + (f"（要有 {ext}）" if ext else "")
                      + (f"（--wide 时是 {WIDE[name]}）" if name in WIDE else ""))
            sys.exit(0)
        return {name: float(w) for name, _, w in (item.partition("=") for item in s.split(","))}

    ap.add_argument("--len", dest="length", type=int, default=300)
    ap.add_argument("--map", choices=["small", "platform"], default="small")
    ap.add_argument("--isa", default="")
    ap.add_argument("--mix", type=mix, default={})
    ap.add_argument("--data", type=size, default=256)
    ap.add_argument("--dist", type=int, default=4)
    ap.add_argument("--irq", type=int, default=0)
    ap.add_argument("--inject", type=int, default=0)
    ap.add_argument("--self-irq", action="store_true")
    ap.add_argument("--plic", action="store_true")
    ap.add_argument("--no-traps", dest="traps", action="store_false")
    ap.add_argument("--dummy-sc", action="store_true")
    ap.add_argument("--wide", action="store_true")
    for name, default in (("near", 0.4), ("x0", 0.01), ("hot", 0.3), ("compress", 0.5),
                          ("timing", 0.0)):
        ap.add_argument("--" + name, type=float, default=default)


def knobs_from(a) -> Knobs:
    return Knobs(**{name: getattr(a, name) for name in Knobs.__dataclass_fields__})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("-o", "--output")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--vvp")
    ap.add_argument("--out", default="build/random")
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--emit", metavar="目录")
    add_knobs(ap)
    a = ap.parse_args(argv)
    k = knobs_from(a)
    try:
        if a.emit:
            out = Path(a.emit)
            out.mkdir(parents=True, exist_ok=True)
            for seed in range(a.seed, a.seed + a.count):
                write_program(out, seed, k)
            return 0
        if a.run:                                                # 出错时提示怎样重现：把旋钮原样带上
            given, skip = [], False
            for word in argv or sys.argv[1:]:
                if skip or word in ("--run",):
                    skip = False
                elif word in ("--vvp", "--out", "--count", "--seed"):
                    skip = True
                else:
                    given.append(word)
            return run_batch(a, k, given)
        text = generate(a.seed, k)
    except ValueError as e:
        print(f"rvgen：{e}", file=sys.stderr)
        return 2
    if a.output:
        Path(a.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
