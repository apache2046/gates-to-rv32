#!/usr/bin/env python3
"""rvsim —— 教学用的 RV32I 指令集模拟器（ISS）。

它不模拟任何电路，只按指令集手册的定义，一条一条地执行指令：取出一条，改寄存器 / 存储器 / PC，
再取下一条。后面各章的 CPU 都以它的结果为标准答案。

用法：python3 tools/rvsim.py prog.hex [--trace] [--regs] [--max N] [--expect a0=55,gp=1]
                                      [--mem 地址:字数] [--ram 字节数] [--traps] [--m]
  prog.hex    $readmemh 格式（每行一个 32 位字），装到地址 0，PC 从 0 开始
  --trace     每执行一条指令打印一行：序号、PC、机器码、反汇编、它改了什么
  --regs      结束时打印全部 32 个寄存器
  --expect    结束时检查寄存器的值，不符则退出码为 1（用来给练习判分）
  --mem       结束时打印一段存储器
  --traps     打开 CSR 与陷入（第 14 章）；不加时，ecall / CSR 指令 / 非法指令都直接报错停下
  --m         接受 RV32M 的乘除指令
停机约定：执行到 ebreak 就结束。

存储映射（和第 15 章的 SoC 相同）：
  0x0000_0000 起          RAM（默认 64 KiB），程序和数据都在里面
  0x1000_0000  UART 发送   写入的低 8 位作为一个字符输出；0x1000_0004 读出 1（随时可发）
  0x2000_0000  定时器      mtime 低 / 高，mtimecmp 低 / 高（各 4 字节）
  0x3000_0000  GPIO        低 8 位（第 15 章）

作为模块：
    sim = Sim(); sim.load_words(words); r = sim.step()   # r 是一条 Retire 记录
    disasm(0x00a00513)  ->  'addi a0, zero, 10'
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

MASK = 0xFFFF_FFFF
ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REG_INDEX = {**{n: i for i, n in enumerate(ABI)}, **{f"x{i}": i for i in range(32)}, "fp": 8}

UART_TX, UART_STATUS = 0x1000_0000, 0x1000_0004
TIMER = 0x2000_0000                      # +0 mtime, +4 mtimeh, +8 mtimecmp, +12 mtimecmph
GPIO = 0x3000_0000                       # 低 8 位：输出引脚（第 15 章的 SoC）

CSR_NAMES = {0x300: "mstatus", 0x301: "misa", 0x304: "mie", 0x305: "mtvec", 0x340: "mscratch", 0x341: "mepc",
             0x342: "mcause", 0x343: "mtval", 0x344: "mip",
             0xF11: "mvendorid", 0xF12: "marchid", 0xF13: "mimpid", 0xF14: "mhartid"}     # 和 cpu/rtl/csr.sv 实现的一一对应
# 反汇编时还认得、但这颗处理器没有实现的几个标准 CSR（访问它们会触发非法指令例外）
CSR_DISASM = {**CSR_NAMES, 0xB00: "mcycle", 0xB02: "minstret", 0xB80: "mcycleh", 0xB82: "minstreth"}
MSTATUS_MIE, MSTATUS_MPIE, MSTATUS_MPP = 1 << 3, 1 << 7, 3 << 11
MTI = 7                                  # machine timer interrupt: bit 7 of mie / mip
CAUSE_NAMES = {0: "取指地址未对齐", 1: "取指访问错误", 2: "非法指令", 3: "断点", 4: "读地址未对齐", 5: "读访问错误",
               6: "写地址未对齐", 7: "写访问错误", 11: "ecall", 0x8000_0007: "定时器中断"}


def sx(value: int, bits: int) -> int:
    """把 value 的低 bits 位看成有符号数。"""
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


# ------------------------------------------------------------------ 译码：把 32 位拆成各个字段
@dataclass
class Fields:
    opcode: int
    rd: int
    funct3: int
    rs1: int
    rs2: int
    funct7: int
    imm_i: int
    imm_s: int
    imm_b: int
    imm_u: int
    imm_j: int


def fields(insn: int) -> Fields:
    return Fields(
        opcode=insn & 0x7F, rd=(insn >> 7) & 31, funct3=(insn >> 12) & 7, rs1=(insn >> 15) & 31,
        rs2=(insn >> 20) & 31, funct7=insn >> 25,
        imm_i=sx(insn >> 20, 12),
        imm_s=sx(((insn >> 25) << 5) | ((insn >> 7) & 31), 12),
        imm_b=sx(((insn >> 31) << 12) | (((insn >> 7) & 1) << 11) | (((insn >> 25) & 0x3F) << 5) | (((insn >> 8) & 15) << 1), 13),
        imm_u=insn & 0xFFFF_F000,
        imm_j=sx(((insn >> 31) << 20) | (((insn >> 12) & 0xFF) << 12) | (((insn >> 20) & 1) << 11) | (((insn >> 21) & 0x3FF) << 1), 21),
    )


OP_LUI, OP_AUIPC, OP_JAL, OP_JALR = 0b0110111, 0b0010111, 0b1101111, 0b1100111
OP_BRANCH, OP_LOAD, OP_STORE, OP_IMM, OP_REG = 0b1100011, 0b0000011, 0b0100011, 0b0010011, 0b0110011
OP_FENCE, OP_SYSTEM = 0b0001111, 0b1110011

BRANCH = {0: "beq", 1: "bne", 4: "blt", 5: "bge", 6: "bltu", 7: "bgeu"}
LOAD = {0: "lb", 1: "lh", 2: "lw", 4: "lbu", 5: "lhu"}
STORE = {0: "sb", 1: "sh", 2: "sw"}
IMM = {0: "addi", 2: "slti", 3: "sltiu", 4: "xori", 6: "ori", 7: "andi"}
REG = {(0, 0): "add", (0x20, 0): "sub", (0, 1): "sll", (0, 2): "slt", (0, 3): "sltu", (0, 4): "xor",
       (0, 5): "srl", (0x20, 5): "sra", (0, 6): "or", (0, 7): "and"}
MULDIV = {0: "mul", 1: "mulh", 2: "mulhsu", 3: "mulhu", 4: "div", 5: "divu", 6: "rem", 7: "remu"}
CSROP = {1: "csrrw", 2: "csrrs", 3: "csrrc", 5: "csrrwi", 6: "csrrsi", 7: "csrrci"}


def mnemonic(insn: int, m_ext: bool = True) -> str | None:
    """指令的助记符；不是合法的 RV32I（+M、Zicsr）指令时返回 None。"""
    f = fields(insn)
    if insn & 3 != 3:
        return None
    op = f.opcode
    if op == OP_LUI:
        return "lui"
    if op == OP_AUIPC:
        return "auipc"
    if op == OP_JAL:
        return "jal"
    if op == OP_JALR:
        return "jalr" if f.funct3 == 0 else None
    if op == OP_BRANCH:
        return BRANCH.get(f.funct3)
    if op == OP_LOAD:
        return LOAD.get(f.funct3)
    if op == OP_STORE:
        return STORE.get(f.funct3)
    if op == OP_IMM:
        if f.funct3 == 1:
            return "slli" if f.funct7 == 0 else None
        if f.funct3 == 5:
            return {0: "srli", 0x20: "srai"}.get(f.funct7)
        return IMM[f.funct3]
    if op == OP_REG:
        if f.funct7 == 1:
            return MULDIV[f.funct3] if m_ext else None
        return REG.get((f.funct7, f.funct3))
    if op == OP_FENCE:
        return "fence" if f.funct3 == 0 else None
    if op == OP_SYSTEM:
        if f.funct3 == 0:
            return {0x0000_0073: "ecall", 0x0010_0073: "ebreak", 0x3020_0073: "mret", 0x1050_0073: "wfi"}.get(insn)
        return CSROP.get(f.funct3)
    return None


def disasm(insn: int, pc: int | None = None) -> str:
    """反汇编成规范写法（不还原伪指令）。给出 pc 时，分支和 jal 的目标写成绝对地址。"""
    name = mnemonic(insn)
    if name is None:
        return f".word 0x{insn:08x}"
    f = fields(insn)
    rd, rs1, rs2 = ABI[f.rd], ABI[f.rs1], ABI[f.rs2]

    def target(off: int) -> str:
        return f"0x{(pc + off) & MASK:x}" if pc is not None else f".{off:+d}"

    if name in ("lui", "auipc"):
        return f"{name} {rd}, 0x{f.imm_u >> 12:x}"
    if name == "jal":
        return f"jal {rd}, {target(f.imm_j)}"
    if name == "jalr" or name in LOAD.values():
        return f"{name} {rd}, {f.imm_i}({rs1})"
    if name in BRANCH.values():
        return f"{name} {rs1}, {rs2}, {target(f.imm_b)}"
    if name in STORE.values():
        return f"{name} {rs2}, {f.imm_s}({rs1})"
    if name in ("slli", "srli", "srai"):
        return f"{name} {rd}, {rs1}, {f.rs2}"
    if name in IMM.values():
        return f"{name} {rd}, {rs1}, {f.imm_i}"
    if name in REG.values() or name in MULDIV.values():
        return f"{name} {rd}, {rs1}, {rs2}"
    if name in CSROP.values():
        csr = CSR_DISASM.get(insn >> 20, f"0x{insn >> 20:03x}")
        return f"{name} {rd}, {csr}, {f.rs1 if f.funct3 >= 5 else rs1}"
    return name                                           # ecall ebreak mret wfi fence


# ------------------------------------------------------------------ 执行
class SimError(Exception):
    """模拟器没法继续：非法指令、访问了不存在的地址……（没有打开 --traps 时）"""


class Trap(Exception):
    def __init__(self, cause: int, tval: int = 0):
        super().__init__(cause, tval)
        self.cause, self.tval = cause, tval


@dataclass
class Retire:
    """一条指令执行完，对外可见的全部变化。和第 11 章 RTL 的“退休接口”一一对应。"""
    order: int                 # 第几条（从 0 数）
    pc: int
    insn: int
    next_pc: int
    rd: int = 0                # 写了哪个寄存器（0 表示没写）
    rd_val: int = 0
    mem_addr: int = 0
    mem_rmask: int = 0         # 读了哪几个字节（4 位）
    mem_wmask: int = 0         # 写了哪几个字节
    mem_rdata: int = 0
    mem_wdata: int = 0
    trap: int | None = None    # 发生例外时的 mcause
    intr: bool = False         # 这条指令是中断处理程序的第一条
    halt: bool = False         # ebreak：停机

    def line(self) -> str:
        """对拍用的一行文本：RTL 的测试台打印同样格式，两边逐行比较。"""
        return (f"{self.pc:08x} {self.insn:08x} x{self.rd:02d} {self.rd_val:08x} "
                f"{self.mem_addr if self.mem_wmask else 0:08x} {self.mem_wmask:x} {self.mem_wdata if self.mem_wmask else 0:08x}"
                + (" T" if self.trap is not None else "") + (" I" if self.intr else ""))       # 例外 / 中断入口（第 14 章）


class Sim:
    def __init__(self, ram_bytes: int = 1 << 16, traps: bool = False, m_ext: bool = False):
        self.ram = bytearray(ram_bytes)
        self.x = [0] * 32
        self.pc = 0
        self.traps, self.m_ext = traps, m_ext
        self.count = 0                     # 已经执行完的指令数
        self.halted = False
        self.uart = bytearray()            # 写到串口的全部字节
        self.gpio = 0                      # GPIO 输出寄存器
        self.mtime, self.mtimecmp = 0, (1 << 64) - 1
        self.csr = {"mstatus": MSTATUS_MPP, "mie": 0, "mtvec": 0, "mscratch": 0, "mepc": 0, "mcause": 0, "mtval": 0}
        self.written = {0}                 # 程序写过的寄存器（没写过的在真实硬件里是不确定的值）
        self.mmio_read = None              # 对拍时可以挂一个函数：fn(addr) -> 值或 None
        self._mem = (0, 0, 0, 0, 0)        # 本条指令的访存记录

    # ---- 装载
    def load_words(self, words: list[int], addr: int = 0) -> None:
        for i, w in enumerate(words):
            self.ram[addr + 4 * i:addr + 4 * i + 4] = (w & MASK).to_bytes(4, "little")

    def load_hex(self, path: str | Path) -> int:
        words = read_hex(path)
        self.load_words(words)
        return len(words)

    # ---- 存储器与外设
    def _fault(self, cause: int, addr: int):
        raise Trap(cause, addr)

    def read(self, addr: int, size: int, cause: int = 5) -> int:
        if addr % size:
            self._fault(cause - 1, addr)
        if addr + size <= len(self.ram):
            return int.from_bytes(self.ram[addr:addr + size], "little")
        if self.mmio_read is not None:
            hooked = self.mmio_read(addr)
            if hooked is not None:
                return hooked & ((1 << 8 * size) - 1)
        if addr == UART_TX:
            return 0
        if addr == UART_STATUS:
            return 1
        if TIMER <= addr < TIMER + 16 and size == 4:
            reg = self.mtime if addr < TIMER + 8 else self.mtimecmp
            return (reg >> (32 if addr & 4 else 0)) & MASK
        if addr == GPIO:
            return self.gpio
        self._fault(cause, addr)

    def write(self, addr: int, size: int, value: int) -> None:
        if addr % size:
            self._fault(6, addr)
        if addr + size <= len(self.ram):
            self.ram[addr:addr + size] = (value & ((1 << 8 * size) - 1)).to_bytes(size, "little")
        elif addr == UART_TX:
            self.uart.append(value & 0xFF)
        elif TIMER <= addr < TIMER + 16 and size == 4:
            name = "mtime" if addr < TIMER + 8 else "mtimecmp"
            old = getattr(self, name)
            setattr(self, name, (old & 0xFFFF_FFFF) | (value << 32) if addr & 4 else (old & ~0xFFFF_FFFF) | (value & MASK))
        elif addr == GPIO:
            self.gpio = value & 0xFF
        else:
            self._fault(7, addr)

    # ---- CSR
    @property
    def mip(self) -> int:
        return (1 << MTI) if self.mtime >= self.mtimecmp else 0

    def csr_read(self, num: int) -> int:
        name = CSR_NAMES.get(num)
        if name in self.csr:
            return self.csr[name]
        if name == "mip":
            return self.mip
        if name == "misa":
            return 0x4000_0100 | (0x1000 if self.m_ext else 0)
        if name in ("mvendorid", "marchid", "mimpid", "mhartid"):
            return 0
        raise Trap(2)

    def csr_write(self, num: int, value: int) -> None:
        name = CSR_NAMES.get(num)
        if num >> 10 == 3 or name is None:               # 0xC00–0xFFF 是只读的
            raise Trap(2)
        value &= MASK
        if name == "mstatus":
            self.csr[name] = (value & (MSTATUS_MIE | MSTATUS_MPIE)) | MSTATUS_MPP
        elif name == "mie":
            self.csr[name] = value & (1 << MTI)
        elif name in ("mtvec", "mepc"):
            self.csr[name] = value & ~3
        elif name in ("mscratch", "mcause", "mtval"):
            self.csr[name] = value
        # misa、mip：写入被忽略

    def _enter_trap(self, cause: int, tval: int, epc: int) -> None:
        st = self.csr["mstatus"]
        self.csr["mstatus"] = (st & ~(MSTATUS_MIE | MSTATUS_MPIE)) | (MSTATUS_MPIE if st & MSTATUS_MIE else 0) | MSTATUS_MPP
        self.csr["mepc"], self.csr["mcause"], self.csr["mtval"] = epc & ~3, cause & MASK, tval & MASK
        self.pc = self.csr["mtvec"]

    def interrupt_ready(self) -> bool:
        return bool(self.traps and self.csr["mstatus"] & MSTATUS_MIE and self.csr["mie"] & self.mip)

    # ---- 一条指令
    def step(self, irq: bool | None = None) -> Retire:
        """执行一条指令。irq：None = 由模拟器自己的定时器决定是否进中断；True / False = 由调用者决定（对拍）。"""
        if self.halted:
            raise SimError("已经停机")
        intr = False
        if self.traps and (self.interrupt_ready() if irq is None else irq):
            self._enter_trap(0x8000_0000 | MTI, 0, self.pc)
            intr = True
        pc = self.pc
        ret = Retire(order=self.count, pc=pc, insn=0, next_pc=(pc + 4) & MASK, intr=intr)
        self._mem = (0, 0, 0, 0, 0)
        try:
            if pc & 3:
                raise Trap(0, pc)
            if pc + 4 > len(self.ram):
                raise Trap(1, pc)
            ret.insn = insn = int.from_bytes(self.ram[pc:pc + 4], "little")
            self._execute(insn, ret)
            if ret.next_pc & 3:
                raise Trap(0, ret.next_pc)
        except Trap as t:
            if not self.traps:
                what = CAUSE_NAMES.get(t.cause, f"例外 {t.cause}")
                raise SimError(f"pc=0x{pc:08x}  {ret.insn:08x}  {disasm(ret.insn, pc)}：{what}"
                               + (f"（地址 0x{t.tval:08x}）" if t.cause not in (2, 3, 11) else "")) from None
            ret.rd = ret.rd_val = 0
            ret.mem_wmask = ret.mem_rmask = 0
            ret.trap = t.cause
            self._enter_trap(t.cause, ret.insn if t.cause == 2 else t.tval, pc)
            ret.next_pc = self.pc
        else:
            if ret.rd:
                self.x[ret.rd] = ret.rd_val
                self.written.add(ret.rd)
            ret.mem_addr, ret.mem_rmask, ret.mem_wmask, ret.mem_rdata, ret.mem_wdata = self._mem
            if ret.mem_wmask:
                size = bin(ret.mem_wmask).count("1")
                self.write(ret.mem_addr, size, ret.mem_wdata)        # 地址和对齐在 _execute 里已经检查过
            self.pc = ret.next_pc
        self.count += 1
        self.mtime += 1
        return ret

    def _execute(self, insn: int, ret: Retire) -> None:
        name = mnemonic(insn, self.m_ext)
        if name is None:
            raise Trap(2)
        f = fields(insn)
        x, pc = self.x, ret.pc
        a, b = x[f.rs1], x[f.rs2]
        sa, sb = sx(a, 32), sx(b, 32)

        def wr(value: int) -> None:
            ret.rd, ret.rd_val = f.rd, (value & MASK if f.rd else 0)

        if name == "lui":
            wr(f.imm_u)
        elif name == "auipc":
            wr(pc + f.imm_u)
        elif name == "jal":
            wr(pc + 4)
            ret.next_pc = (pc + f.imm_j) & MASK
        elif name == "jalr":
            wr(pc + 4)
            ret.next_pc = (a + f.imm_i) & MASK & ~1
        elif name in BRANCH.values():
            taken = {"beq": a == b, "bne": a != b, "blt": sa < sb, "bge": sa >= sb, "bltu": a < b, "bgeu": a >= b}[name]
            if taken:
                ret.next_pc = (pc + f.imm_b) & MASK
        elif name in LOAD.values():
            addr = (a + f.imm_i) & MASK
            size = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4}[name]
            raw = self.read(addr, size)
            wr(sx(raw, 8 * size) if name in ("lb", "lh") else raw)
            self._mem = (addr, (1 << size) - 1, 0, raw, 0)
        elif name in STORE.values():
            addr = (a + f.imm_s) & MASK
            size = {"sb": 1, "sh": 2, "sw": 4}[name]
            if addr % size:
                raise Trap(6, addr)
            if not (addr + size <= len(self.ram) or addr in (UART_TX, GPIO) or (TIMER <= addr < TIMER + 16 and size == 4)):
                raise Trap(7, addr)
            self._mem = (addr, 0, (1 << size) - 1, 0, b & ((1 << 8 * size) - 1))
        elif name in IMM.values() or name in ("slli", "srli", "srai") or name in REG.values():
            if f.opcode == OP_IMM:
                b, sb = f.imm_i & MASK, f.imm_i
                name = {"addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or", "andi": "and",
                        "slli": "sll", "srli": "srl", "srai": "sra"}[name]
            sh = b & 31
            wr({"add": a + b, "sub": a - b, "sll": a << sh, "slt": int(sa < sb), "sltu": int(a < b), "xor": a ^ b,
                "srl": a >> sh, "sra": sa >> sh, "or": a | b, "and": a & b}[name])
        elif name in MULDIV.values():
            wr(self._muldiv(name, a, b, sa, sb))
        elif name == "fence" or name == "wfi":
            if name == "wfi" and not self.traps:
                raise Trap(2)
        elif name == "ebreak":
            ret.halt = self.halted = True
            ret.next_pc = pc
        else:                                             # ecall mret csr*
            if not self.traps:
                raise Trap(2)
            if name == "ecall":
                raise Trap(11)
            if name == "mret":
                st = self.csr["mstatus"]
                self.csr["mstatus"] = (st & ~MSTATUS_MIE) | (MSTATUS_MIE if st & MSTATUS_MPIE else 0) | MSTATUS_MPIE
                ret.next_pc = self.csr["mepc"]
            else:
                num = insn >> 20
                src = f.rs1 if f.funct3 >= 5 else a       # 带 i 的版本：rs1 字段本身就是 5 位立即数
                kind = name.rstrip("i")
                writes = kind == "csrrw" or f.rs1 != 0
                old = self.csr_read(num) if (kind != "csrrw" or f.rd != 0) else 0
                if writes:
                    self.csr_write(num, {"csrrw": src, "csrrs": old | src, "csrrc": old & ~src}[kind])
                wr(old)

    @staticmethod
    def _muldiv(name: str, a: int, b: int, sa: int, sb: int) -> int:
        if name == "mul":
            return a * b
        if name == "mulh":
            return (sa * sb) >> 32
        if name == "mulhsu":
            return (sa * b) >> 32
        if name == "mulhu":
            return (a * b) >> 32
        if name in ("div", "rem"):
            if sb == 0:
                return -1 if name == "div" else sa
            q = abs(sa) // abs(sb) * (-1 if (sa < 0) != (sb < 0) else 1)     # 向零取整
            return q if name == "div" else sa - q * sb
        if b == 0:
            return MASK if name == "divu" else a
        return a // b if name == "divu" else a % b

    def run(self, max_steps: int = 1_000_000, on_retire=None) -> int:
        """一直执行到 ebreak 或者步数用完；返回执行的指令数。"""
        start = self.count
        while not self.halted and self.count - start < max_steps:
            r = self.step()
            if on_retire:
                on_retire(r)
        return self.count - start


# ------------------------------------------------------------------ 文件与显示
def read_hex(path: str | Path) -> list[int]:
    words = []
    for line in Path(path).read_text().split("\n"):
        line = line.split("//")[0].split("#")[0].strip()
        if line:
            words.extend(int(tok, 16) for tok in line.split() if not tok.startswith("@"))
    return words


def effect(r: Retire) -> str:
    """这条指令改了什么，写成一小段文字。"""
    parts = []
    if r.trap is not None:
        parts.append(f"陷入：{CAUSE_NAMES.get(r.trap, r.trap)}")
    if r.rd:
        parts.append(f"{ABI[r.rd]} = {r.rd_val:08x}")
    if r.mem_wmask:
        n = bin(r.mem_wmask).count("1")
        parts.append(f"mem[{r.mem_addr:08x}] = {r.mem_wdata:0{2 * n}x}")
    if r.next_pc != (r.pc + 4) & MASK and not r.halt:
        parts.append(f"跳到 {r.next_pc:08x}")
    if r.halt:
        parts.append("停机")
    return "   ".join(parts)


def trace_line(r: Retire) -> str:
    return f"{r.order:6d}  {r.pc:08x}  {r.insn:08x}  {disasm(r.insn, r.pc):<28} {effect(r)}".rstrip()


def format_regs(x: list[int]) -> str:
    rows = []
    for i in range(0, 32, 4):
        rows.append("   ".join(f"{'x' + str(j):>3} {ABI[j]:<4} {x[j]:08x}" for j in range(i, i + 4)))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RV32I 指令集模拟器", add_help=True)
    ap.add_argument("hex")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--regs", action="store_true")
    ap.add_argument("--max", type=int, default=1_000_000)
    ap.add_argument("--expect", default="")
    ap.add_argument("--mem", default="")
    ap.add_argument("--ram", type=lambda s: int(s, 0), default=1 << 16)
    ap.add_argument("--traps", action="store_true")
    ap.add_argument("--m", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--lines", metavar="FILE", help="把对拍用的退休记录写到文件")
    a = ap.parse_args(argv)

    sim = Sim(a.ram, traps=a.traps, m_ext=a.m)
    sim.load_hex(a.hex)
    lines = open(a.lines, "w", encoding="utf-8") if a.lines else None
    shown = 0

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

    try:
        sim.run(a.max, on_retire)
    except SimError as e:
        print(f"rvsim：{e}", file=sys.stderr)
        return 2
    finally:
        if lines:
            lines.close()
    if sim.uart and a.trace:
        print("串口输出：" + sim.uart.decode("latin-1").rstrip("\n"))
    if not a.quiet:
        if sim.halted:
            print(f"停机：ebreak，pc = 0x{sim.pc:08x}，共执行 {sim.count} 条指令")
        else:
            print(f"没有停机：已执行 {sim.count} 条指令（--max 的上限），pc = 0x{sim.pc:08x}")
    if a.regs:
        print(format_regs(sim.x))
    if a.mem:
        addr, _, n = a.mem.partition(":")
        base = int(addr, 0)
        for i in range(int(n or "4", 0)):
            print(f"mem[{base + 4 * i:08x}] = {int.from_bytes(sim.ram[base + 4 * i:base + 4 * i + 4], 'little'):08x}")
    bad = 0
    for item in filter(None, a.expect.split(",")):
        reg, _, want = item.partition("=")
        got, want_v = sim.x[REG_INDEX[reg.strip()]], int(want, 0) & MASK
        if got != want_v:
            print(f"FAIL  {reg} = 0x{got:08x}（{sx(got, 32)}），应为 0x{want_v:08x}（{sx(want_v, 32)}）")
            bad += 1
    if a.expect and not bad and sim.halted:
        print(f"PASS  {a.expect}")
    return 1 if bad or not sim.halted else 0


if __name__ == "__main__":
    sys.exit(main())
