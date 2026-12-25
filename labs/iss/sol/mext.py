"""挑战：给模拟器加上 M 扩展，也就是乘除法。检查：make ex-mext"""
from step6 import *


def divide(a, b):
    """向 0 取整的除法，返回（商，余数）。先用绝对值除，再补符号。"""
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q, a - q * b


def muldiv(funct3, a, b):
    """八种运算。a、b 是 0 到 2^32 - 1 的数。结果不用截断，set_reg 会做。"""
    sa, sb = signed(a), signed(b)
    if funct3 == 0:
        return a * b                            # 低 32 位和符号没有关系
    if funct3 == 1:
        return sa * sb >> 32
    if funct3 == 2:
        return sa * b >> 32
    if funct3 == 3:
        return a * b >> 32
    if b == 0:                                  # 除以 0 不报错，规定了结果
        return MASK if funct3 in (4, 5) else a
    if funct3 == 4:
        return divide(sa, sb)[0]    # -2^31 ÷ -1 得 2^31，截断后正好是 0x80000000
    if funct3 == 5:
        return a // b
    if funct3 == 6:
        return divide(sa, sb)[1]
    return a % b


def legal_m(insn):
    """RV32IM 认得的指令：RV32I 的全部，再加上 OP_REG 里 funct7 = 0000001 的八条。"""
    return bits(insn, 6, 0) == OP_REG and bits(insn, 31, 25) == 1 or legal(insn)


def op_reg_m(cpu, insn):
    """OP_REG 现在有两种：funct7 = 0000001 是乘除法，其余还交给原来的 op_reg。"""
    if bits(insn, 31, 25) != 1:
        return op_reg(cpu, insn)
    rd, funct3, rs1, rs2 = fields(insn)
    set_reg(cpu, rd, muldiv(funct3, cpu.x[rs1], cpu.x[rs2]))


EXEC[OP_REG] = op_reg_m         # 换掉第 2 步登记的那个
