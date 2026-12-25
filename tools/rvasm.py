#!/usr/bin/env python3
"""rvasm —— 教学用的 RV32 汇编器（表驱动，两遍扫描）。

用法：python3 tools/rvasm.py prog.s -o prog.hex [选项]
  --base 地址        映像的起始地址，默认 0；大地图的程序用 --base 0x80000000
  --compress         把能压缩的指令自动写成 16 位的（等于在文件开头写 .option rvc）
  --listing          打印“地址  机器码  源代码”
  --symbols 文件     把符号表写成 JSON
  --bytes            hex 文件每行一个字节，而不是一个 32 位字
输出是 $readmemh 文本：每行一个 32 位小端字（8 位小写十六进制），从 --base 开始，末尾补零到 4 字节的整数倍。
出错时在 stderr 打印“文件:行号: 说明”，退出码为 1；一次最多报告 20 处。
作为模块：assemble(text, base=0) 返回 Image（.data .words .symbols .listing）；
  encode_one("addi a0, a0, 1") 返回 0x00150513。

认识的指令：RV32I、M、A（.aq .rl .aqrl 后缀）、Zicsr、Zifencei、mret、wfi，以及全部压缩指令 c.*。
寄存器写 x0 – x31 或 ABI 名；CSR 写名字或编号。
伪指令 nop li la mv not neg seqz snez sltz sgtz zext.b beqz bnez blez bgez bltz bgtz bgt ble bgtu bleu
  j jal jr jalr ret call tail csrr csrw csrs csrc csrwi csrsi csrci rdcycle rdtime rdinstret（和 …h）
  unimp，展开方式与 GNU as 相同。
标号、数字局部标号（1: 与 1b / 1f）、# 与 // 注释、%hi() / %lo()。
汇编指示符 .text .data .section .word .half .byte .dword .ascii .asciz .string .zero .space
  .align .balign .org .equ .set，.option rvc / norvc / push / pop
  （.globl .global .type .size 接受后忽略）；
  .insn 写自定义指令：.insn r CUSTOM_0, 3 位, 7 位, rd, rs1, rs2，还有 i s b u j 五种格式，或者 .insn 机器码。

与 GNU as 相同、但容易踩坑的规则：
  * 运算符优先级与 C 不同：* / % << >> 最高，| & ^ 其次，+ - 最低，1 + 2 << 3 = 17。
  * 0 开头的数是八进制：010 = 8。
  * 分支 / 跳转的操作数是目标地址，不是偏移：j 0x100 跳到地址 0x100。
  * li 只接受此前定义的常量；标号的地址要用 la 装入。
  * .align N 按 2^N 字节对齐，.balign N 按 N 字节对齐；.text 里用 nop 填充
    （填充长度不是 4 的倍数时，先补一个 0x00 字节和 / 或一个 2 字节的 c.nop）。
  * .org 的参数是相对本段起点的偏移。
  * .text 的末尾补齐到段内最大的对齐，.data 紧跟其后（非 .text 的 .section 都并入 .data）。
比 GNU as 严格的地方（GNU as 会静默接受或只给警告）：
  * 立即数和数据都检查范围；li 的值必须放得进 32 位。
  * 分支超出 ±4 KiB 时报错（GNU as 会悄悄改写成反向分支 + jal）。
  * 指令地址和分支 / 跳转目标必须 4 字节对齐；用了压缩指令以后，2 字节对齐就够了。
  * 符号不能重复定义，.equ / .set 也不能重新赋值。
"""
from __future__ import annotations

import argparse
import difflib
import json
import operator
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rv_rvc  # noqa: E402

# ================================================================== 一、寄存器、CSR、指令表
ABI_NAMES = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
             "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REGISTERS = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI_NAMES)}, "fp": 8}
CSRS = {
    "mstatus": 0x300, "misa": 0x301, "medeleg": 0x302, "mideleg": 0x303, "mie": 0x304,
    "mtvec": 0x305, "mcounteren": 0x306, "menvcfg": 0x30A, "mstatush": 0x310,
    "mcountinhibit": 0x320, "mscratch": 0x340, "mepc": 0x341, "mcause": 0x342, "mtval": 0x343,
    "mip": 0x344, "pmpcfg0": 0x3A0, "pmpaddr0": 0x3B0,
    "mcycle": 0xB00, "minstret": 0xB02, "mcycleh": 0xB80, "minstreth": 0xB82,
    "cycle": 0xC00, "time": 0xC01, "instret": 0xC02,
    "cycleh": 0xC80, "timeh": 0xC81, "instreth": 0xC82,
    "mvendorid": 0xF11, "marchid": 0xF12, "mimpid": 0xF13, "mhartid": 0xF14, "mconfigptr": 0xF15,
    # 课程的处理器没有下面这些（访问会引发非法指令异常），写测试程序时用得上
    "sstatus": 0x100, "sie": 0x104, "stvec": 0x105, "sscratch": 0x140, "sepc": 0x141,
    "scause": 0x142, "satp": 0x180, "mnstatus": 0x744, "tselect": 0x7A0, "dcsr": 0x7B0,
}

# 名字：(操作数的写法, opcode, funct3, funct7)
#   R     rd, rs1, rs2      I    rd, rs1, imm12     SH   rd, rs1, 移位量（funct7 = 立即数的高 7 位）
#   L     rd, imm12(rs1)    S    rs2, imm12(rs1)    B    rs1, rs2, 目标
#   U     rd, imm20         J    rd, 目标           CSR  rd, csr, rs1        CSRI  rd, csr, 5 位无符号数
#   LR    rd, (rs1)         AMO  rd, rs2, (rs1)     FENCE 前集合, 后集合
#   SYS   没有操作数（funct7 一栏是整个 12 位立即数）
OPCODES = {
    "lui":    ("U",     0b0110111, 0b000, 0),
    "auipc":  ("U",     0b0010111, 0b000, 0),
    "jal":    ("J",     0b1101111, 0b000, 0),
    "jalr":   ("L",     0b1100111, 0b000, 0),
    "beq":    ("B",     0b1100011, 0b000, 0),
    "bne":    ("B",     0b1100011, 0b001, 0),
    "blt":    ("B",     0b1100011, 0b100, 0),
    "bge":    ("B",     0b1100011, 0b101, 0),
    "bltu":   ("B",     0b1100011, 0b110, 0),
    "bgeu":   ("B",     0b1100011, 0b111, 0),
    "lb":     ("L",     0b0000011, 0b000, 0),
    "lh":     ("L",     0b0000011, 0b001, 0),
    "lw":     ("L",     0b0000011, 0b010, 0),
    "lbu":    ("L",     0b0000011, 0b100, 0),
    "lhu":    ("L",     0b0000011, 0b101, 0),
    "sb":     ("S",     0b0100011, 0b000, 0),
    "sh":     ("S",     0b0100011, 0b001, 0),
    "sw":     ("S",     0b0100011, 0b010, 0),
    "addi":   ("I",     0b0010011, 0b000, 0),
    "slti":   ("I",     0b0010011, 0b010, 0),
    "sltiu":  ("I",     0b0010011, 0b011, 0),
    "xori":   ("I",     0b0010011, 0b100, 0),
    "ori":    ("I",     0b0010011, 0b110, 0),
    "andi":   ("I",     0b0010011, 0b111, 0),
    "slli":   ("SH",    0b0010011, 0b001, 0b0000000),
    "srli":   ("SH",    0b0010011, 0b101, 0b0000000),
    "srai":   ("SH",    0b0010011, 0b101, 0b0100000),
    "add":    ("R",     0b0110011, 0b000, 0b0000000),
    "sub":    ("R",     0b0110011, 0b000, 0b0100000),
    "sll":    ("R",     0b0110011, 0b001, 0b0000000),
    "slt":    ("R",     0b0110011, 0b010, 0b0000000),
    "sltu":   ("R",     0b0110011, 0b011, 0b0000000),
    "xor":    ("R",     0b0110011, 0b100, 0b0000000),
    "srl":    ("R",     0b0110011, 0b101, 0b0000000),
    "sra":    ("R",     0b0110011, 0b101, 0b0100000),
    "or":     ("R",     0b0110011, 0b110, 0b0000000),
    "and":    ("R",     0b0110011, 0b111, 0b0000000),
    "mul":    ("R",     0b0110011, 0b000, 0b0000001),
    "mulh":   ("R",     0b0110011, 0b001, 0b0000001),
    "mulhsu": ("R",     0b0110011, 0b010, 0b0000001),
    "mulhu":  ("R",     0b0110011, 0b011, 0b0000001),
    "div":    ("R",     0b0110011, 0b100, 0b0000001),
    "divu":   ("R",     0b0110011, 0b101, 0b0000001),
    "rem":    ("R",     0b0110011, 0b110, 0b0000001),
    "remu":   ("R",     0b0110011, 0b111, 0b0000001),
    "lr.w":      ("LR",  0b0101111, 0b010, 0b0001000),     # funct7 的最低两位是 aq、rl
    "sc.w":      ("AMO", 0b0101111, 0b010, 0b0001100),
    "amoswap.w": ("AMO", 0b0101111, 0b010, 0b0000100),
    "amoadd.w":  ("AMO", 0b0101111, 0b010, 0b0000000),
    "amoxor.w":  ("AMO", 0b0101111, 0b010, 0b0010000),
    "amoand.w":  ("AMO", 0b0101111, 0b010, 0b0110000),
    "amoor.w":   ("AMO", 0b0101111, 0b010, 0b0100000),
    "amomin.w":  ("AMO", 0b0101111, 0b010, 0b1000000),
    "amomax.w":  ("AMO", 0b0101111, 0b010, 0b1010000),
    "amominu.w": ("AMO", 0b0101111, 0b010, 0b1100000),
    "amomaxu.w": ("AMO", 0b0101111, 0b010, 0b1110000),
    "fence":   ("FENCE", 0b0001111, 0b000, 0),
    "fence.i": ("SYS",   0b0001111, 0b001, 0x000),
    "fence.tso": ("SYS", 0b0001111, 0b000, 0x833),
    "pause":   ("SYS",   0b0001111, 0b000, 0x010),
    "ecall":   ("SYS",   0b1110011, 0b000, 0x000),
    "ebreak":  ("SYS",   0b1110011, 0b000, 0x001),
    "mret":    ("SYS",   0b1110011, 0b000, 0x302),
    "wfi":     ("SYS",   0b1110011, 0b000, 0x105),
    "csrrw":   ("CSR",   0b1110011, 0b001, 0),
    "csrrs":   ("CSR",   0b1110011, 0b010, 0),
    "csrrc":   ("CSR",   0b1110011, 0b011, 0),
    "csrrwi":  ("CSRI",  0b1110011, 0b101, 0),
    "csrrsi":  ("CSRI",  0b1110011, 0b110, 0),
    "csrrci":  ("CSRI",  0b1110011, 0b111, 0),
}
ORDERED = {".aq": 0b10, ".rl": 0b01, ".aqrl": 0b11}
for _name in [n for n, row in OPCODES.items() if row[0] in ("LR", "AMO")]:
    for _suffix, _bits in ORDERED.items():
        _syntax, _op, _f3, _f7 = OPCODES[_name]
        OPCODES[_name + _suffix] = (_syntax, _op, _f3, _f7 | _bits)
ARITY = {"R": 3, "I": 3, "SH": 3, "L": 2, "S": 2, "B": 3, "U": 2, "J": 2, "LR": 2, "AMO": 3,
         "CSR": 3, "CSRI": 3, "FENCE": 2, "SYS": 0}

# (伪指令, 操作数个数)：它变成的真指令。{0} {1} {2} 是它的操作数，{hi} {lo} 是相对 pc 的偏移的两半。
# li 有三种形状，见 expand()。
PSEUDO = {
    ("nop", 0):   ["addi x0, x0, 0"],         ("ret", 0):   ["jalr x0, 0(ra)"],
    ("mv", 2):    ["addi {0}, {1}, 0"],       ("not", 2):   ["xori {0}, {1}, -1"],
    ("neg", 2):   ["sub {0}, x0, {1}"],       ("seqz", 2):  ["sltiu {0}, {1}, 1"],
    ("snez", 2):  ["sltu {0}, x0, {1}"],      ("sltz", 2):  ["slt {0}, {1}, x0"],
    ("sgtz", 2):  ["slt {0}, x0, {1}"],       ("fence", 0): ["fence iorw, iorw"],
    ("beqz", 2):  ["beq {0}, x0, {1}"],       ("bnez", 2):  ["bne {0}, x0, {1}"],
    ("blez", 2):  ["bge x0, {0}, {1}"],       ("bgez", 2):  ["bge {0}, x0, {1}"],
    ("bltz", 2):  ["blt {0}, x0, {1}"],       ("bgtz", 2):  ["blt x0, {0}, {1}"],
    ("bgt", 3):   ["blt {1}, {0}, {2}"],      ("ble", 3):   ["bge {1}, {0}, {2}"],
    ("bgtu", 3):  ["bltu {1}, {0}, {2}"],     ("bleu", 3):  ["bgeu {1}, {0}, {2}"],
    ("j", 1):     ["jal x0, {0}"],            ("jal", 1):   ["jal ra, {0}"],
    ("jr", 1):    ["jalr x0, 0({0})"],        ("jalr", 1):  ["jalr ra, 0({0})"],
    ("jalr", 3):  ["jalr {0}, {2}({1})"],     ("zext.b", 2): ["andi {0}, {1}, 255"],
    ("csrr", 2):  ["csrrs {0}, {1}, x0"],     ("csrw", 2):  ["csrrw x0, {0}, {1}"],
    ("csrs", 2):  ["csrrs x0, {0}, {1}"],     ("csrc", 2):  ["csrrc x0, {0}, {1}"],
    ("csrwi", 2): ["csrrwi x0, {0}, {1}"],    ("csrsi", 2): ["csrrsi x0, {0}, {1}"],
    ("csrci", 2): ["csrrci x0, {0}, {1}"],    ("unimp", 0): ["csrrw x0, cycle, x0"],
    ("la", 2):    ["auipc {0}, {hi}", "addi {0}, {0}, {lo}"],
    ("call", 1):  ["auipc ra, {hi}", "jalr ra, {lo}(ra)"],
    ("tail", 1):  ["auipc t1, {hi}", "jalr x0, {lo}(t1)"],
    **{(f"rd{c}", 1): [f"csrrs {{0}}, {c}, x0"]
       for c in ("cycle", "time", "instret", "cycleh", "timeh", "instreth")},
}
PSEUDO_NAMES = {name for name, _ in PSEUDO} | {"li"}
PCREL = {"la", "call", "tail"}
INSN_OPCODES = {      # .insn 里 opcode 可以写的名字
    "LOAD": 0x03, "MISC_MEM": 0x0F, "OP_IMM": 0x13, "AUIPC": 0x17, "STORE": 0x23, "AMO": 0x2F,
    "OP": 0x33, "LUI": 0x37,
    "BRANCH": 0x63, "JALR": 0x67, "JAL": 0x6F, "SYSTEM": 0x73,
    "CUSTOM_0": 0x0B, "CUSTOM_1": 0x2B, "CUSTOM_2": 0x5B, "CUSTOM_3": 0x7B,
}
Eval = Callable[[str], int]


class AsmError(Exception):
    """汇编出错；str() 是“文件:行号: 说明”，有多处错误时一行一处（.others 是第一处之外的）。"""

    def __init__(self, msg: str, filename: str = "<string>", line: int = 0):
        super().__init__(msg)
        self.msg, self.filename, self.line = msg, filename, line
        self.others: list[AsmError] = []

    def __str__(self) -> str:
        where = f"{self.filename}:{self.line}" if self.line else self.filename
        return "\n".join([f"{where}: {self.msg}"] + [str(e) for e in self.others])


def fail(msg: str) -> NoReturn:
    raise AsmError(msg)


def did_you_mean(word: str, known) -> str:
    near = difflib.get_close_matches(word, known, 1, 0.7)
    return f"，是不是 {near[0]}？" if near else ""


# ================================================================== 二、六种指令格式（手册第一卷第 2 章）
def bits(value: int, hi: int, lo: int) -> int:
    """value[hi:lo]，看成无符号数（负数按二进制补码取位）。"""
    return (value >> lo) & ((1 << (hi - lo + 1)) - 1)

def enc_r(opcode: int, rd: int, funct3: int, rs1: int, rs2: int, funct7: int) -> int:
    return funct7 << 25 | rs2 << 20 | rs1 << 15 | funct3 << 12 | rd << 7 | opcode

def enc_i(opcode: int, rd: int, funct3: int, rs1: int, imm: int) -> int:
    return bits(imm, 11, 0) << 20 | rs1 << 15 | funct3 << 12 | rd << 7 | opcode

def enc_s(opcode: int, funct3: int, rs1: int, rs2: int, imm: int) -> int:
    return (bits(imm, 11, 5) << 25 | rs2 << 20 | rs1 << 15 | funct3 << 12
            | bits(imm, 4, 0) << 7 | opcode)

def enc_b(opcode: int, funct3: int, rs1: int, rs2: int, imm: int) -> int:
    return (bits(imm, 12, 12) << 31 | bits(imm, 10, 5) << 25 | rs2 << 20 | rs1 << 15
            | funct3 << 12 | bits(imm, 4, 1) << 8 | bits(imm, 11, 11) << 7 | opcode)

def enc_u(opcode: int, rd: int, imm20: int) -> int:     # imm20 就是 lui rd, imm20 里写的那个数
    return bits(imm20, 19, 0) << 12 | rd << 7 | opcode

def enc_j(opcode: int, rd: int, imm: int) -> int:
    return (bits(imm, 20, 20) << 31 | bits(imm, 10, 1) << 21 | bits(imm, 11, 11) << 20
            | bits(imm, 19, 12) << 12 | rd << 7 | opcode)


# ================================================================== 三、操作数
def check(value: int, lo: int, hi: int, what: str = "立即数") -> int:
    if not lo <= value <= hi:
        fail(f"{what} {value} 超出范围 [{lo}, {hi}]")
    return value

def reg(name: str) -> int:
    if name not in REGISTERS:
        hint = ("，寄存器名要小写" if name.lower() in REGISTERS else
                "，寄存器只有 x0 – x31" if re.fullmatch(r"x\d+", name) else did_you_mean(name, ABI_NAMES))
        fail(f"无效的寄存器 '{name}'{hint}")
    return REGISTERS[name]

def mem(operand: str) -> tuple[str, str]:
    """'imm(reg)' → ('imm', 'reg')；没写 imm 就是 0。"""
    m = re.fullmatch(r"(.*)\(\s*([^()\s]+)\s*\)", operand)
    if not m:
        fail(f"需要 offset(寄存器) 形式的操作数，而不是 '{operand}'")
    return m.group(1).strip() or "0", m.group(2)

def bare_mem(operand: str, ev: Eval) -> int:
    """原子指令的地址：只能是 (寄存器)，没有偏移。"""
    offset, base = mem(operand)
    if ev(offset) != 0:
        fail("原子指令的地址不能带偏移，应写成 (寄存器)")
    return reg(base)

def csr(operand: str, ev: Eval) -> int:
    if operand in CSRS:
        return CSRS[operand]
    try:
        number = ev(operand)
    except AsmError:
        fail(f"未知的 CSR '{operand}'{did_you_mean(operand, CSRS)}")
    return check(number, 0, 0xFFF, "CSR 编号")

def fence_set(operand: str) -> int:
    if operand == "0":
        return 0
    if not operand or not re.fullmatch(r"i?o?r?w?", operand):
        fail(f"fence 的操作数应是按 iorw 顺序的字母组合，而不是 '{operand}'")
    return sum(8 >> "iorw".index(c) for c in operand)

def pc_offset(target: int, pc: int, reach: int, align: int) -> int:
    """从 pc 到跳转目标的偏移；reach 是能跳多远：分支 4 KiB，jal 1 MiB。"""
    if target % align:
        fail(f"跳转目标 0x{target & 0xFFFFFFFF:08x} 不是 {align} 字节对齐的")
    offset = (target - pc + 2**31) % 2**32 - 2**31          # 地址按 32 位回绕
    return check(offset, -reach, reach - 2, "跳转偏移")

def hi_lo(value: int) -> tuple[int, int]:
    """把 32 位的数拆成 hi20 和 lo12，使 (hi << 12) + lo 正好等于它，lo 有符号。
    lo 的最高位是 1 时 lo 是负数，所以 hi 要多加 1：这就是四舍五入式的 +0x800。"""
    value &= 0xFFFFFFFF
    lo = ((value & 0xFFF) ^ 0x800) - 0x800
    return ((value - lo) >> 12) & 0xFFFFF, lo

def signed32(value: int) -> int:
    return ((value & 0xFFFFFFFF) ^ 0x80000000) - 0x80000000


Fields = tuple[int, int, int, int]                       # rd, rs1, rs2, imm

def parse(mn: str, ops: list[str], pc: int, ev: Eval, align: int = 4) -> Fields:
    """把一条真指令的操作数读成 (rd, rs1, rs2, imm)；用不到的是 0。"""
    syntax, _, _, f7 = OPCODES[mn]
    if len(ops) != ARITY[syntax]:
        fail(f"{mn} 需要 {ARITY[syntax]} 个操作数，这里有 {len(ops)} 个")
    if syntax == "R":
        return reg(ops[0]), reg(ops[1]), reg(ops[2]), 0
    if syntax == "I":
        return reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), -2048, 2047)
    if syntax == "SH":
        return reg(ops[0]), reg(ops[1]), 0, check(ev(ops[2]), 0, 31, "移位量")
    if syntax == "L":
        offset, base = mem(ops[1])
        return reg(ops[0]), reg(base), 0, check(ev(offset), -2048, 2047)
    if syntax == "S":
        offset, base = mem(ops[1])
        return 0, reg(base), reg(ops[0]), check(ev(offset), -2048, 2047)
    if syntax == "B":
        return 0, reg(ops[0]), reg(ops[1]), pc_offset(ev(ops[2]), pc, 1 << 12, align)
    if syntax == "U":
        return reg(ops[0]), 0, 0, check(ev(ops[1]), 0, 0xFFFFF)
    if syntax == "J":
        return reg(ops[0]), 0, 0, pc_offset(ev(ops[1]), pc, 1 << 20, align)
    if syntax == "LR":
        return reg(ops[0]), bare_mem(ops[1], ev), 0, 0
    if syntax == "AMO":
        return reg(ops[0]), bare_mem(ops[2], ev), reg(ops[1]), 0
    if syntax == "CSR":
        return reg(ops[0]), reg(ops[2]), 0, csr(ops[1], ev)
    if syntax == "CSRI":
        return reg(ops[0]), check(ev(ops[2]), 0, 31), 0, csr(ops[1], ev)
    if syntax == "FENCE":
        return 0, 0, 0, fence_set(ops[0]) << 4 | fence_set(ops[1])
    return 0, 0, 0, f7                                                   # SYS


def encode(mn: str, f: Fields) -> int:
    """真指令 → 32 位机器码。"""
    syntax, opcode, f3, f7 = OPCODES[mn]
    rd, rs1, rs2, imm = f
    if syntax in ("R", "LR", "AMO"):
        return enc_r(opcode, rd, f3, rs1, rs2, f7)
    if syntax == "S":
        return enc_s(opcode, f3, rs1, rs2, imm)
    if syntax == "B":
        return enc_b(opcode, f3, rs1, rs2, imm)
    if syntax == "U":
        return enc_u(opcode, rd, imm)
    if syntax == "J":
        return enc_j(opcode, rd, imm)
    return enc_i(opcode, rd, f3, rs1, f7 << 5 | imm if syntax == "SH" else imm)


def compressed(mn: str, f: Fields) -> int | None:
    """等价的 16 位写法；没有就返回 None。"""
    rd, rs1, rs2, imm = f
    imm = 0 if mn == "ebreak" else signed32(imm << 12) if mn == "lui" else imm
    return rv_rvc.compress(mn, rd, rs1, rs2, imm)


def encode_c(mn: str, ops: list[str], pc: int, ev: Eval) -> int:
    """c.addi 这类明写的压缩指令 → 16 位机器码。操作数的写法来自 rv_rvc 的表。"""
    row = rv_rvc.BY_NAME[mn]
    wanted = [w.strip() for w in row.operands.split(",")] if row.operands else []
    if mn == "c.nop" and not ops:
        ops = ["0"]
    if len(ops) != len(wanted):
        fail(f"{mn} 需要 {len(wanted)} 个操作数，这里有 {len(ops)} 个")
    got: dict[str, int] = {}
    imm = 0
    for want, op in zip(wanted, ops):
        if want.endswith(")"):                           # imm(rs1)、imm(sp)
            offset, base = mem(op)
            imm = ev(offset)
            want, op = want[4:-1], base
        if want == "imm":
            imm = ev(op)
        elif want == "hi20":
            imm = signed32(check(ev(op), 0, 0xFFFFF) << 12)
        elif want == "target":
            imm = pc_offset(ev(op), pc, 1 << 20, 2)
        elif want == "sp":
            if reg(op) != 2:
                fail(f"{mn} 的这个操作数只能是 sp，而不是 {op}")
        else:
            got[want] = reg(op)
            if want in row.fields and row.fields[want][1] == 3 and not 8 <= got[want] < 16:
                fail(f"{mn} 只能用 x8 – x15（s0 s1 a0 – a5），而不是 {op}")
    rd, rs1, rs2 = (int(r) if r.isdigit() else got[r] for r in row.regs)
    code = row.encode(rd, rs1, rs2, imm)
    if code is None:
        lo, hi, step = row.limits()
        if row.imm and not (lo <= imm <= hi and imm % step == 0
                            and (imm or mn not in rv_rvc.NONZERO_IMM)):
            scale = 4096 if mn == "c.lui" else 1
            fail(f"{mn} 的{'跳转偏移' if wanted[-1] == 'target' else '立即数'} {imm // scale} 不行：必须在 "
                 f"[{lo // scale}, {hi // scale}] 之间"
                 + (f"，是 {step} 的倍数" if step // scale > 1 else "")
                 + ("，不能是 0" if mn in rv_rvc.NONZERO_IMM else ""))
        fail(f"{mn} 不能用这些寄存器（{', '.join(ops)}）")
    return code


def insn_format(ops: list[str]) -> str:
    """.insn 后面写的是哪种格式；直接写机器码时返回空串。"""
    head = ops[0].split()[0].lower() if ops and ops[0] else fail(".insn 后面要写格式和字段，或者直接写机器码")
    head = {"sb": "b", "uj": "j"}.get(head, head)
    return head if head in ("r", "i", "s", "b", "u", "j") else ""


def encode_insn(ops: list[str], pc: int, ev: Eval, align: int) -> tuple[int, int]:
    """.insn：返回 (机器码, 字节数)。"""
    kind = insn_format(ops)
    if not kind:                                         # .insn 机器码，或 .insn 长度, 机器码
        code = ev(ops[-1])
        size = ev(ops[0]) if len(ops) == 2 else 4 if code & 3 == 3 else 2
        if len(ops) > 2 or size not in (2, 4) or (code & 3 == 3) != (size == 4):
            fail(".insn 的机器码：最低两位是 11 的占 4 字节，否则占 2 字节")
        return check(code, 0, (1 << 8 * size) - 1, "机器码"), size
    head, _, opcode_text = ops[0].partition(" ")
    f = [opcode_text.strip()] + ops[1:]
    need = {"r": 6, "i": 4, "s": 4, "b": 5, "u": 3, "j": 3}[kind]
    if len(f) != need and not (kind == "i" and len(f) == 5):
        fail(f".insn {head} 需要 {need} 个字段，这里有 {len(f)} 个")
    opcode = INSN_OPCODES[f[0]] if f[0] in INSN_OPCODES else check(ev(f[0]), 0, 127, "opcode")
    if opcode & 3 != 3:
        fail(f"opcode 0x{opcode:x} 的最低两位必须是 11")
    f3 = check(ev(f[1]), 0, 7, "funct3") if kind not in "uj" else 0
    if kind == "r":
        return enc_r(opcode, reg(f[3]), f3, reg(f[4]), reg(f[5]),
                     check(ev(f[2]), 0, 127, "funct7")), 4
    if kind == "i":
        offset, base = (f[4], f[3]) if len(f) == 5 else mem(f[3])
        return enc_i(opcode, reg(f[2]), f3, reg(base), check(ev(offset), -2048, 2047)), 4
    if kind == "s":
        offset, base = mem(f[3])
        return enc_s(opcode, f3, reg(base), reg(f[2]), check(ev(offset), -2048, 2047)), 4
    if kind == "b":
        return enc_b(opcode, f3, reg(f[2]), reg(f[3]), pc_offset(ev(f[4]), pc, 1 << 12, align)), 4
    if kind == "u":
        return enc_u(opcode, reg(f[1]), check(ev(f[2]), 0, 0xFFFFF)), 4
    return enc_j(opcode, reg(f[1]), pc_offset(ev(f[2]), pc, 1 << 20, align)), 4


def expand(op: str, args: list[str], pc: int, ev: Eval, align: int = 4) -> list:
    """把一条语句改写成真指令：[(助记符, 操作数), …]。"""
    hi = lo = 0
    if op == "li" and len(args) == 2:
        value = ev(args[1])
        if not -2**31 <= value < 2**32:
            fail(f"li 的值 {value} 超出 32 位范围")
        hi, lo = hi_lo(value)
        # 和 GNU as 保持一致：li x0 从不只生成一条 lui
        forms = (["addi {0}, x0, {lo}"] if hi == 0 else                  # 12 位放得下
                 ["lui {0}, {hi}"] if lo == 0 and reg(args[0]) else       # 低 12 位全是 0
                 ["lui {0}, {hi}", "addi {0}, {0}, {lo}"])
    elif (op, len(args)) in PSEUDO:
        forms = PSEUDO[op, len(args)]
        if op in PCREL:
            target = ev(args[-1])
            if op == "la" and reg(args[0]) == 0:
                fail("la 的目标寄存器不能是 x0（GNU as 同样拒绝）")
            if op != "la" and target % align:
                fail(f"跳转目标 0x{target & 0xFFFFFFFF:08x} 不是 {align} 字节对齐的")
            hi, lo = hi_lo(target - pc)
    elif op in OPCODES:
        return [(op, args)]
    elif op in PSEUDO_NAMES:
        fail(f"{op} 的操作数个数不对（这里有 {len(args)} 个）")
    else:
        fail(f"未知的指令 '{op}'{did_you_mean(op, [*OPCODES, *PSEUDO_NAMES, *rv_rvc.BY_NAME])}")
    result = []
    for form in forms:
        mn, _, rest = form.partition(" ")
        result.append((mn, [part.format(*args, hi=hi, lo=lo) for part in rest.split(", ")]))
    return result


# ================================================================== 四、表达式
TOKEN = re.compile(r"""\s*(?:
      (?P<local>\d+[bf])(?![\w.$])                       # 1b / 2f：数字局部标号
    | (?P<num>0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)(?![\w.$])
    | (?P<char>'(?:\\.|[^\\])'?)                         # 'a'（GNU as 也接受 'a）
    | (?P<reloc>%[A-Za-z_]\w*)                           # %hi / %lo
    | (?P<sym>[A-Za-z_.$][\w.$]*)                        # 符号；. 是当前地址
    | (?P<op><<|>>|[-+*/%&|^~()]))""", re.VERBOSE)
ESCAPES = {"n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, "'": 39, '"': 34}

def _div(a: int, b: int) -> int:                        # 向零取整，和 C 一样
    if b == 0:
        fail("除数为 0")
    return abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)

def _shift(b: int) -> int:
    return check(b, 0, 63, "移位位数")

BINARY = {      # GNU as 的优先级，不是 C 的：3 结合得最紧，+ 和 - 最松
    "*": (3, operator.mul), "/": (3, _div), "%": (3, lambda a, b: a - _div(a, b) * b),
    "<<": (3, lambda a, b: a << _shift(b)), ">>": (3, lambda a, b: a >> _shift(b)),
    "|": (2, operator.or_), "&": (2, operator.and_), "^": (2, operator.xor),
    "+": (1, operator.add), "-": (1, operator.sub),
}


def evaluate(text: str, lookup: Eval) -> int:
    """算出一个表达式的值；lookup(名字) 给出符号的值。"""
    text, tokens, pos = text.strip(), [], 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            fail(f"无法解析的表达式 '{text}'")
        tokens.append((m.lastgroup, m.group(m.lastgroup)))
        pos = m.end()
    tokens.append(("end", ""))
    pos = 0

    def take(expected: str = "") -> tuple[str, str]:
        nonlocal pos
        kind, tok = tokens[pos]
        if expected and tok != expected:
            fail(f"表达式 '{text}' 中缺少 '{expected}'")
        pos += 1
        return kind, tok

    def primary() -> int:
        kind, tok = take()
        if kind == "op" and tok in ("-", "~", "+"):
            value = primary()
            return -value if tok == "-" else ~value if tok == "~" else value
        if tok == "(":
            value = binary(1)
            take(")")
            return value
        if kind == "reloc":                              # %hi(表达式) / %lo(表达式)
            if tok not in ("%hi", "%lo"):
                fail(f"不支持 {tok}，只支持 %hi 和 %lo")
            take("(")
            hi, lo = hi_lo(binary(1))
            take(")")
            return hi if tok == "%hi" else lo
        if kind == "num":
            if re.fullmatch(r"0\d+", tok):               # 0 开头表示八进制（GNU as）
                return int(tok, 8) if re.fullmatch(r"[0-7]+", tok) else fail(f"非法的八进制数 {tok}")
            return int(tok, 0)
        if kind == "char":
            if tok[1] != "\\":
                return ord(tok[1])
            return ESCAPES[tok[2]] if tok[2] in ESCAPES else fail(f"不支持的转义 \\{tok[2]}")
        if kind in ("sym", "local"):
            return lookup(tok)
        fail(f"表达式 '{text}' 不完整")

    def binary(min_prec: int) -> int:
        value = primary()
        while tokens[pos][0] == "op" and BINARY.get(tokens[pos][1], (0,))[0] >= min_prec:
            prec, func = BINARY[take()[1]]
            value = func(value, binary(prec + 1))
        return value

    value = binary(1)
    if tokens[pos][0] != "end":
        fail(f"无法解析的表达式 '{text}'")
    return value


# ================================================================== 五、源代码的一行
LABEL = re.compile(r"([A-Za-z_.$][\w.$]*|\d+)\s*:")
SYMBOL = re.compile(r"[A-Za-z_.$][\w.$]*")

def code_chars(text: str):
    """逐个给出字符串、字符常量之外的 (下标, 字符)。"""
    i = 0
    while i < len(text):
        if text[i] == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif text[i] == "'":
            i += 2 if text[i + 1:i + 2] == "\\" else 1      # 那个字符本身
            if text[i + 1:i + 2] == "'":                    # 右引号可以不写
                i += 1
        else:
            yield i, text[i]
        i += 1

def strip_comment(line: str) -> str:
    for i, c in code_chars(line):
        if c == "#" or line.startswith("//", i):
            return line[:i]
    return line

def split_operands(text: str) -> list[str]:
    """在括号和引号之外的逗号处切开。"""
    parts, depth, start = [], 0, 0
    for i, c in code_chars(text):
        depth += {"(": 1, ")": -1}.get(c, 0)
        if c == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    return parts + [text[start:].strip()] if text.strip() else []

def split_statement(line: str) -> tuple[str, list[str]]:
    op, rest = (line.split(None, 1) + [""])[:2]
    return op.lower(), split_operands(rest)

def parse_string(arg: str) -> bytes:
    m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', arg)
    if not m:
        fail(f"需要用双引号括起的字符串，而不是 {arg}")
    out = bytearray()
    for esc, ch in re.findall(r"\\([0-7]{1,3}|.)|([^\\])", m.group(1)):
        if ch:
            out += ch.encode("utf-8")
        elif esc[0] in "01234567":                  # 八进制，和 GNU as 一样：\0 \12 \377
            out.append(check(int(esc, 8), 0, 255, "八进制转义"))
        elif esc in ESCAPES:
            out.append(ESCAPES[esc])
        else:
            fail(f"不支持的转义 \\{esc}")
    return bytes(out)

def pack(value: int, size: int) -> bytes:
    if not -(1 << (8 * size - 1)) <= value < 1 << 8 * size:
        fail(f"数值 {value} 超出 {size} 字节的范围")
    return (value % (1 << 8 * size)).to_bytes(size, "little")

def code_fill(n: int) -> bytes:
    """.text 里的 n 个填充字节，和 GNU as 一样：先用 0x00 凑到偶数地址，再用一个 c.nop（0x0001）
    凑到 4 的倍数，其余是 nop（0x00000013）。"""
    return b"\0" * (n % 2) + b"\x01\x00" * (n % 4 // 2) + b"\x13\0\0\0" * (n // 4)

def align_up(value: int, alignment: int) -> int:
    return -(-value // alignment) * alignment


# ================================================================== 六、汇编器
DATA_SIZES = {".byte": 1, ".half": 2, ".short": 2, ".2byte": 2, ".word": 4, ".long": 4, ".4byte": 4,
              ".dword": 8, ".quad": 8, ".8byte": 8}
IGNORED = {".globl", ".global", ".type", ".size", ".file", ".ident", ".attribute"}
MAX_FILL = 1 << 24
MAX_ERRORS = 20


@dataclass
class Stmt:
    """占地方的一条语句，由第一遍扫描记下来。"""
    line: int
    source: str
    section: str                    # "text" 或 "data"
    kind: str                       # insn 指令、c 明写的压缩指令、raw .insn、data 数据、bytes 字符串、
    op: str                         # fill 填充、align 对齐、org
    args: list
    payload: bytes = b""            # bytes、fill 的内容
    number: int = 0                 # align、org 的参数
    offset: int = 0                 # 在段里的位置，layout() 填
    sizes: list = field(default_factory=list)       # 展开后每条指令占几个字节；其余语句只有一项
    rvc: bool = False               # 允许压缩

    @property
    def size(self) -> int:
        return sum(self.sizes)


@dataclass
class Image:
    base: int
    data: bytes
    symbols: dict
    listing: list = field(default_factory=list)     # (地址, 机器码, 源代码)
    short: set = field(default_factory=set)         # 16 位指令的地址

    @property
    def words(self) -> list[int]:
        return [int.from_bytes(self.data[i:i + 4], "little") for i in range(0, len(self.data), 4)]


class Assembler:
    """scan() 读完全文，得到一串语句；layout() 定下每条语句的地址（压缩指令让长度和地址互相依赖，
    要反复几次）；emit() 编码。"""

    def __init__(self, base: int, compress: bool, filename: str):
        if base % 4 or not 0 <= base < 2**32:
            fail(f"--base 0x{base:x} 必须是 4 的倍数，且在 32 位地址范围内")
        self.base, self.filename, self.section = base, filename, "text"
        self.stmts: dict[str, list[Stmt]] = {"text": [], "data": []}
        self.labels: dict = {}                  # 名字 → (段, 它后面那条语句的序号)
        self.locals: dict = {}                  # "1" → [(行号, 段, 序号)]
        self.consts: dict = {}                  # .equ / .set 的值
        self.deferred: list = []                # 用到标号地址的 .equ：(行号, 名字, 表达式, 段, 序号)
        self.rvc, self.saved_options = compress, []
        self.text_align = self.align = 2 if compress else 4     # align：指令该几字节对齐；出现压缩指令后变成 2
        self.errors: list[AsmError] = []

    # ---- 出错时记下来，接着看下一行，最后一起报告
    def guarded(self, line: int, action: Callable, *args) -> None:
        try:
            action(*args)
        except AsmError as e:
            e.filename, e.line = self.filename, e.line or line
            self.errors.append(e)
            if len(self.errors) >= MAX_ERRORS:
                self.report()

    def report(self) -> None:
        if self.errors:
            first, *first.others = self.errors
            raise first

    # ---- 第一遍
    def scan(self, text: str) -> None:
        for lineno, raw in enumerate(text.splitlines(), 1):
            self.guarded(lineno, self.scan_line, lineno, raw)
        self.report()

    def scan_line(self, lineno: int, raw: str) -> None:
        line, self.line, self.source = strip_comment(raw).strip(), lineno, raw.strip()
        while (m := LABEL.match(line)):
            here = (self.section, len(self.stmts[self.section]))
            if m.group(1).isdigit():
                self.locals.setdefault(m.group(1), []).append((lineno, *here))
            else:
                self.new_name(m.group(1))
                self.labels[m.group(1)] = here
            line = line[m.end():].strip()
        if not line:
            return
        op, args = split_statement(line)
        if op.startswith("."):
            self.directive(op, args)
        elif op in rv_rvc.BY_NAME:
            self.align = 2
            self.add("c", op, args, [2])
        elif op == "c.unimp" or op == "unimp" and self.rvc:              # 全 0 的 16 位：永远非法的指令
            self.align = 2
            self.add("raw", op, ["2", "0"], [2])
        else:       # 只有 li 的长度取决于一个值，这个值必须是已知的常量
            ev = (lambda e: self.const(e, "；装入地址请用 la")) if op == "li" else (lambda e: 0)
            parts = expand(op, args, 0, ev, 1)
            # 写明 rd 的：和 GNU as 一样不压缩
            keep = not self.rvc or op in ("jal", "jalr") and len(args) > 1
            sizes = [4 if keep or not self.may_compress(op, mn, ops) else 2 for mn, ops in parts]
            self.add("insn", op, args, sizes)

    def may_compress(self, op: str, mn: str, ops: list[str]) -> bool:
        """能不能压缩。跳转先当作能（距离等 layout() 再看）；立即数里有标号的不压缩，和 GNU as 一样。"""
        if op in PCREL or any("%hi" in o or "%lo" in o for o in ops):
            return False
        syntax = OPCODES[mn][0]
        try:
            f = parse(mn, ops[:-1] + ["0"] if syntax in "BJ" else ops, 0, self.const, 1)
        except AsmError:
            return False                        # 真有错误的话，编码时会报告
        return compressed(mn, f) is not None

    def add(self, kind: str, op: str, args: list, sizes: list, **more) -> None:
        self.stmts[self.section].append(
            Stmt(self.line, self.source, self.section, kind, op, args, sizes=sizes, rvc=self.rvc,
                 **more))

    def new_name(self, name: str) -> None:
        if name in self.labels or name in self.consts or name in {d[1] for d in self.deferred}:
            fail(f"符号 '{name}' 重复定义")

    def const(self, expr: str, hint: str = "") -> int:
        def lookup(name: str) -> int:
            if name not in self.consts:
                fail(f"此处需要常量，而 '{name}' 不是此前用 .equ 定义的常量{hint}")
            return self.consts[name]
        return evaluate(expr, lookup)

    def directive(self, op: str, args: list[str]) -> None:
        if op in (".text", ".data"):
            self.section = op[1:]
        elif op == ".section":
            self.section = "text" if args and args[0].startswith(".text") else "data"
        elif op == ".option":
            self.option(args)
        elif op in (".equ", ".set"):
            if len(args) != 2 or not SYMBOL.fullmatch(args[0]):
                fail(f"{op} 的格式是：{op} 名字, 表达式")
            self.new_name(args[0])
            try:
                self.consts[args[0]] = self.const(args[1])
            except AsmError:            # 用到了标号：等地址定下来再算
                self.deferred.append((self.line, *args, self.section,
                                      len(self.stmts[self.section])))
        elif op in DATA_SIZES:
            self.add("data", op, args, [DATA_SIZES[op] * len(args)])
        elif op in (".ascii", ".asciz", ".string"):
            end = b"" if op == ".ascii" else b"\0"
            payload = b"".join(parse_string(a) + end for a in args)
            self.add("bytes", op, args, [len(payload)], payload=payload)
        elif op == ".insn":
            size = 4 if insn_format(args) else encode_insn(args, 0, self.const, 1)[1]
            if size == 2:
                self.align = 2
            self.add("raw", op, args, [size])
        elif op in (".zero", ".space", ".org", ".align", ".balign"):
            if len(args) != 1:
                fail(f"{op} 只接受一个参数")
            n = self.const(args[0])
            if op in (".zero", ".space"):
                self.add("fill", op, args, [check(n, 0, MAX_FILL, f"{op} 的填充长度")], payload=bytes(n))
            elif op == ".org":
                self.add("org", op, args, [0], number=check(n, 0, MAX_FILL, ".org 的位置"))
            else:
                if op == ".align":
                    n = 1 << check(n, 0, 16, ".align 的指数")
                elif n <= 0 or n & (n - 1) or n > 1 << 16:
                    fail(f".balign 的参数 {n} 必须是 2 的幂（最大 65536）")
                self.add("align", op, args, [0], number=n)
        elif op not in IGNORED:
            known = [*DATA_SIZES, *IGNORED, ".text", ".data", ".section", ".asciz", ".align",
                     ".equ", ".zero"]
            fail(f"未知的汇编指示符 '{op}'" + did_you_mean(op, known))

    def option(self, args: list[str]) -> None:
        what = args[0].lower() if args else ""
        if what == "push":
            self.saved_options.append(self.rvc)
        elif what == "pop":
            if not self.saved_options:
                fail(".option pop 前面没有对应的 push")
            self.rvc = self.saved_options.pop()
        elif what in ("rvc", "norvc"):
            self.rvc = what == "rvc"
            self.align = 2 if self.rvc else self.align

    # ---- 地址
    def layout(self) -> None:
        """定下每条语句的地址。先假设能压缩的都压缩了；跳得太远的改回 4 字节，再来一遍，直到不再变化。
        只会变长、不会变短，所以一定会停。"""
        while True:
            end, widest = {}, {}
            for section, stmts in self.stmts.items():
                at, widest[section] = 0, self.text_align if section == "text" else 4
                for st in stmts:
                    if st.kind == "align":
                        st.sizes = [-at % st.number]
                        widest[section] = max(widest[section], st.number)
                    elif st.kind == "org":
                        if st.number < at:
                            raise AsmError(f".org 0x{st.number:x} 不能向回移动（当前偏移 0x{at:x}）",
                                           self.filename, st.line)
                        st.sizes = [st.number - at]
                    st.offset = at
                    at += st.size
                end[section] = at
            self.text_used, self.data_used = end["text"], end["data"]
            self.text_end = align_up(end["text"], widest["text"])
            self.start = {"text": self.base,
                          "data": align_up(self.base + self.text_end, widest["data"])}
            self.symbols = {n: self.address(*where) for n, where in self.labels.items()}
            self.symbols.update(self.consts)
            for line, name, expr, section, index in self.deferred:
                self.guarded(line, lambda: self.symbols.__setitem__(
                    name, evaluate(expr, self.lookup_at(line, self.address(section, index)))))
            self.report()
            if not any([self.grow(st) for st in self.stmts["text"] + self.stmts["data"]]):
                return

    def address(self, section: str, index: int) -> int:
        stmts = self.stmts[section]
        if index < len(stmts):
            return self.start[section] + stmts[index].offset
        return self.start[section] + (stmts[-1].offset + stmts[-1].size if stmts else 0)

    def grow(self, st: Stmt) -> bool:
        """压缩了的分支和跳转，目标太远就改回 4 字节。改了返回 True。"""
        if st.kind != "insn" or 2 not in st.sizes:
            return False
        pc = self.start[st.section] + st.offset
        ev = self.evaluator(st, pc)
        try:
            [(mn, ops)] = expand(st.op, st.args, pc, ev, 2) if len(st.sizes) == 1 else [("", [])]
            if not mn or OPCODES[mn][0] not in "BJ":
                return False
            if compressed(mn, parse(mn, ops, pc, ev, 2)) is not None:
                return False
        except AsmError:
            pass                                # 目标不对：编码时会报告
        st.sizes = [4]
        return True

    def evaluator(self, st: Stmt, addr: int) -> Eval:
        lookup = self.lookup_at(st.line, addr)
        return lambda expr: evaluate(expr, lookup)

    def lookup_at(self, line: int, addr: int) -> Eval:
        """给第 line 行、地址 addr 处的语句查符号。"""
        def lookup(name: str) -> int:
            if name == ".":
                return addr
            if name[0].isdigit():               # 1b：在它前面（含本行）最近的 1；1f：在它后面最近的
                back = name[-1] == "b"
                hits = [(s, i) for n, s, i in self.locals.get(name[:-1], []) if (n <= line) == back]
                if not hits:
                    fail(f"找不到局部标号 {name}")
                return self.address(*(hits[-1] if back else hits[0]))
            if name not in self.symbols:
                fail(f"未定义的符号 '{name}'{did_you_mean(name, self.symbols)}")
            return self.symbols[name]
        return lookup

    # ---- 第二遍：编码
    def emit(self) -> Image:
        end = self.start["data"] + self.data_used if self.data_used else self.base + self.text_end
        if end > 2**32:
            fail("映像超出 32 位地址空间")
        self.image = bytearray(align_up(end - self.base, 4))
        self.image[self.text_used:self.text_end] = code_fill(self.text_end - self.text_used)
        self.listing: list = []
        self.short: set = set()
        for st in sorted(self.stmts["text"] + self.stmts["data"], key=lambda st: st.line):
            self.guarded(st.line, self.emit_one, st)
        self.report()
        symbols = dict(sorted(self.symbols.items(), key=lambda kv: (kv[1], kv[0])))
        return Image(self.base, bytes(self.image), symbols, self.listing, self.short)

    def emit_one(self, st: Stmt) -> None:
        addr = self.start[st.section] + st.offset
        ev = self.evaluator(st, addr)
        codes: list[tuple[int, int, str]] = []                       # (机器码, 字节数, 展开后的写法)
        if st.kind in ("insn", "c", "raw"):
            if addr % self.align:
                fail(f"指令地址 0x{addr:08x} 不是 {self.align} 字节对齐的（数据后面要加 .align 2）")
            if st.kind == "c":
                codes = [(encode_c(st.op, st.args, addr, ev), 2, st.source)]
            elif st.kind == "raw":
                codes = [(*encode_insn(st.args, addr, ev, self.align), st.source)]
            else:
                pc = addr
                for (mn, ops), size in zip(expand(st.op, st.args, addr, ev, self.align), st.sizes):
                    f = parse(mn, ops, pc, ev, self.align)
                    codes.append((compressed(mn, f) if size == 2 else encode(mn, f), size,
                                  f"{mn} {', '.join(ops)}"))
                    pc += size
            payload = b"".join(code.to_bytes(size, "little") for code, size, _ in codes)
        elif st.kind == "data":
            payload = b"".join(pack(ev(a), DATA_SIZES[st.op]) for a in st.args)
        elif st.kind == "align" and st.section == "text":
            payload = code_fill(st.size)
        else:
            payload = st.payload or bytes(st.size)
        assert len(payload) == st.size, (st, len(payload))
        self.image[addr - self.base:addr - self.base + st.size] = payload

        self.short |= {addr + sum(size for _, size, _ in codes[:k]) for k,
                       c in enumerate(codes) if c[1] == 2}
        if not codes:                                                # 数据：每行最多 4 字节；填充只列一行
            step = max(len(payload), 1) if st.kind in ("fill", "align", "org") else 4
            codes = [(int.from_bytes(payload[k:k + 4], "little"), step, "")
                     for k in range(0, len(payload), step)]
        for k, (code, size, text) in enumerate(codes):
            self.listing.append((addr, code, st.source if k == 0 else text))
            addr += size


# ================================================================== 七、模块接口与命令行
def assemble(text: str, base: int = 0, filename: str = "<string>", compress: bool = False) -> Image:
    """把一段源代码汇编成从 base 开始的映像。"""
    try:
        asm = Assembler(base, compress, filename)
        asm.scan(text)
        asm.layout()
        return asm.emit()
    except AsmError as e:
        e.filename = filename
        raise


def encode_one(line: str, pc: int = 0, symbols: dict | None = None) -> int:
    """编码一条指令（真指令，或者只变成一条的伪指令），它在地址 pc 处。"""
    symbols = symbols or {}

    def lookup(name: str) -> int:
        if name != "." and name not in symbols:
            fail(f"未定义的符号 '{name}'")
        return pc if name == "." else symbols[name]

    def ev(expr: str) -> int:
        return evaluate(expr, lookup)

    try:
        text = strip_comment(line).strip()
        op, args = split_statement(text) if text else fail("没有指令")
        if op in rv_rvc.BY_NAME:
            return encode_c(op, args, pc, ev)
        if op == ".insn":
            return encode_insn(args, pc, ev, 2)[0]
        insns = expand(op, args, pc, ev, 2)
        if len(insns) != 1:
            fail(f"这条语句展开为 {len(insns)} 条指令，encode_one 只编码一条")
        return encode(insns[0][0], parse(*insns[0], pc, ev, 2))
    except AsmError as e:
        e.line = e.line or 1
        raise


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="教学用 RV32 汇编器；完整说明见本文件开头")
    p.add_argument("source", help="汇编源文件")
    p.add_argument("-o", "--output", help="输出文件（默认：源文件名改为 .hex）")
    p.add_argument("--base", type=lambda s: int(s, 0), default=0, help="映像的起始地址，默认 0")
    p.add_argument("--compress", action="store_true", help="自动使用压缩指令")
    p.add_argument("--listing", action="store_true", help="打印 地址 / 机器码 / 源代码")
    p.add_argument("--symbols", metavar="文件", help="把符号表写成 JSON")
    p.add_argument("--bytes", action="store_true", help="每行一个字节，而不是一个字")
    a = p.parse_args(argv)
    try:
        with open(a.source, encoding="utf-8") as f:
            img = assemble(f.read(), a.base, a.source, a.compress)
    except (AsmError, OSError) as e:
        print(e if isinstance(e, AsmError) else f"{a.source}: {e.strerror}", file=sys.stderr)
        return 1
    items = [f"{b:02x}" for b in img.data] if a.bytes else [f"{w:08x}" for w in img.words]
    with open(a.output or os.path.splitext(a.source)[0] + ".hex", "w") as f:
        f.write("".join(item + "\n" for item in items))
    if a.symbols:
        with open(a.symbols, "w") as f:
            json.dump(img.symbols, f, indent=2)
    for addr, code, source in img.listing if a.listing else []:
        print(f"{addr:08x}  {f'    {code:04x}' if addr in img.short else f'{code:08x}'}  {source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
