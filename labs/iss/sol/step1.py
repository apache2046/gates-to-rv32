"""第 1 步：取指和译码。检查：make ex-step1"""
from helper import *

# 操作码：机器码的最低 7 位，说明这是哪一大类指令
LOAD, STORE, BRANCH = 0b0000011, 0b0100011, 0b1100011
OP_REG, OP_IMM, LUI, AUIPC = 0b0110011, 0b0010011, 0b0110111, 0b0010111
JAL, JALR, FENCE, SYSTEM = 0b1101111, 0b1100111, 0b0001111, 0b1110011

EXEC = {}                       # 操作码 → 执行这一类指令的函数。现在是空的，后面每一步往里添几个


def bits(word, hi, lo):
    """取出 word 的第 hi 位到第 lo 位。bits(0b1101_0110, 7, 4) = 0b1101"""
    return word >> lo & (1 << (hi - lo + 1)) - 1


def fields(insn):
    """取出四个字段，次序是 rd、funct3、rs1、rs2。它们在机器码里的位置永远不变。"""
    rd, rs1, rs2 = bits(insn, 11, 7), bits(insn, 19, 15), bits(insn, 24, 20)
    return rd, bits(insn, 14, 12), rs1, rs2


def sign_extend(value, width):
    """把 width 位的 value 当成补码，返回它代表的整数。sign_extend(0xFF8, 12) = -8"""
    if value >> (width - 1):            # 最高位是 1：负数
        return value - (1 << width)
    return value


def imm_i(insn):
    """I 型：12 位都在第 31 – 20 位。"""
    return sign_extend(bits(insn, 31, 20), 12)


def imm_s(insn):
    """S 型：高 7 位在第 31 – 25 位，低 5 位在第 11 – 7 位。"""
    return sign_extend(bits(insn, 31, 25) << 5 | bits(insn, 11, 7), 12)


def imm_b(insn):
    """B 型，13 位：高 7 位里是 [12|10:5]，rd 的位置上是 [4:1|11]，最低位是 0。"""
    return sign_extend(bits(insn, 31, 31) << 12 | bits(insn, 7, 7) << 11
                       | bits(insn, 30, 25) << 5 | bits(insn, 11, 8) << 1, 13)


def imm_u(insn):
    """U 型：高 20 位原样留在第 31 – 12 位，低 12 位是 0。返回 0 到 2^32 - 1 的数。"""
    return insn & 0xFFFF_F000


def imm_j(insn):
    """J 型，21 位：从第 31 位往下是 [20|10:1|11|19:12]，最低位是 0。"""
    return sign_extend(bits(insn, 31, 31) << 20 | bits(insn, 19, 12) << 12
                       | bits(insn, 20, 20) << 11 | bits(insn, 30, 21) << 1, 21)


def fetch(cpu):
    """取出 cpu.pc 处的 4 个字节，拼成一个 32 位的数：最低的地址放最低的字节。
    pc 不是 4 的倍数，或者跑出了存储器，就 raise SimError(说明)。"""
    if cpu.pc % 4 != 0 or cpu.pc + 4 > len(cpu.ram):
        raise SimError(f"pc = 0x{cpu.pc:08x}：这里取不到指令")
    b = cpu.ram[cpu.pc:cpu.pc + 4]
    return b[0] | b[1] << 8 | b[2] << 16 | b[3] << 24


def step(cpu):
    """执行一条指令：取指 → 看操作码 → 找到负责它的函数 → 执行 → 更新 pc。"""
    insn = fetch(cpu)
    opcode = bits(insn, 6, 0)
    if opcode not in EXEC:
        raise SimError(f"pc = 0x{cpu.pc:08x}：不认识的指令 0x{insn:08x}")
    cpu.next_pc = cpu.pc + 4
    EXEC[opcode](cpu, insn)
    cpu.pc = cpu.next_pc & MASK
