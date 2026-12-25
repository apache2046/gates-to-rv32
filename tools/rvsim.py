#!/usr/bin/env python3
"""rvsim —— 教学用的 RV32 指令集模拟器（ISS），用 Python 写，图的是好读。

它不模拟任何电路，只按指令集手册的定义，一条一条地执行指令：取出一条，改寄存器 / 存储器 / pc，再取下一条。
后面各章的处理器都以它的结果为标准答案。要跑几百万条以上的程序，用 iss/ 里的 C++ 版，两者的结果逐条相同。

用法：python3 tools/rvsim.py [选项] 程序.hex
  程序.hex            $readmemh 格式（每行一个 32 位字），从 RAM 的起点放起，pc 也从那里开始
  --map small         （默认）RAM 从 0 开始，64 KiB；只有 RV32I；执行到 ebreak 就停机
  --map platform      RAM 从 0x8000_0000 开始，1 MiB；RV32IMAC，有 CSR、trap、M 态和 U 态；写关机口停机
  --isa 名字          换一套指令集，例如 rv32im、rv32imacu_zicsr_zifencei_zicntr（u 表示有用户态）
  --ram 字节数        RAM 的大小
  --trace             每条指令打印一行：第几条（从 1 数起）、pc、机器码、反汇编、它改了什么
  --regs              结束时打印全部 32 个寄存器
  --expect a0=55,gp=1 结束时检查寄存器的值，不符则退出码为 1（用来给练习判分）
  --mem 地址:字数     结束时打印一段存储器
  --max N             最多执行 N 条指令（默认一百万）
  --lines 文件        每条指令写一行退休记录，用来和处理器比较（rvcheck.py）
  --input 文字        放进串口的输入
两种地图的设备地址相同，见 rv_devices.py。

作为模块：
    sim = Sim(); sim.load_words(words); r = sim.step()      # r 是一份 Retire 记录
    disasm(0x00a00513)  ->  'addi a0, zero, 10'
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rv_rvc  # noqa: E402
from rv_devices import MEIP, MSIP, MTIP, Devices  # noqa: E402

MASK = 0xFFFF_FFFF
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG_INDEX = {**{n: i for i, n in enumerate(ABI)}, **{f"x{i}": i for i in range(32)}, "fp": 8}


def sx(value: int, bits: int) -> int:
    """把 value 的低 bits 位看成有符号数。"""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


# ================================================================== 一、译码
OP_LUI, OP_AUIPC, OP_JAL, OP_JALR = 0b0110111, 0b0010111, 0b1101111, 0b1100111
OP_BRANCH, OP_LOAD, OP_STORE = 0b1100011, 0b0000011, 0b0100011
OP_IMM, OP_REG, OP_AMO, OP_FENCE, OP_SYSTEM = 0b0010011, 0b0110011, 0b0101111, 0b0001111, 0b1110011

# 类型：(机器码里哪些位是固定的, 汇编里操作数的写法)
KINDS = {
    "R": (0xFE00_707F, "rd, rs1, rs2"),    "I": (0x0000_707F, "rd, rs1, imm"),
    "SH": (0xFE00_707F, "rd, rs1, imm"),   "L": (0x0000_707F, "rd, imm(rs1)"),
    "S": (0x0000_707F, "rs2, imm(rs1)"),   "B": (0x0000_707F, "rs1, rs2, target"),
    "U": (0x0000_007F, "rd, hi20"),        "J": (0x0000_007F, "rd, target"),
    "CSR": (0x0000_707F, "rd, csr, rs1"),  "CSRI": (0x0000_707F, "rd, csr, uimm"),
    "AMO": (0xF800_707F, "rd, rs2, (rs1)"), "LR": (0xF9F0_707F, "rd, (rs1)"),
    "FENCE": (0x0000_707F, "sets"),        "SYS": (0xFFFF_FFFF, ""),
    "FENCEI": (0x0000_707F, ""),
}
# 指令：名字 → (类型, 固定的那些位的值)
INSNS: dict[str, tuple[str, int]] = {
    "lui": ("U", OP_LUI), "auipc": ("U", OP_AUIPC), "jal": ("J", OP_JAL), "jalr": ("L", OP_JALR),
    "fence": ("FENCE", OP_FENCE), "fence.i": ("FENCEI", 0x100F), "ecall": ("SYS", 0x0000_0073),
    "ebreak": ("SYS", 0x0010_0073), "mret": ("SYS", 0x3020_0073), "wfi": ("SYS", 0x1050_0073),
    "lr.w": ("LR", 0x1000_202F),
}


def _family(kind: str, opcode: int, names: str, funct3: str, funct7: int = 0) -> list[str]:
    """登记一族指令：opcode 相同，只有 funct3 不同。"""
    for name, f3 in zip(names.split(), funct3):
        INSNS[name] = (kind, funct7 << 25 | int(f3) << 12 | opcode)
    return names.split()


BRANCHES = _family("B", OP_BRANCH, "beq bne blt bge bltu bgeu", "014567")
LOADS = _family("L", OP_LOAD, "lb lh lw lbu lhu", "01245")
STORES = _family("S", OP_STORE, "sb sh sw", "012")
IMMS = _family("I", OP_IMM, "addi slti sltiu xori ori andi", "023467")
SHIFTS = _family("SH", OP_IMM, "slli srli", "15") + _family("SH", OP_IMM, "srai", "5", 0x20)
REGS = (_family("R", OP_REG, "add sll slt sltu xor srl or and", "01234567")
        + _family("R", OP_REG, "sub sra", "05", 0x20))
MULDIV = _family("R", OP_REG, "mul mulh mulhsu mulhu div divu rem remu", "01234567", 1)
CSROPS = (_family("CSR", OP_SYSTEM, "csrrw csrrs csrrc", "123")
          + _family("CSRI", OP_SYSTEM, "csrrwi csrrsi csrrci", "567"))
AMOS = {       # 名字 → 机器码的 [31:27] 位
    "sc.w": 0x03, "amoswap.w": 0x01, "amoadd.w": 0x00, "amoxor.w": 0x04, "amoand.w": 0x0C,
    "amoor.w": 0x08, "amomin.w": 0x10, "amomax.w": 0x14, "amominu.w": 0x18, "amomaxu.w": 0x1C,
}
for _name, _f5 in AMOS.items():
    INSNS[_name] = ("AMO", _f5 << 27 | 2 << 12 | OP_AMO)

BY_OPCODE: dict[int, list] = {}
for _name, (_kind, _match) in INSNS.items():
    BY_OPCODE.setdefault(_match & 0x7F, []).append((KINDS[_kind][0], _match, _name))


@dataclass(frozen=True)
class Insn:
    """一条指令拆开之后的样子。压缩指令和等价的 32 位指令只有 size、alias 不同。"""
    name: str
    rd: int
    rs1: int
    rs2: int
    imm: int                   # 已经做过符号扩展；移位指令是移位量，CSR 指令是 CSR 的编号
    size: int = 4              # 占几个字节
    alias: str = ""            # 压缩指令自己的名字，例如 c.addi
    operands: str = ""         # 汇编里操作数的写法


def immediate(kind: str, i: int) -> int:
    """五种格式的立即数：每一位在机器码里的位置见手册第一卷第 2 章。"""
    if kind == "S":
        return sx(i >> 25 << 5 | i >> 7 & 0x1F, 12)
    if kind == "B":
        return sx(i >> 31 << 12 | (i >> 7 & 1) << 11 | (i >> 25 & 0x3F) << 5
                  | (i >> 8 & 0xF) << 1, 13)
    if kind == "U":
        return sx(i & 0xFFFF_F000, 32)
    if kind == "J":
        return sx(i >> 31 << 20 | (i >> 12 & 0xFF) << 12 | (i >> 20 & 1) << 11
                  | (i >> 21 & 0x3FF) << 1, 21)
    if kind == "SH":
        return i >> 20 & 0x1F
    if kind in ("CSR", "CSRI"):
        return i >> 20
    return sx(i >> 20, 12)


_decoded: dict[int, Insn | None] = {}


def decode(raw: int) -> Insn | None:
    """机器码 → Insn；不认识返回 None。同一个机器码只译一次。"""
    if raw not in _decoded:
        insn = None
        if raw & 3 != 3:
            c = rv_rvc.expand(raw & 0xFFFF)
            if c:
                insn = Insn(c.like, c.rd, c.rs1, c.rs2, c.imm, 2, c.name,
                            "" if c.name == "c.nop" and not c.imm else c.operands)
        else:
            for mask, match, name in BY_OPCODE.get(raw & 0x7F, []):
                if raw & mask == match:
                    kind = INSNS[name][0]
                    insn = Insn(name, raw >> 7 & 31, raw >> 15 & 31, raw >> 20 & 31,
                                immediate(kind, raw), operands=KINDS[kind][1])
        _decoded[raw] = insn
    return _decoded[raw]


def mnemonic(raw: int) -> str | None:
    """助记符；压缩指令返回等价的 32 位指令的名字。"""
    insn = decode(raw)
    return insn.name if insn else None


def disasm(raw: int, pc: int | None = None) -> str:
    """反汇编成规范写法（不还原伪指令）。给出 pc 时，分支和 jal 的目标写成绝对地址。"""
    i = decode(raw)
    if i is None:
        return f".word 0x{raw:08x}" if raw & 3 == 3 or raw >> 16 else f".half 0x{raw:04x}"

    def fence_set(bits: int) -> str:
        return "".join(c for k, c in enumerate("iorw") if bits >> (3 - k) & 1) or "0"

    def show(m: re.Match) -> str:
        word = m.group()
        if word in ("rd", "rs1", "rs2"):
            return ABI[getattr(i, word)]
        if word == "target":
            return f".{i.imm:+d}" if pc is None else f"0x{(pc + i.imm) & MASK:x}"
        return {"imm": str(i.imm), "uimm": str(i.rs1), "hi20": f"0x{(i.imm & MASK) >> 12:x}",
                "sp": "sp",
                "csr": CSR_NAMES.get(i.imm) or OTHER_CSRS.get(i.imm, f"0x{i.imm & 0xFFF:x}"),
                "sets": f"{fence_set(raw >> 24 & 15)}, {fence_set(raw >> 20 & 15)}"}[word]

    order = {3: ".aqrl", 2: ".aq", 1: ".rl"}.get(raw >> 25 & 3, "") if raw & 0x7F == OP_AMO else ""
    if raw in (0x0100_000F, 0x8330_000F):                # fence 的两种特殊写法，有自己的名字
        return "pause" if raw == 0x0100_000F else "fence.tso"
    return f"{i.alias or i.name + order} {re.sub(r'[a-z]+[0-9]*', show, i.operands)}".rstrip()


# ================================================================== 二、每条指令做什么
def _div(a: int, b: int) -> int:                 # a、b 是有符号数；向零取整，除以 0 得 -1
    return -1 if b == 0 else abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)


def _rem(a: int, b: int) -> int:                 # 余数的符号跟着被除数，除以 0 得被除数
    return a if b == 0 else a - _div(a, b) * b


def s32(value: int) -> int:
    return sx(value, 32)


ALU = {        # a、b 是 0 – 2^32-1 的无符号数；结果只留低 32 位
    "add": lambda a, b: a + b,                      "sub": lambda a, b: a - b,
    "sll": lambda a, b: a << (b & 31),              "srl": lambda a, b: a >> (b & 31),
    "sra": lambda a, b: s32(a) >> (b & 31),         "slt": lambda a, b: int(s32(a) < s32(b)),
    "sltu": lambda a, b: int(a < b),                "xor": lambda a, b: a ^ b,
    "or": lambda a, b: a | b,                       "and": lambda a, b: a & b,
    "mul": lambda a, b: a * b,                      "mulh": lambda a, b: s32(a) * s32(b) >> 32,
    "mulhsu": lambda a, b: s32(a) * b >> 32,        "mulhu": lambda a, b: a * b >> 32,
    "div": lambda a, b: _div(s32(a), s32(b)),       "divu": lambda a, b: a // b if b else MASK,
    "rem": lambda a, b: _rem(s32(a), s32(b)),       "remu": lambda a, b: a % b if b else a,
}
ALU_IMM = {"addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or", "andi": "and",
           "slli": "sll", "srli": "srl", "srai": "sra"}
TAKEN = {      # 分支成立的条件
    "beq": lambda a, b: a == b,        "bne": lambda a, b: a != b,
    "blt": lambda a, b: s32(a) < s32(b), "bge": lambda a, b: s32(a) >= s32(b),
    "bltu": lambda a, b: a < b,        "bgeu": lambda a, b: a >= b,
}
AMO = {        # m 是内存里原来的值，b 是 rs2；结果写回内存
    "amoswap.w": lambda m, b: b,       "amoadd.w": lambda m, b: (m + b) & MASK,
    "amoxor.w": lambda m, b: m ^ b,    "amoand.w": lambda m, b: m & b,
    "amoor.w": lambda m, b: m | b,
    "amomin.w": lambda m, b: min(m, b, key=s32),  "amomax.w": lambda m, b: max(m, b, key=s32),
    "amominu.w": min,                  "amomaxu.w": max,
}
SIZE = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4, "sb": 1, "sh": 2, "sw": 4}

# ================================================================== 三、CSR 与 trap
CSR_NAMES = {      # 前两行可以读写并保存值；接着是写不进去的，除了 mip、misa 都读出 0；最后是计数器
    0x300: "mstatus", 0x304: "mie", 0x305: "mtvec", 0x306: "mcounteren", 0x340: "mscratch",
    0x341: "mepc", 0x342: "mcause", 0x343: "mtval",
    0x344: "mip", 0x301: "misa", 0x30A: "menvcfg", 0x310: "mstatush", 0xF11: "mvendorid",
    0xF12: "marchid", 0xF13: "mimpid", 0xF14: "mhartid", 0xF15: "mconfigptr",
    0xB00: "mcycle", 0xB02: "minstret", 0xB80: "mcycleh", 0xB82: "minstreth",
    0xC00: "cycle", 0xC01: "time", 0xC02: "instret",
    0xC80: "cycleh", 0xC81: "timeh", 0xC82: "instreth",
}
CSR_NUMBERS = {name: num for num, name in CSR_NAMES.items()}
OTHER_CSRS = {     # 没有实现，访问会引发非法指令异常；列出来只为了反汇编时显示名字
    0x100: "sstatus", 0x104: "sie", 0x105: "stvec", 0x140: "sscratch", 0x141: "sepc",
    0x142: "scause", 0x180: "satp", 0x302: "medeleg", 0x303: "mideleg", 0x320: "mcountinhibit",
    0x3A0: "pmpcfg0", 0x3B0: "pmpaddr0", 0x744: "mnstatus", 0x7A0: "tselect", 0x7B0: "dcsr",
}
MSTATUS_MIE, MSTATUS_MPIE, MSTATUS_MPP = 1 << 3, 1 << 7, 3 << 11
MSTATUS_MPRV, MSTATUS_TW = 1 << 17, 1 << 21
USER, MACHINE = 0, 3                             # 特权级
INTERRUPT = 1 << 31                              # mcause 的最高位：1 是中断，0 是异常
CAUSE_NAMES = {0: "取指地址未对齐", 1: "取指访问错误", 2: "非法指令", 3: "断点", 4: "读地址未对齐",
               5: "读访问错误", 6: "写地址未对齐", 7: "写访问错误", 8: "U 态的 ecall", 11: "M 态的 ecall",
               INTERRUPT | 3: "软件中断", INTERRUPT | 7: "定时器中断", INTERRUPT | 11: "外部中断"}


class SimError(Exception):
    """模拟器没法继续：没有 trap 可用的时候，遇到了非法指令、访问了不存在的地址……"""


class Trap(Exception):
    """执行到一半发现异常：原因，以及写进 mtval 的值。"""

    def __init__(self, cause: int, tval: int = 0):
        super().__init__(cause, tval)
        self.cause, self.tval = cause, tval


@dataclass
class Retire:
    """一条指令执行完，对外可见的全部变化。和 RTL 的退休接口（rv_pkg::retire_t）一一对应。"""
    order: int                 # 第几条（从 1 数起）
    pc: int
    insn: int = 0
    next_pc: int = 0
    rd: int = 0                # 写了哪个寄存器（0 表示没写）
    rd_val: int = 0
    mem_addr: int = 0
    mem_rmask: int = 0         # 读了几个字节：1、3、15
    mem_wmask: int = 0         # 写了几个字节
    mem_rdata: int = 0
    mem_wdata: int = 0
    trap: int | None = None    # 引发了异常：mcause 的值
    intr: int | None = None    # 中断 handler 的第一条指令：中断的编号（3 软件、7 定时器、11 外部）
    halt: bool = False         # ebreak 停机

    def line(self) -> str:
        """逐条对照用的一行文本：RTL 的 testbench 打印同样格式，两边逐行比较。"""
        w = self.mem_wmask
        text = (f"{self.pc:08x} {self.insn:08x} x{self.rd:02d} {self.rd_val:08x} "
                f"{self.mem_addr if w else 0:08x} {w:x} {self.mem_wdata:08x}")
        if self.trap is not None:
            text += f" T{self.trap:x}"
        if self.intr is not None:
            text += " I" if self.trap is not None else f" I{self.intr:x}"
        return text


class Sim:
    def __init__(self, map: str = "small", isa: str | None = None, ram: int | None = None):
        platform = map == "platform"
        default = "rv32imacu_zicsr_zifencei_zicntr" if platform else "rv32i"
        letters, *names = (isa or default).split("_")
        unknown = set(letters[5:]) - set("macu") | set(names) - {"zicsr", "zifencei", "zicntr"}
        if not letters.startswith("rv32i") or unknown:
            raise ValueError(f"看不懂的指令集名字 {isa}")
        self.ext = set(letters[5:]) | set(names)
        self.traps = "zicsr" in self.ext                   # 没有 CSR 就没有 trap：遇到异常直接停下
        self.ebreak_halts = not platform
        self.base = 0x8000_0000 if platform else 0
        self.ram = bytearray(ram or (1 << 20 if platform else 1 << 16))
        self.dev = Devices()
        self.x = [0] * 32
        self.pc = self.base
        self.priv = MACHINE
        self.csr = dict(mstatus=MSTATUS_MPP, mie=0, mtvec=0, mscratch=0, mepc=0, mcause=0, mtval=0,
                        mcounteren=0)
        self.mcycle = self.minstret = 0
        self.reserved: int | None = None                   # lr.w 预约的地址
        self.count = 0                                     # 已经执行的指令数（引发异常的也算）
        self.halted = False
        self.written = {0}                                 # 程序写过的寄存器（没写过的在硬件里是不确定的值）
        self._seen: int | None = None                      # 见 step()
        self._counted: set[str] = set()                    # 这条指令写过哪些计数器

    @property
    def uart(self) -> bytearray:
        """写到串口的全部字节。"""
        return self.dev.tx

    # ---- 装载
    def load_words(self, words: list[int], addr: int | None = None) -> None:
        at = (self.base if addr is None else addr) - self.base
        for i, w in enumerate(words):
            self.ram[at + 4 * i:at + 4 * i + 4] = (w & MASK).to_bytes(4, "little")

    def load_hex(self, path: str | Path) -> int:
        words = read_hex(path)
        if 4 * len(words) > len(self.ram):
            raise SimError(f"{path} 有 {4 * len(words)} 字节，RAM 只有 {len(self.ram)} 字节")
        self.load_words(words)
        return len(words)

    # ---- 存储器
    def in_ram(self, addr: int, size: int) -> bool:
        return self.base <= addr <= self.base + len(self.ram) - size

    def read(self, addr: int, size: int) -> int:
        """读内存或设备；地址不对就引发异常。"""
        if addr % size:
            raise Trap(4, addr)
        if self.in_ram(addr, size):
            return int.from_bytes(self.ram[addr - self.base:addr - self.base + size], "little")
        if not self.dev.owns(addr):
            raise Trap(5, addr)
        value = self.dev.read(addr) if self._seen is None else self._seen     # 逐条对照时，设备读出什么听处理器的
        return value & (1 << 8 * size) - 1

    def write(self, addr: int, size: int, value: int) -> None:
        if addr % size:
            raise Trap(6, addr)
        if self.in_ram(addr, size):
            self.ram[addr - self.base:addr - self.base + size] = value.to_bytes(size, "little")
        elif self.dev.owns(addr):
            self.dev.write(addr, size, value)
        else:
            raise Trap(7, addr)

    # ---- CSR
    def csr_read(self, num: int) -> int:
        name = CSR_NAMES.get(num, "")
        if num >> 8 & 3 > self.priv:                       # 编号的 [9:8] 位是最低需要的特权级
            raise Trap(2)
        if name in ("mcounteren", "menvcfg") and "u" not in self.ext:
            raise Trap(2)
        if name in self.csr:
            return self.csr[name]
        if name == "misa":
            letters = [c for c in "imacu" if c == "i" or c in self.ext]
            return 1 << 30 | sum(1 << ord(c) - ord("a") for c in letters)
        if name == "mip":
            return self.dev.mip if self._seen is None else self._seen & (MSIP | MTIP | MEIP)
        if name.removesuffix("h") in ("mcycle", "minstret", "cycle", "time", "instret"):
            if num >= 0xC00:                               # 只读的那一份：U 态能不能读，由 mcounteren 决定
                hidden = self.priv == USER and not self.csr["mcounteren"] >> (num & 3) & 1
                if hidden or "zicntr" not in self.ext:
                    raise Trap(2)
            if num & 3 != 2 and self._seen is not None:    # 周期数和时间：两边走得不一样快，听处理器的
                return self._seen
            value = (self.mcycle, self.dev.mtime, self.minstret)[num & 3]
            return value >> 32 & MASK if num & 0x80 else value & MASK
        # 读出固定为 0 的：几个标识寄存器，和 29 个性能计数器 mhpmcounter3 – 31、mhpmevent3 – 31
        if name or num & 31 >= 3 and num & ~31 in (0xB00, 0xB80, 0x320):
            return 0
        raise Trap(2)

    def csr_write(self, num: int, value: int) -> None:
        name = CSR_NAMES.get(num, "")
        aligned = ~1 if "c" in self.ext else ~3
        if name == "mstatus":                              # MPP 只能是 U 或 M：写 11 得到 M，写别的都得到 U
            keep = MSTATUS_MIE | MSTATUS_MPIE
            if "u" in self.ext:
                keep |= MSTATUS_MPRV | MSTATUS_TW
            machine = value & MSTATUS_MPP == MSTATUS_MPP or "u" not in self.ext
            self.csr[name] = value & keep | (MSTATUS_MPP if machine else 0)
        elif name in self.csr:
            legal = {"mie": MSIP | MTIP | MEIP, "mtvec": ~2, "mepc": aligned,
                     "mcounteren": 7}.get(name, MASK)
            self.csr[name] = value & legal & MASK
        elif name.removesuffix("h") in ("mcycle", "minstret"):
            attr = name.removesuffix("h")
            old = getattr(self, attr)
            new = old & MASK | value << 32 if name.endswith("h") else old & ~MASK | value
            setattr(self, attr, new)
            self._counted.add(attr)                        # 写过的计数器，这条指令就不再让它加 1
        # 其余的（misa、mip……）可以写，但写不进去

    def _csr_insn(self, i: Insn, r: Retire) -> None:
        kind = i.name[4]                                   # w 写入、s 置 1、c 清 0
        src = i.rs1 if i.name.endswith("i") else self.x[i.rs1]     # 带 i 的直接用那 5 位数
        writes = kind == "w" or i.rs1 != 0                 # csrrs、csrrc 的 rs1 是 x0 时只读不写
        num = i.imm
        old = self.csr_read(num)
        if writes:
            if num >> 10 == 3:                             # 编号 0xC00 以上的只读
                raise Trap(2)
            self.csr_write(num, {"w": src, "s": old | src, "c": old & ~src}[kind])
        r.rd, r.rd_val = i.rd, old

    # ---- trap：进去和出来
    def _enter_trap(self, cause: int, tval: int) -> None:
        c, st = self.csr, self.csr["mstatus"]
        c["mepc"], c["mcause"], c["mtval"] = self.pc, cause, tval & MASK
        c["mstatus"] = (st & (MSTATUS_MPRV | MSTATUS_TW) | (MSTATUS_MPIE if st & MSTATUS_MIE else 0)
                        | (MSTATUS_MPP if self.priv == MACHINE else 0))
        self.priv = MACHINE
        self.reserved = None
        vectored = cause & INTERRUPT and c["mtvec"] & 1    # 向量模式：每种中断有自己的入口
        self.pc = (c["mtvec"] & ~3) + (4 * (cause & 31) if vectored else 0)

    def _mret(self) -> None:
        st = self.csr["mstatus"]
        self.priv = MACHINE if st & MSTATUS_MPP else USER
        keep = st & (MSTATUS_TW | (MSTATUS_MPRV if self.priv == MACHINE else 0))
        self.csr["mstatus"] = (keep | (MSTATUS_MIE if st & MSTATUS_MPIE else 0) | MSTATUS_MPIE
                               | (0 if "u" in self.ext else MSTATUS_MPP))

    def pending_interrupt(self) -> int | None:
        """现在该响应的中断的编号；优先级：外部 11 > 软件 3 > 定时器 7。"""
        enabled = self.priv == USER or self.csr["mstatus"] & MSTATUS_MIE
        ready = self.dev.mip & self.csr["mie"] if self.traps and enabled else 0
        return next((n for n in (11, 3, 7) if ready >> n & 1), None)

    # ---- 一条指令
    def step(self, irq: int | None = None, seen: int | None = None) -> Retire:
        """执行一条指令。

        平时不带参数。逐条对照时听处理器的：irq 是它在这条指令之前响应的中断的编号（0 表示没有），
        seen 是它这条指令写进 rd 的值（只用来代替设备、时间这些模拟器自己算不出的数）。
        """
        if self.halted:
            raise SimError("已经停机")
        self._seen = seen
        self._counted = set()
        r = Retire(self.count + 1, self.pc)
        r.intr = self.pending_interrupt() if irq is None else irq or None
        if r.intr is not None:
            self._enter_trap(INTERRUPT | r.intr, 0)
            r.pc = self.pc
        try:
            self._fetch(r)
            i = decode(r.insn)
            if i is None or not self.supports(i):
                raise Trap(2, r.insn)
            r.next_pc = (r.pc + i.size) & MASK
            self._execute(i, r)
        except Trap as t:
            if not self.traps:
                where = "" if t.cause in (2, 3, 8, 11) else f"（地址 0x{t.tval:08x}）"
                raise SimError(f"pc=0x{r.pc:08x}  {r.insn:08x}  {disasm(r.insn, r.pc)}："
                               f"{CAUSE_NAMES[t.cause]}{where}") from None
            r = Retire(r.order, r.pc, r.insn, trap=t.cause, intr=r.intr)       # 异常：什么都没有做成
            self._enter_trap(t.cause, r.insn if t.cause == 2 else t.tval)
            r.next_pc = self.pc
        else:
            r.rd_val = r.rd_val & MASK if r.rd else 0
            if r.rd:
                self.x[r.rd] = r.rd_val
                self.written.add(r.rd)
            self.pc = r.next_pc
            self.minstret += "minstret" not in self._counted
        self.mcycle += "mcycle" not in self._counted
        self.dev.mtime += 1
        self.count += 1
        return r

    def _fetch(self, r: Retire) -> None:
        """先取低 16 位；最低两位是 11 才是 32 位指令，再取高 16 位。"""
        at = r.pc - self.base
        if not self.in_ram(r.pc, 2):
            raise Trap(1, r.pc)
        r.insn = int.from_bytes(self.ram[at:at + 2], "little")
        if r.insn & 3 == 3 or "c" not in self.ext:
            if not self.in_ram(r.pc + 2, 2):
                raise Trap(1, r.pc + 2)
            r.insn = int.from_bytes(self.ram[at:at + 4], "little")

    def supports(self, i: Insn) -> bool:
        """这条指令所属的扩展打开了没有。"""
        needs = ("c" if i.size == 2
                 else "m" if i.name in MULDIV
                 else "a" if i.name in AMOS or i.name == "lr.w"
                 else "zifencei" if i.name == "fence.i"
                 else "zicsr" if i.name in CSROPS or i.name in ("mret", "wfi") else "")
        return not needs or needs in self.ext

    def _jump(self, target: int, r: Retire) -> None:
        if "c" not in self.ext and target & 2:             # 没有压缩指令时，指令必须 4 字节对齐
            raise Trap(0, target & MASK)
        r.next_pc = target & MASK

    def _execute(self, i: Insn, r: Retire) -> None:
        name, a, b = i.name, self.x[i.rs1], self.x[i.rs2]
        if name in ALU:
            r.rd, r.rd_val = i.rd, ALU[name](a, b)
        elif name in ALU_IMM:
            r.rd, r.rd_val = i.rd, ALU[ALU_IMM[name]](a, i.imm & MASK)
        elif name == "lui":
            r.rd, r.rd_val = i.rd, i.imm
        elif name == "auipc":
            r.rd, r.rd_val = i.rd, r.pc + i.imm
        elif name in ("jal", "jalr"):
            link = r.next_pc                               # 返回地址：下一条指令
            self._jump(r.pc + i.imm if name == "jal" else (a + i.imm) & ~1, r)
            r.rd, r.rd_val = i.rd, link
        elif name in TAKEN:
            if TAKEN[name](a, b):
                self._jump(r.pc + i.imm, r)
        elif name in LOADS:
            addr, size = (a + i.imm) & MASK, SIZE[name]
            value = self.read(addr, size)
            r.mem_addr, r.mem_rmask, r.mem_rdata = addr, (1 << size) - 1, value
            r.rd, r.rd_val = i.rd, sx(value, 8 * size) if name in ("lb", "lh") else value
        elif name in STORES:
            addr, size = (a + i.imm) & MASK, SIZE[name]
            value = b & (1 << 8 * size) - 1
            self.write(addr, size, value)
            r.mem_addr, r.mem_wmask, r.mem_wdata = addr, (1 << size) - 1, value
        elif name in AMOS or name == "lr.w":
            self._atomic(i, a, b, r)
        elif name in CSROPS:
            self._csr_insn(i, r)
        elif name == "ebreak":
            if not self.ebreak_halts:
                raise Trap(3)
            r.halt = self.halted = True
            r.next_pc = r.pc
        elif name == "ecall":
            raise Trap(11 if self.priv == MACHINE else 8)
        elif name == "mret":
            if self.priv != MACHINE:
                raise Trap(2)
            self._mret()
            r.next_pc = self.csr["mepc"]
        elif name == "wfi":                                # 当作空操作；run() 看到它会把时间拨快
            if self.priv == USER and self.csr["mstatus"] & MSTATUS_TW:
                raise Trap(2)
        # fence、fence.i：模拟器按次序做完每一件事，没有事可做

    def _atomic(self, i: Insn, addr: int, b: int, r: Retire) -> None:
        """lr / sc / amo：只能用在 RAM 上，地址必须对齐。lr 的异常算读的，其余都算写的。"""
        load = i.name == "lr.w"
        if addr & 3:
            raise Trap(4 if load else 6, addr)
        if not self.in_ram(addr, 4):
            raise Trap(5 if load else 7, addr)
        old = self.read(addr, 4)
        if i.name == "sc.w":                               # 成功写 0，失败写 1；不管成不成功，预约都用掉了
            ok, self.reserved = self.reserved == addr, None
            r.rd, r.rd_val = i.rd, int(not ok)
            new = b if ok else None
        else:
            r.rd, r.rd_val = i.rd, old
            r.mem_rmask, r.mem_rdata = 15, old
            self.reserved = addr if load else self.reserved
            new = None if load else AMO[i.name](old, b)
        if new is not None:
            self.write(addr, 4, new)
            r.mem_wmask, r.mem_wdata = 15, new
        r.mem_addr = addr if r.mem_rmask or r.mem_wmask else 0

    def run(self, max_steps: int = 1_000_000, on_retire=None) -> int:
        """一直执行到停机或者步数用完；返回执行的指令数。"""
        start = self.count
        while not self.done and self.count - start < max_steps:
            r = self.step()
            if on_retire:
                on_retire(r)
            if r.trap is not None:
                if r.next_pc == r.pc:
                    raise SimError(f"死循环：handler 的第一条指令（pc=0x{r.pc:08x}）自己又引发异常："
                                   + CAUSE_NAMES[r.trap])
            elif r.insn == 0x1050_0073 and not self.dev.mip & self.csr["mie"]:     # wfi：把时间拨到下一次定时器
                if not self.csr["mie"] & MTIP or self.dev.mtimecmp >> 63:
                    raise SimError(f"停在 pc=0x{r.pc:08x} 的 wfi：没有任何中断会到来")
                self.dev.mtime = max(self.dev.mtime, self.dev.mtimecmp)
        return self.count - start

    @property
    def done(self) -> bool:
        return self.halted or self.dev.exit_code is not None


# ================================================================== 四、文件、显示、命令行
def read_hex(path: str | Path) -> list[int]:
    """$readmemh 格式：每行若干个 32 位字；@下标 表示从第几个字接着放（只能往后跳，中间补 0）。"""
    words: list[int] = []
    for line in Path(path).read_text().split("\n"):
        for tok in line.split("//")[0].split():
            if tok[0] != "@":
                words.append(int(tok, 16))
            elif int(tok[1:], 16) >= len(words):
                words += [0] * (int(tok[1:], 16) - len(words))
            else:
                raise SimError(f"{path}：{tok} 往回跳了")
    return words


def effect(r: Retire) -> str:
    """这条指令改了什么，写成一小段文字。"""
    parts = []
    if r.intr is not None:
        parts.append("中断入口" if r.trap is not None else CAUSE_NAMES[INTERRUPT | r.intr])
    if r.trap is not None:
        parts.append(f"异常：{CAUSE_NAMES[r.trap]}")
    if r.rd:
        parts.append(f"{ABI[r.rd]} = {r.rd_val:08x}")
    if r.mem_wmask:
        parts.append(f"mem[{r.mem_addr:08x}] = {r.mem_wdata:0{2 * r.mem_wmask.bit_length()}x}")
    if r.halt:
        parts.append("停机")
    elif r.trap is not None or r.next_pc != (r.pc + (4 if r.insn & 3 == 3 else 2)) & MASK:
        parts.append(f"跳到 {r.next_pc:08x}")
    return "  ".join(parts)


def trace_line(r: Retire) -> str:
    raw = f"{r.insn:08x}" if r.insn & 3 == 3 else f"    {r.insn:04x}"
    return f"{r.order:6d}  {r.pc:08x}  {raw}  {disasm(r.insn, r.pc):<28} {effect(r)}".rstrip()


def format_regs(x: list[int]) -> str:
    return "\n".join("   ".join(f"{'x' + str(j):>3} {ABI[j]:<4} {x[j]:08x}"
                                for j in range(i, i + 4)) for i in range(0, 32, 4))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, usage=argparse.SUPPRESS,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("hex")
    ap.add_argument("--map", choices=["small", "platform"], default="small")
    ap.add_argument("--isa")
    ap.add_argument("--ram", type=lambda s: int(s, 0))
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--regs", action="store_true")
    ap.add_argument("--max", type=int, default=1_000_000)
    ap.add_argument("--expect", default="")
    ap.add_argument("--mem", default="")
    ap.add_argument("--input", default="")
    ap.add_argument("--lines", metavar="FILE")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    lines = open(a.lines, "w", encoding="utf-8") if a.lines else None
    shown = 0
    try:
        sim = Sim(a.map, a.isa, a.ram)
        sim.load_hex(a.hex)
        sim.dev.rx += a.input.replace("\\n", "\n").encode()

        def on_retire(r: Retire) -> None:
            nonlocal shown
            if a.trace:
                print(trace_line(r))
            if lines:
                lines.write(r.line() + "\n")
            if len(sim.uart) > shown and not a.trace:
                sys.stdout.write(sim.uart[shown:].decode("latin-1"))
                sys.stdout.flush()
            shown = len(sim.uart)

        sim.run(a.max, on_retire)
    except (SimError, ValueError, OSError) as e:
        print(f"rvsim：{e}", file=sys.stderr)
        return 2
    finally:
        if lines:
            lines.close()

    code = sim.dev.exit_code
    if sim.uart and a.trace:
        print("串口输出：" + sim.uart.decode("latin-1").rstrip("\n"))
    if not a.quiet:
        why = ("停机：ebreak" if sim.halted
               else f"停机：程序写了关机口，代码 {code}" if code is not None
               else "没有停机（执行到了 --max 的上限）")
        print(f"{why}，pc = 0x{sim.pc:08x}，共执行 {sim.count} 条指令")
    if a.regs:
        print(format_regs(sim.x))
    if a.mem:
        addr, _, n = a.mem.partition(":")
        for at in range(int(addr, 0) & ~3, (int(addr, 0) & ~3) + 4 * int(n or "4", 0), 4):
            word = sim.ram[at - sim.base:at - sim.base + 4]
            print(f"mem[{at:08x}] = {int.from_bytes(word, 'little'):08x}")
    bad = 0
    for item in filter(None, a.expect.split(",")):
        reg, _, want = item.partition("=")
        got, want_v = sim.x[REG_INDEX[reg.strip()]], int(want, 0) & MASK
        if got != want_v:
            print(f"FAIL  {reg} = 0x{got:08x}（{s32(got)}），应为 0x{want_v:08x}（{s32(want_v)}）")
            bad += 1
    if a.expect and not bad and sim.done:
        print(f"PASS  {a.expect}")
    return 1 if bad else 3 if not sim.done else min(code or 0, 255)


if __name__ == "__main__":
    sys.exit(main())
