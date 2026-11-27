#!/usr/bin/env python3
"""rvasm —— 教学用的 RV32I 汇编器（表驱动，两遍扫描）。

用法：python3 tools/rvasm.py prog.s -o prog.hex [--base 0] [--listing]
                             [--symbols prog.sym.json] [--bytes]
  默认输出 $readmemh 文本：每行一个 32 位小端字（8 位小写十六进制），映像从 --base
  开始，末尾补零到 4 字节的整数倍；--bytes 改为每行一个字节。--listing 打印
  “地址  机器字  源代码”，--symbols 把符号表写成 JSON。出错时在 stderr 打印
  “文件:行号: 说明”，退出码为 1。
作为模块：assemble(text, base=0) 返回 Image（.data .words .symbols .listing）；
  encode_one("addi a0, a0, 1") 返回 0x00150513。

支持：RV32I 全部指令、Zicsr、mret、wfi、RV32M；寄存器 x0–x31 与 ABI 名；CSR 名或编号；
  伪指令 nop li la mv not neg seqz snez sltz sgtz beqz bnez blez bgez bltz bgtz bgt ble
  bgtu bleu j jal jr jalr ret call tail csrr csrw csrs csrc csrwi csrsi csrci（展开方式
  与 GNU as 相同）；标号、数字局部标号（1: 与 1b / 1f）、# 与 // 注释、%hi() / %lo()；
  汇编指示符 .text .data .section .word .half .byte .ascii .asciz .string .zero .space
  .align .balign .org .equ .set（.globl .global .option .type .size 接受后忽略）。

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
  * 指令地址和分支 / 跳转目标必须 4 字节对齐（课程里的 CPU 没有 C 扩展）。
  * 符号不能重复定义，.equ / .set 也不能重新赋值。
"""
from __future__ import annotations

import argparse
import json
import operator
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Callable, NoReturn

# ------------------------------------------------------------------ registers and CSRs
ABI_NAMES = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
             "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REGISTERS = {**{f"x{i}": i for i in range(32)}, **{n: i for i, n in enumerate(ABI_NAMES)}, "fp": 8}
CSRS = {
    "mstatus": 0x300, "misa": 0x301, "mie": 0x304, "mtvec": 0x305,
    "mscratch": 0x340, "mepc": 0x341, "mcause": 0x342, "mtval": 0x343, "mip": 0x344,
    "mcycle": 0xB00, "minstret": 0xB02, "mcycleh": 0xB80, "minstreth": 0xB82,
    "mvendorid": 0xF11, "marchid": 0xF12, "mimpid": 0xF13, "mhartid": 0xF14,
}

# ------------------------------------------------------------------ instruction table
# mnemonic: (syntax, opcode, funct3, funct7). The syntax is the operand form:
#   R     rd, rs1, rs2      I    rd, rs1, imm12     SH   rd, rs1, shamt (funct7 = imm[11:5])
#   L     rd, imm12(rs1)    S    rs2, imm12(rs1)    B    rs1, rs2, target
#   U     rd, imm20         J    rd, target         CSR  rd, csr, rs1
#   CSRI  rd, csr, uimm5    FENCE pred, succ        SYS  no operands (funct7 column = imm[11:0])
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
    "fence":  ("FENCE", 0b0001111, 0b000, 0),
    "ecall":  ("SYS",   0b1110011, 0b000, 0x000),
    "ebreak": ("SYS",   0b1110011, 0b000, 0x001),
    "mret":   ("SYS",   0b1110011, 0b000, 0x302),
    "wfi":    ("SYS",   0b1110011, 0b000, 0x105),
    "csrrw":  ("CSR",   0b1110011, 0b001, 0),
    "csrrs":  ("CSR",   0b1110011, 0b010, 0),
    "csrrc":  ("CSR",   0b1110011, 0b011, 0),
    "csrrwi": ("CSRI",  0b1110011, 0b101, 0),
    "csrrsi": ("CSRI",  0b1110011, 0b110, 0),
    "csrrci": ("CSRI",  0b1110011, 0b111, 0),
    "mul":    ("R",     0b0110011, 0b000, 0b0000001),
    "mulh":   ("R",     0b0110011, 0b001, 0b0000001),
    "mulhsu": ("R",     0b0110011, 0b010, 0b0000001),
    "mulhu":  ("R",     0b0110011, 0b011, 0b0000001),
    "div":    ("R",     0b0110011, 0b100, 0b0000001),
    "divu":   ("R",     0b0110011, 0b101, 0b0000001),
    "rem":    ("R",     0b0110011, 0b110, 0b0000001),
    "remu":   ("R",     0b0110011, 0b111, 0b0000001),
}
ARITY = {"R": 3, "I": 3, "SH": 3, "L": 2, "S": 2, "B": 3, "U": 2, "J": 2,
         "CSR": 3, "CSRI": 3, "FENCE": 2, "SYS": 0}

# (pseudo, operand count): the real instructions it becomes. {0} {1} {2} are its operands,
# {hi} {lo} the halves of a pc-relative offset. li has three shapes, see expand().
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
    ("csrr", 2):  ["csrrs {0}, {1}, x0"],     ("csrw", 2):  ["csrrw x0, {0}, {1}"],
    ("csrs", 2):  ["csrrs x0, {0}, {1}"],     ("csrc", 2):  ["csrrc x0, {0}, {1}"],
    ("csrwi", 2): ["csrrwi x0, {0}, {1}"],    ("csrsi", 2): ["csrrsi x0, {0}, {1}"],
    ("csrci", 2): ["csrrci x0, {0}, {1}"],
    ("la", 2):    ["auipc {0}, {hi}", "addi {0}, {0}, {lo}"],
    ("call", 1):  ["auipc ra, {hi}", "jalr ra, {lo}(ra)"],
    ("tail", 1):  ["auipc t1, {hi}", "jalr x0, {lo}(t1)"],
}
PSEUDO_NAMES = {name for name, _ in PSEUDO} | {"li"}
PCREL = {"la", "call", "tail"}


class AsmError(Exception):
    """An assembly error; str() gives 'file:line: message'."""

    def __init__(self, msg: str, filename: str = "<string>", line: int = 0):
        super().__init__(msg)
        self.msg, self.filename, self.line = msg, filename, line

    def __str__(self) -> str:
        return f"{self.filename}:{self.line}: {self.msg}" if self.line else f"{self.filename}: {self.msg}"


def fail(msg: str) -> NoReturn:
    raise AsmError(msg)


# ------------------------------------------------------------------ the six formats (ISA manual, Vol. I, ch. 2)
def bits(value: int, hi: int, lo: int) -> int:
    """value[hi:lo] as an unsigned number (negative values count as two's complement)."""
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

def enc_u(opcode: int, rd: int, imm20: int) -> int:     # imm20 as written in `lui rd, imm20`
    return bits(imm20, 19, 0) << 12 | rd << 7 | opcode

def enc_j(opcode: int, rd: int, imm: int) -> int:
    return (bits(imm, 20, 20) << 31 | bits(imm, 10, 1) << 21 | bits(imm, 11, 11) << 20
            | bits(imm, 19, 12) << 12 | rd << 7 | opcode)


# ------------------------------------------------------------------ operands
def check(value: int, lo: int, hi: int, what: str = "立即数") -> int:
    if not lo <= value <= hi:
        fail(f"{what} {value} 超出范围 [{lo}, {hi}]")
    return value

def reg(name: str) -> int:
    return REGISTERS[name] if name in REGISTERS else fail(f"无效的寄存器 '{name}'")

def mem(operand: str) -> tuple[str, str]:
    """'imm(reg)' -> ('imm', 'reg'); a missing imm means 0."""
    m = re.fullmatch(r"(.*)\(\s*([^()\s]+)\s*\)", operand)
    if not m:
        fail(f"需要 offset(寄存器) 形式的操作数，而不是 '{operand}'")
    return m.group(1).strip() or "0", m.group(2)

def csr(operand: str, ev: Callable[[str], int]) -> int:
    if operand in CSRS:
        return CSRS[operand]
    try:
        number = ev(operand)
    except AsmError:
        fail(f"未知的 CSR '{operand}'")
    return check(number, 0, 0xFFF, "CSR 编号")

def fence_set(operand: str) -> int:
    if not operand or not re.fullmatch(r"i?o?r?w?", operand):
        fail(f"fence 的操作数应是按 iorw 顺序的字母组合，而不是 '{operand}'")
    return sum(8 >> "iorw".index(c) for c in operand)

def pc_offset(target: int, pc: int, reach: int) -> int:
    """Offset from pc to a branch / jump target; reach is 4096 for B, 1 MiB for J."""
    if target % 4:
        fail(f"跳转目标 0x{target & 0xFFFFFFFF:08x} 不是 4 字节对齐的")
    offset = (target - pc + 2**31) % 2**32 - 2**31          # 32-bit wrap-around
    return check(offset, -reach, reach - 2, "跳转偏移")

def hi_lo(value: int) -> tuple[int, int]:
    """Split a 32-bit value into hi20, lo12 with (hi << 12) + lo == value and lo signed.
    The +0x800 rounding of hi makes up for lo being negative when bit 11 is set."""
    value &= 0xFFFFFFFF
    lo = ((value & 0xFFF) ^ 0x800) - 0x800
    return ((value - lo) >> 12) & 0xFFFFF, lo


def encode(mn: str, ops: list[str], pc: int, ev: Callable[[str], int]) -> int:
    """Encode one real instruction at address pc; ev evaluates an expression."""
    syntax, opcode, f3, f7 = OPCODES[mn]
    if len(ops) != ARITY[syntax]:
        fail(f"{mn} 需要 {ARITY[syntax]} 个操作数，这里有 {len(ops)} 个")
    if syntax == "R":
        return enc_r(opcode, reg(ops[0]), f3, reg(ops[1]), reg(ops[2]), f7)
    if syntax == "I":
        return enc_i(opcode, reg(ops[0]), f3, reg(ops[1]), check(ev(ops[2]), -2048, 2047))
    if syntax == "SH":
        shamt = check(ev(ops[2]), 0, 31, "移位量")
        return enc_i(opcode, reg(ops[0]), f3, reg(ops[1]), f7 << 5 | shamt)
    if syntax == "L":
        offset, base = mem(ops[1])
        return enc_i(opcode, reg(ops[0]), f3, reg(base), check(ev(offset), -2048, 2047))
    if syntax == "S":
        offset, base = mem(ops[1])
        return enc_s(opcode, f3, reg(base), reg(ops[0]), check(ev(offset), -2048, 2047))
    if syntax == "B":
        return enc_b(opcode, f3, reg(ops[0]), reg(ops[1]), pc_offset(ev(ops[2]), pc, 1 << 12))
    if syntax == "U":
        return enc_u(opcode, reg(ops[0]), check(ev(ops[1]), 0, 0xFFFFF))
    if syntax == "J":
        return enc_j(opcode, reg(ops[0]), pc_offset(ev(ops[1]), pc, 1 << 20))
    if syntax == "CSR":
        return enc_i(opcode, reg(ops[0]), f3, reg(ops[2]), csr(ops[1], ev))
    if syntax == "CSRI":
        return enc_i(opcode, reg(ops[0]), f3, check(ev(ops[2]), 0, 31), csr(ops[1], ev))
    if syntax == "FENCE":
        return enc_i(opcode, 0, f3, 0, fence_set(ops[0]) << 4 | fence_set(ops[1]))
    return enc_i(opcode, 0, f3, 0, f7)                                   # SYS


def expand(op: str, args: list[str], pc: int, ev: Callable[[str], int]) -> list:
    """Rewrite a statement into real instructions: [(mnemonic, operands), ...]."""
    hi = lo = 0
    if op == "li" and len(args) == 2:
        value = ev(args[1])
        if not -2**31 <= value < 2**32:
            fail(f"li 的值 {value} 超出 32 位范围")
        hi, lo = hi_lo(value)
        # GNU as quirk, kept for identical output: li x0 never ends in a bare lui
        forms = (["addi {0}, x0, {lo}"] if hi == 0 else                  # fits in 12 bits
                 ["lui {0}, {hi}"] if lo == 0 and reg(args[0]) else       # low 12 bits zero
                 ["lui {0}, {hi}", "addi {0}, {0}, {lo}"])
    elif (op, len(args)) in PSEUDO:
        forms = PSEUDO[op, len(args)]
        if op in PCREL:
            target = ev(args[-1])
            if op == "la" and reg(args[0]) == 0:
                fail("la 的目标寄存器不能是 x0（GNU as 同样拒绝）")
            if op != "la" and target % 4:
                fail(f"跳转目标 0x{target & 0xFFFFFFFF:08x} 不是 4 字节对齐的")
            hi, lo = hi_lo(target - pc)
    elif op in OPCODES:
        return [(op, args)]
    elif op in PSEUDO_NAMES:
        fail(f"{op} 的操作数个数不对（这里有 {len(args)} 个）")
    else:
        fail(f"未知的指令 '{op}'")
    result = []
    for form in forms:
        mn, _, rest = form.partition(" ")
        result.append((mn, [part.format(*args, hi=hi, lo=lo) for part in rest.split(", ")]))
    return result


# ------------------------------------------------------------------ expressions
TOKEN = re.compile(r"""\s*(?:
      (?P<local>\d+[bf])(?![\w.$])                       # 1b / 2f: numeric local label
    | (?P<num>0[xX][0-9a-fA-F]+|0[bB][01]+|\d+)(?![\w.$])
    | (?P<char>'(?:\\.|[^\\])'?)                         # 'a' (GNU as also accepts 'a)
    | (?P<reloc>%[A-Za-z_]\w*)                           # %hi / %lo
    | (?P<sym>[A-Za-z_.$][\w.$]*)                        # symbol; . is the current address
    | (?P<op><<|>>|[-+*/%&|^~()]))""", re.VERBOSE)
ESCAPES = {"n": 10, "t": 9, "r": 13, "0": 0, "\\": 92, "'": 39, '"': 34}

def _div(a: int, b: int) -> int:                        # truncates toward zero, as in C
    if b == 0:
        fail("除数为 0")
    return abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)

def _shift(b: int) -> int:
    return check(b, 0, 63, "移位位数")

BINARY = {      # GNU as precedence, not C's: 3 binds tightest, + and - loosest
    "*": (3, operator.mul), "/": (3, _div), "%": (3, lambda a, b: a - _div(a, b) * b),
    "<<": (3, lambda a, b: a << _shift(b)), ">>": (3, lambda a, b: a >> _shift(b)),
    "|": (2, operator.or_), "&": (2, operator.and_), "^": (2, operator.xor),
    "+": (1, operator.add), "-": (1, operator.sub),
}


def evaluate(text: str, lookup: Callable[[str], int]) -> int:
    """Evaluate an expression; lookup(name) gives the value of a symbol."""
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
        if kind == "reloc":                              # %hi(expr) / %lo(expr)
            if tok not in ("%hi", "%lo"):
                fail(f"不支持 {tok}，只支持 %hi 和 %lo")
            take("(")
            hi, lo = hi_lo(binary(1))
            take(")")
            return hi if tok == "%hi" else lo
        if kind == "num":
            if re.fullmatch(r"0\d+", tok):               # a leading 0 means octal (GNU as)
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


# ------------------------------------------------------------------ source lines
LABEL = re.compile(r"([A-Za-z_.$][\w.$]*|\d+)\s*:")
SYMBOL = re.compile(r"[A-Za-z_.$][\w.$]*")

def code_chars(text: str):
    """Yield (index, char) for every character outside string and character literals."""
    i = 0
    while i < len(text):
        if text[i] == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif text[i] == "'":
            i += 2 if text[i + 1:i + 2] == "\\" else 1      # the character itself
            if text[i + 1:i + 2] == "'":                    # optional closing quote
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
    """Split at the commas that are not inside parentheses or literals."""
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
        elif esc[0] in "01234567":                  # octal, as in GNU as: \0 \12 \377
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
    """n bytes of .text padding as GNU as emits it: 0x00 up to an even address,
    one c.nop (0x0001) up to a multiple of 4, then nops (0x00000013)."""
    return b"\0" * (n % 2) + b"\x01\x00" * (n % 4 // 2) + b"\x13\0\0\0" * (n // 4)

def align_up(value: int, alignment: int) -> int:
    return -(-value // alignment) * alignment


# ------------------------------------------------------------------ the assembler
DATA_SIZES = {".byte": 1, ".half": 2, ".word": 4}
IGNORED = {".globl", ".global", ".option", ".type", ".size"}
MAX_FILL = 1 << 24


@dataclass
class Stmt:
    """A statement that takes up space, recorded by pass 1."""
    line: int
    source: str
    section: str         # "text" or "data"
    offset: int          # offset inside the section
    size: int
    kind: str            # "insn", "data" (.word .half .byte), "bytes" (strings), "fill"
    op: str
    args: list
    payload: bytes = b""


@dataclass
class Image:
    base: int
    data: bytes
    symbols: dict
    listing: list = field(default_factory=list)     # (address, word, source text)

    @property
    def words(self) -> list[int]:
        return [int.from_bytes(self.data[i:i + 4], "little") for i in range(0, len(self.data), 4)]


class Assembler:
    """pass1() gives every statement a section offset, layout() fixes the addresses,
    pass2() encodes."""

    def __init__(self, base: int):
        if base % 4 or not 0 <= base < 2**32:
            fail(f"--base 0x{base:x} 必须是 4 的倍数，且在 32 位地址范围内")
        self.base, self.line, self.section = base, 0, "text"
        self.loc = {"text": 0, "data": 0}       # current offset in each section
        self.align = {"text": 4, "data": 4}     # largest alignment used in each section
        self.labels: dict = {}                  # name -> (section, offset)
        self.locals: dict = {}                  # "1" -> [(statement index, section, offset)]
        self.consts: dict = {}                  # .equ / .set values
        self.deferred: list = []                # .equ that need label addresses
        self.stmts: list[Stmt] = []

    def pass1(self, text: str) -> None:
        for lineno, raw in enumerate(text.splitlines(), 1):
            self.line, line = lineno, strip_comment(raw).strip()
            while (m := LABEL.match(line)):
                self.define_label(m.group(1))
                line = line[m.end():].strip()
            if not line:
                continue
            op, args = split_statement(line)
            if op.startswith("."):
                self.directive(op, args, raw.strip())
            else:       # only li's size depends on a value, which must be a known constant
                ev = (lambda e: self.const(e, "；装入地址请用 la")) if op == "li" else (lambda e: 0)
                self.emit("insn", 4 * len(expand(op, args, 0, ev)), op, args, raw.strip())

    def define_label(self, name: str) -> None:
        here = (self.section, self.loc[self.section])
        if name.isdigit():
            self.locals.setdefault(name, []).append((len(self.stmts), *here))
        else:
            self.new_name(name)
            self.labels[name] = here

    def new_name(self, name: str) -> None:
        if name in self.labels or name in self.consts or name in {d[1] for d in self.deferred}:
            fail(f"符号 '{name}' 重复定义")

    def const(self, expr: str, hint: str = "") -> int:
        def lookup(name: str) -> int:
            if name not in self.consts:
                fail(f"此处需要常量，而 '{name}' 不是此前用 .equ 定义的常量{hint}")
            return self.consts[name]
        return evaluate(expr, lookup)

    def emit(self, kind: str, size: int, op: str, args: list, source: str, payload=b"") -> None:
        sec = self.section
        self.stmts.append(Stmt(self.line, source, sec, self.loc[sec], size, kind, op, args, payload))
        self.loc[sec] += size

    def directive(self, op: str, args: list[str], source: str) -> None:
        sec, here = self.section, self.loc[self.section]
        if op in (".text", ".data"):
            self.section = op[1:]
        elif op == ".section":
            self.section = "text" if args and args[0].startswith(".text") else "data"
        elif op in (".equ", ".set"):
            if len(args) != 2 or not SYMBOL.fullmatch(args[0]):
                fail(f"{op} 的格式是：{op} 名字, 表达式")
            self.new_name(args[0])
            try:
                self.consts[args[0]] = self.const(args[1])
            except AsmError:            # refers to labels: evaluated after pass 1
                self.deferred.append((self.line, args[0], args[1], len(self.stmts), sec, here))
        elif op in DATA_SIZES:
            self.emit("data", DATA_SIZES[op] * len(args), op, args, source)
        elif op in (".ascii", ".asciz", ".string"):
            end = b"" if op == ".ascii" else b"\0"
            payload = b"".join(parse_string(a) + end for a in args)
            self.emit("bytes", len(payload), op, args, source, payload)
        elif op in (".zero", ".space", ".org", ".align", ".balign"):
            if len(args) != 1:
                fail(f"{op} 只接受一个参数")
            n = self.const(args[0])
            if op == ".org" and n < here:
                fail(f".org 0x{n:x} 不能向回移动（当前偏移 0x{here:x}）")
            if op == ".align":
                n = 1 << check(n, 0, 16, ".align 的指数")
            if op == ".balign" and (n <= 0 or n & (n - 1) or n > 1 << 16):
                fail(f".balign 的参数 {n} 必须是 2 的幂（最大 65536）")
            size = n - here if op == ".org" else n
            if op in (".align", ".balign"):
                self.align[sec] = max(self.align[sec], n)
                size = -here % n
            check(size, 0, MAX_FILL, f"{op} 的填充长度")
            code = sec == "text" and op in (".align", ".balign")
            self.emit("fill", size, op, args, source, code_fill(size) if code else bytes(size))
        elif op not in IGNORED:
            fail(f"未知的汇编指示符 '{op}'")

    def layout(self) -> None:
        self.text_end = align_up(self.loc["text"], self.align["text"])
        self.start = {"text": self.base,
                      "data": align_up(self.base + self.text_end, self.align["data"])}
        self.symbols = {n: self.start[s] + off for n, (s, off) in self.labels.items()}
        self.symbols.update(self.consts)
        self.local_addr = {k: [(i, self.start[s] + off) for i, s, off in v]
                           for k, v in self.locals.items()}
        for line, name, expr, index, sec, off in self.deferred:
            self.line = line
            self.symbols[name] = evaluate(expr, self.lookup_at(index, self.start[sec] + off))

    def lookup_at(self, index: int, addr: int) -> Callable[[str], int]:
        """Symbol lookup for statement number `index`, which sits at `addr`."""
        def lookup(name: str) -> int:
            if name == ".":
                return addr
            if name[0].isdigit():               # 1b: the last one at or before; 1f: the next
                back = name[-1] == "b"
                hits = [a for i, a in self.local_addr.get(name[:-1], []) if (i <= index) == back]
                if not hits:
                    fail(f"找不到局部标号 {name}")
                return hits[-1] if back else hits[0]
            if name not in self.symbols:
                fail(f"未定义的符号 '{name}'")
            return self.symbols[name]
        return lookup

    def pass2(self) -> Image:
        end = self.start["data"] + self.loc["data"] if self.loc["data"] else self.base + self.text_end
        if end > 2**32:
            fail("映像超出 32 位地址空间")
        image = bytearray(align_up(end - self.base, 4))
        image[self.loc["text"]:self.text_end] = code_fill(self.text_end - self.loc["text"])
        listing = []
        for index, st in enumerate(self.stmts):
            self.line, addr = st.line, self.start[st.section] + st.offset
            lookup = self.lookup_at(index, addr)
            ev = lambda expr: evaluate(expr, lookup)            # noqa: E731
            if st.kind == "insn":
                if addr % 4:
                    fail(f"指令地址 0x{addr:08x} 不是 4 字节对齐的（数据后面要加 .align 2）")
                rows = [(addr + 4 * k, encode(mn, ops, addr + 4 * k, ev), f"{mn} {', '.join(ops)}")
                        for k, (mn, ops) in enumerate(expand(st.op, st.args, addr, ev))]
                payload = b"".join(word.to_bytes(4, "little") for _, word, _ in rows)
            else:
                payload = st.payload
                if st.kind == "data":
                    payload = b"".join(pack(ev(a), DATA_SIZES[st.op]) for a in st.args)
                step = max(len(payload), 1) if st.kind == "fill" else 4     # a fill is one row
                rows = [(addr + k, int.from_bytes(payload[k:k + 4], "little"), "")
                        for k in range(0, len(payload), step)]
            listing += [(a, w, st.source if k == 0 else text) for k, (a, w, text) in enumerate(rows)]
            assert len(payload) == st.size, (st, len(payload))
            image[addr - self.base:addr - self.base + st.size] = payload
        symbols = dict(sorted(self.symbols.items(), key=lambda kv: (kv[1], kv[0])))
        return Image(self.base, bytes(image), symbols, listing)


# ------------------------------------------------------------------ API and command line
def assemble(text: str, base: int = 0, filename: str = "<string>") -> Image:
    """Assemble source text into a flat image that starts at `base`."""
    asm = None
    try:
        asm = Assembler(base)
        asm.pass1(text)
        asm.layout()
        return asm.pass2()
    except AsmError as e:
        e.filename, e.line = filename, e.line or (asm.line if asm else 0)
        raise


def encode_one(line: str, pc: int = 0, symbols: dict | None = None) -> int:
    """Encode one instruction (real, or a pseudo that becomes one word) at address pc."""
    symbols = symbols or {}

    def lookup(name: str) -> int:
        if name != "." and name not in symbols:
            fail(f"未定义的符号 '{name}'")
        return pc if name == "." else symbols[name]

    ev = lambda expr: evaluate(expr, lookup)                    # noqa: E731
    try:
        text = strip_comment(line).strip()
        insns = expand(*split_statement(text), pc, ev) if text else fail("没有指令")
        if len(insns) != 1:
            fail(f"这条语句展开为 {len(insns)} 条指令，encode_one 只编码一条")
        return encode(*insns[0], pc, ev)
    except AsmError as e:
        e.line = e.line or 1
        raise


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="教学用 RV32I 汇编器")
    p.add_argument("source", help="汇编源文件")
    p.add_argument("-o", "--output", help="输出文件（默认：源文件名改为 .hex）")
    p.add_argument("--base", type=lambda s: int(s, 0), default=0, help="映像的起始地址，默认 0")
    p.add_argument("--listing", action="store_true", help="打印 地址 / 机器字 / 源代码")
    p.add_argument("--symbols", metavar="FILE", help="把符号表写成 JSON")
    p.add_argument("--bytes", action="store_true", help="每行一个字节，而不是一个字")
    a = p.parse_args(argv)
    try:
        with open(a.source, encoding="utf-8") as f:
            img = assemble(f.read(), a.base, a.source)
    except (AsmError, OSError) as e:
        print(e if isinstance(e, AsmError) else f"{a.source}: {e.strerror}", file=sys.stderr)
        return 1
    items = [f"{b:02x}" for b in img.data] if a.bytes else [f"{w:08x}" for w in img.words]
    with open(a.output or os.path.splitext(a.source)[0] + ".hex", "w") as f:
        f.write("".join(item + "\n" for item in items))
    if a.symbols:
        with open(a.symbols, "w") as f:
            json.dump(img.symbols, f, indent=2)
    for addr, word, source in img.listing if a.listing else []:
        print(f"{addr:08x}  {word:08x}  {source}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
