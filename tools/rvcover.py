#!/usr/bin/env python3
"""rvcover —— 功能覆盖：一组程序在模拟器上运行时，一些“要紧的情形”各出现了多少次。

用法：python3 tools/rvcover.py [选项] a.hex b.hex …
  --group basic,wide,…      看哪几组情形，默认是指令集里有的全部：basic 基本的，wide 跳得很远和地址绕回来，
                            m 乘除法，a 原子指令，c 和 widec 压缩指令，sys 特权级、异常、中断
  --pipe                    改数 5 级流水线关心的那一组情形（forwarding、stall、改向）
  --insns                   改数每一种指令各执行了多少次，最后列出一次也没有的
  --map、--isa              和 rvsim.py 相同
  --need N                  有哪种情形少于 N 次就算失败（退出码 1）
作为模块：count(paths) 返回 {情形: 次数}，EVENTS 是基本的一组；count_pipe / PIPE_EVENTS 是流水线那一组；count_insns 数指令。
这些情形是人挑出来的：每一条都对应处理器里一处容易写错的地方。
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rv_rvc  # noqa: E402
import rvsim  # noqa: E402

# 每种格式读哪几个源寄存器
READS = {"R": ("rs1", "rs2"), "S": ("rs1", "rs2"), "B": ("rs1", "rs2"), "AMO": ("rs1", "rs2"),
         "I": ("rs1",), "SH": ("rs1",), "L": ("rs1",), "LR": ("rs1",), "CSR": ("rs1",)}
NO_RD = set(rvsim.BRANCHES + rvsim.STORES + ["fence", "fence.i", "ecall", "ebreak", "mret", "wfi"])
SHIFT = {"slli", "srli", "srai", "sll", "srl", "sra"}
MIN_INT = 0x8000_0000


@dataclass
class Step:
    """执行一条指令前后的情况。"""
    i: rvsim.Insn | None         # 译码结果；取不到指令，或者不认识，就是 None
    a: int                       # 执行之前两个源寄存器的值
    b: int
    r: rvsim.Retire
    priv: int                    # 在哪个特权级执行
    prev: "Step | None"          # 上一条指令
    lr: int | None               # 执行之前 lr 预约着的地址

    @property
    def name(self) -> str:
        return self.i.name if self.i else ""

    @property
    def ok(self) -> bool:                                # 正常执行完了
        return self.i is not None and self.r.trap is None

    @property
    def reads(self) -> set[int]:
        return {getattr(self.i, f)
                for f in READS.get(rvsim.INSNS[self.i.name][0], ())} if self.i else set()

    @property
    def jumped(self) -> bool:
        return self.ok and self.r.next_pc != (self.r.pc + self.i.size) & rvsim.MASK

    @property
    def leap(self) -> int:                               # 跳了多少字节，往回是负数；没有跳是 0
        return self.r.next_pc - self.r.pc if self.jumped else 0

    @property
    def uses_prev(self) -> bool:                         # 读了上一条指令刚写的寄存器
        return self.prev is not None and self.prev.r.rd != 0 and self.prev.r.rd in self.reads

    @property
    def sum(self) -> int:
        return (self.a + (self.i.imm if self.name in ("addi", "jalr") else self.b)) & rvsim.MASK


Event = Callable[[Step], object]
BASIC: dict[str, Event] = {
    "执行的指令总数": lambda s: True,
    "jalr 的目标地址最低位是 1": lambda s: s.name == "jalr" and s.sum & 1,
    "jalr 的 rd 和 rs1 是同一个寄存器": lambda s: s.name == "jalr" and s.i.rd == s.i.rs1 != 0,
    "目的寄存器是 x0（写入应被丢弃）": lambda s: s.ok and s.name not in NO_RD and s.i.rd == 0
    and s.r.insn not in (0x13, 1),
    "分支成立，往回跳": lambda s: s.name in rvsim.BRANCHES and s.jumped and s.r.next_pc < s.r.pc,
    "分支成立，往前跳": lambda s: s.name in rvsim.BRANCHES and s.jumped and s.r.next_pc > s.r.pc,
    "分支不成立": lambda s: s.name in rvsim.BRANCHES and s.ok and not s.jumped,
    "移位量是 0": lambda s: s.name in SHIFT and (s.i.imm if s.name.endswith("i") else s.b) & 31 == 0,
    "移位量是 31": lambda s: s.name in SHIFT and (s.i.imm if s.name.endswith("i") else s.b) & 31 == 31,
    "sb / sh 写在一个字的高位字节（偏移 1 – 3）":
        lambda s: s.name in ("sb", "sh") and s.r.mem_wmask and s.r.mem_addr & 3,
    "lb / lh 读到负数（需要符号扩展）": lambda s: s.name in ("lb", "lh") and s.r.rd and s.r.rd_val >> 31,
    "加法有符号溢出": lambda s: s.name in ("add", "addi") and _overflow(s),
    "有符号比较的一边是 0x80000000":
        lambda s: (s.name in ("slt", "blt", "bge") and MIN_INT in (s.a, s.b)
                   or s.name == "slti" and s.a == MIN_INT),
    "下一条指令就读刚写的寄存器": lambda s: s.uses_prev,
    "取数后下一条指令就用它": lambda s: s.uses_prev and s.prev.name in rvsim.LOADS,
    "存数后下一条指令从同一地址取数":
        lambda s: (s.prev and s.prev.r.mem_wmask and s.r.mem_rmask
                   and s.prev.r.mem_addr & ~3 == s.r.mem_addr & ~3),
}
MULDIV: dict[str, Event] = {
    "除以 0": lambda s: s.ok and s.name in ("div", "divu", "rem", "remu") and s.b == 0,
    "0x80000000 除以 -1（商放不下）":
        lambda s: s.ok and s.name in ("div", "rem") and s.a == MIN_INT and s.b == rvsim.MASK,
    "负数除不尽（向零取整，余数是负的）":
        lambda s: (s.name in ("div", "rem") and s.a >> 31 and s.b
                   and rvsim._rem(rvsim.s32(s.a), rvsim.s32(s.b))),
    "mulh 的两个数都是负数": lambda s: s.name == "mulh" and s.a >> 31 and s.b >> 31,
    "mulhsu 的第一个数是负数，第二个的最高位是 1": lambda s: s.name == "mulhsu" and s.a >> 31 and s.b >> 31,
    "乘除法的结果下一条指令就用": lambda s: s.uses_prev and s.prev.name in rvsim.MULDIV,
    "两条乘除法紧挨着": lambda s: s.name in rvsim.MULDIV and s.prev and s.prev.name in rvsim.MULDIV,
}
ATOMIC: dict[str, Event] = {
    "sc 成功": lambda s: s.name == "sc.w" and s.r.mem_wmask,
    "sc 失败：没有预约": lambda s: s.name == "sc.w" and s.ok and s.lr is None,
    "sc 失败：预约的是另一个地址": lambda s: s.name == "sc.w" and s.ok and s.lr not in (None, s.a),
    "有符号和无符号的最值不同":
        lambda s: (s.name in ("amomin.w", "amomax.w", "amominu.w", "amomaxu.w") and s.ok
                   and (s.r.mem_rdata ^ s.b) >> 31),
    "原子指令的结果下一条指令就用": lambda s: s.uses_prev and s.prev.name in [*rvsim.AMOS, "lr.w"],
    "原子指令刚写过的地址，下一条就读":
        lambda s: (s.prev and s.prev.name in rvsim.AMOS and s.prev.r.mem_wmask and s.r.mem_rmask
                   and s.prev.r.mem_addr == s.r.mem_addr & ~3),
    "存过数的地址，下一条就做原子操作":
        lambda s: (s.name in [*rvsim.AMOS, "lr.w"] and s.prev and s.prev.name in rvsim.STORES
                   and s.prev.r.mem_wmask and s.prev.r.mem_addr & ~3 == s.r.mem_addr),
}
COMPRESSED: dict[str, Event] = {
    "16 位指令": lambda s: s.ok and s.i.size == 2,
    "32 位指令跨在两个字上": lambda s: s.i and s.i.size == 4 and s.r.pc & 2,
    "跳到一个字的后一半": lambda s: s.jumped and s.r.next_pc & 2,
    "跳到一条跨在两个字上的 32 位指令":
        lambda s: s.prev and s.prev.jumped and s.i and s.i.size == 4 and s.r.pc & 2,
    "跨字的 32 位分支或跳转": lambda s: s.i and s.i.size == 4 and s.r.pc & 2 and s.jumped,
    "跨字的指令引发异常": lambda s: s.r.trap is not None and s.r.pc & 2 and s.r.insn & 3 == 3,
    "c.jal、c.jalr 的返回地址是 pc + 2":
        lambda s: s.ok and s.i.size == 2 and s.name in ("jal", "jalr") and s.i.rd,
}
SYSTEM: dict[str, Event] = {
    **{f"异常：{text}": (lambda s, n=n: s.r.trap == n) for n,
       text in rvsim.CAUSE_NAMES.items() if n < 16},
    **{f"中断：{text}": (lambda s, n=n: s.r.intr == n & 15) for n,
       text in rvsim.CAUSE_NAMES.items() if n >= 16},
    "中断来时，上一条是成立的分支或跳转": lambda s: s.r.intr is not None and s.prev and s.prev.jumped
    and s.prev.name != "mret",
    "中断来时，上一条是读内存": lambda s: s.r.intr is not None and s.prev and s.prev.name in rvsim.LOADS,
    "中断来时，上一条是写内存": lambda s: s.r.intr is not None and s.prev and s.prev.name in rvsim.STORES,
    "中断来时，上一条是写 CSR": lambda s: s.r.intr is not None and s.prev and s.prev.name in rvsim.CSROPS,
    "mret 之后马上又来中断": lambda s: s.r.intr is not None and s.prev and s.prev.name == "mret",
    "引发异常的指令用到上一条刚写的寄存器": lambda s: s.r.trap is not None and s.uses_prev,
    "引发异常的指令，上一条是成立的分支或跳转": lambda s: s.r.trap is not None and s.prev and s.prev.jumped,
    "引发异常的指令，上一条是写内存": lambda s: s.r.trap is not None and s.prev and s.prev.name in rvsim.STORES,
    "mret 回到 U 态": lambda s: s.prev and s.prev.name == "mret" and s.prev.ok
    and s.priv == rvsim.USER,
    "U 态执行的指令": lambda s: s.priv == rvsim.USER,
    "U 态访问 CSR，权限不够": lambda s: s.priv == rvsim.USER and s.name in rvsim.CSROPS and s.r.trap == 2,
    "csrrs、csrrc 配 x0：只读不写": lambda s: s.ok and s.name in ("csrrs", "csrrc", "csrrsi", "csrrci")
    and s.i.rs1 == 0,
    "CSR 指令读出的值下一条就用": lambda s: s.uses_prev and s.prev.name in rvsim.CSROPS,
    "CSR 指令写进去的数来自上一条指令": lambda s: s.name in rvsim.CSROPS and s.uses_prev,
    "fence.i 之前刚写过内存": lambda s: s.name == "fence.i" and s.prev and s.prev.r.mem_wmask,
}
# 随机程序平常碰不到的三样；rvgen.py 加上 --wide 才有
WIDE: dict[str, Event] = {
    "往回跳的 jal": lambda s: s.name == "jal" and s.leap < 0,
    "jal 跳过 4 KiB 以上": lambda s: s.name == "jal" and abs(s.leap) >= 4096,
    "成立的分支往前跳过 2 KiB 以上": lambda s: s.name in rvsim.BRANCHES and s.leap >= 2048,
    "成立的分支往回跳过 2 KiB 以上": lambda s: s.name in rvsim.BRANCHES and s.leap <= -2048,
    "成立的分支往前贴着上限（+4092、+4094）": lambda s: s.name in rvsim.BRANCHES and s.leap in (4092, 4094),
    "成立的分支往回贴着上限（-4096）": lambda s: s.name in rvsim.BRANCHES and s.leap == -4096,
    "基址加偏移越过 2^32，绕到另一头": lambda s: s.name in rvsim.LOADS + rvsim.STORES + ["jalr"]
    and not 0 <= s.a + s.i.imm <= rvsim.MASK,
}
WIDE_C: dict[str, Event] = {
    "c.beqz、c.bnez 贴着上限（+254、-256）":
        lambda s: s.i and s.i.alias in ("c.beqz", "c.bnez") and s.leap in (254, -256),
    "c.j、c.jal 贴着上限（+2046、-2048）":
        lambda s: s.i and s.i.alias in ("c.j", "c.jal") and s.leap in (2046, -2048),
}
GROUPS = {"basic": BASIC, "wide": WIDE, "m": MULDIV, "a": ATOMIC, "c": COMPRESSED, "widec": WIDE_C,
          "sys": SYSTEM}
EVENTS = list(BASIC)


def _overflow(s: Step) -> bool:
    y = s.i.imm & rvsim.MASK if s.name == "addi" else s.b
    return s.a >> 31 == y >> 31 != s.sum >> 31


def steps(path, max_steps: int = 2_000_000, **config):
    """在模拟器上跑一个程序（文件，或者已经汇编好的一串字），逐条给出 Step。"""
    sim = rvsim.Sim(**config)
    sim.load_words(path) if isinstance(path, list) else sim.load_hex(path)
    prev = None
    while not sim.done and sim.count < max_steps:
        x, lr, priv = sim.x[:], sim.reserved, sim.priv
        r = sim.step()
        if r.intr is not None:                                   # 先进了中断：特权级和预约都已经变了
            priv, lr = rvsim.MACHINE, None
        i = rvsim.decode(r.insn)
        s = Step(i, x[i.rs1] if i else 0, x[i.rs2] if i else 0, r, priv, prev, lr)
        prev = s
        yield s
        s.prev = None                                            # 只留一条的历史，免得占内存


def count(paths: list, groups: str = "basic", max_steps: int = 2_000_000,
          **config) -> dict[str, int]:
    events = {name: test for g in groups.split(",") for name, test in GROUPS[g].items()}
    c = dict.fromkeys(events, 0)
    for path in paths:
        for s in steps(path, max_steps, **config):
            for name, test in events.items():
                if test(s):
                    c[name] += 1
    return c


def count_insns(paths: list, max_steps: int = 2_000_000, **config) -> dict[str, int]:
    """每一种指令正常执行了多少次。压缩指令按自己的名字数。"""
    ext = rvsim.Sim(**config)
    c = {name: 0 for name in rvsim.INSNS if ext.supports(rvsim.Insn(name, 0, 0, 0, 0))}
    c.update({name: 0 for name in rv_rvc.BY_NAME if "c" in ext.ext})
    for path in paths:
        for s in steps(path, max_steps, **config):
            # 这两条的本职就是引发异常
            if s.ok or s.name in ("ecall", "ebreak") and s.r.trap in (3, 8, 11):
                c[s.i.alias or s.name] += 1
    return c


# ── 流水线关心的情形 ──
# 在模拟器上按“流水线里的位置”来数：一条指令在 EX 段时，MEM 段、WB 段、WB 再往前一格里各是谁。
# 改向之后跟着的两个气泡、取数后使用插进来的一个气泡，都算进去了。
PIPE_EVENTS = [
    "操作数来自 MEM 段的指令（前 1 格）",
    "操作数来自 WB 段的指令（前 2 格）",
    "操作数靠寄存器堆先写后读（前 3 格）",
    "MEM、WB 两段的指令写了同一个寄存器，这一条读它",
    "两个操作数一个来自 MEM 段、一个来自 WB 段",
    "取数后马上使用，当第一个操作数（rs1）",
    "取数后马上使用，当第二个操作数（rs2）",
    "存数指令要存的值来自 MEM 段的指令",
    "分支成立或跳转",
    "读 x0 当第一个操作数，而 WB 段是一条写 x0 的指令",
    "读 x0 当第二个操作数，而 WB 段是一条写 x0 的指令",
]


def count_pipe(paths: list, max_steps: int = 2_000_000, **config) -> dict[str, int]:
    c = dict.fromkeys(PIPE_EVENTS, 0)
    bubble = (0, False, False)
    for path in paths:
        # 这一条在 EX 段时，前面三格里各是谁：（真正写了哪个寄存器，是不是读内存，是不是目的寄存器为 x0 的非 nop 指令）
        ahead = [bubble] * 3
        for s in steps(path, max_steps, **config):
            if s.i is None:
                ahead = [bubble] + ahead[:2]
                continue
            fields = READS.get(rvsim.INSNS[s.name][0], ())
            regs = [getattr(s.i, f) if f in fields else -1 for f in ("rs1", "rs2")]

            def sources() -> list[int]:                          # 两个操作数各来自前几格；0 = 从寄存器堆正常读
                return [next((d for d, (rd, _, _) in enumerate(ahead, 1) if rd and rd == reg), 0)
                        for reg in regs]

            where = sources()
            if ahead[0][1] and 1 in where:                       # 取数后使用：中间插一个气泡，数据改从 WB 段来
                c[PIPE_EVENTS[5]] += where[0] == 1
                c[PIPE_EVENTS[6]] += where[1] == 1
                ahead = [bubble] + ahead[:2]
                where = sources()
            for d in (1, 2, 3):
                c[PIPE_EVENTS[d - 1]] += d in where
            newest = ahead[0][0]
            c[PIPE_EVENTS[3]] += newest != 0 and newest == ahead[1][0] and newest in regs
            c[PIPE_EVENTS[4]] += set(where) == {1, 2}
            c[PIPE_EVENTS[7]] += s.name in rvsim.STORES and where[1] == 1
            # 每个跳转、每个成立的分支都改向，哪怕目标恰好就是下一条指令
            redirect = s.name in ("jal",
                                  "jalr") or s.name in rvsim.TAKEN and rvsim.TAKEN[s.name](s.a, s.b)
            c[PIPE_EVENTS[8]] += redirect
            c[PIPE_EVENTS[9]] += regs[0] == 0 and ahead[1][2]
            c[PIPE_EVENTS[10]] += regs[1] == 0 and ahead[1][2]
            me = (s.r.rd, s.name in rvsim.LOADS,
                  s.name not in NO_RD and s.i.rd == 0 and s.r.insn != 0x13)
            ahead = [bubble, bubble, me] if redirect else [me] + ahead[:2]
    return c


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--group")
    ap.add_argument("--pipe", action="store_true")
    ap.add_argument("--insns", action="store_true")
    ap.add_argument("--map", choices=["small", "platform"], default="small")
    ap.add_argument("--isa")
    ap.add_argument("--need", type=int, default=0)
    a = ap.parse_args(argv)
    ext = rvsim.Sim(a.map, a.isa).ext
    default = ["basic", "wide"] + [g for g in ("m", "a", "c") if g in ext]
    default += ["widec"] if "c" in ext else []
    default += ["sys"] if "zicsr" in ext else []
    groups = a.group or ",".join(default)
    for g in groups.split(","):
        if g not in GROUPS:
            print(f"rvcover：没有 {g} 这一组（有：{' '.join(GROUPS)}）", file=sys.stderr)
            return 2
    try:
        c = (count_pipe(a.files, map=a.map, isa=a.isa) if a.pipe
             else count_insns(a.files, map=a.map, isa=a.isa) if a.insns
             else count(a.files, groups, map=a.map, isa=a.isa))
    except (rvsim.SimError, OSError) as e:
        print(f"rvcover：{e}", file=sys.stderr)
        return 2
    for name, n in c.items():
        print(f"{n:8d}  {name}")
    few = [name for name, n in c.items() if n < a.need]
    if few:
        print(f"FAIL  少于 {a.need} 次的有 {len(few)} 种：{'、'.join(few)}")
    return bool(few)


if __name__ == "__main__":
    sys.exit(main())
