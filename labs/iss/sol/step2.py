"""第 2 步：寄存器运算、常数运算、大常数。检查：make ex-step2"""
from step1 import *             # 上一步写的东西全部接过来用


def signed(value):
    """把 0 到 2^32 - 1 的数当成 32 位补码来看。"""
    return sign_extend(value, 32)


def set_reg(cpu, rd, value):
    """写寄存器：只留低 32 位；写 x0 没有任何效果。以后每条指令都通过它写寄存器。"""
    if rd != 0:
        cpu.x[rd] = value & MASK


def alu(funct3, alt, a, b):
    """十种运算。a、b 是 0 到 2^32 - 1 的数。alt 是 1 时，add 换成 sub，srl 换成 sra。
    结果不用截断，set_reg 会做。"""
    if funct3 == 0:
        return a - b if alt else a + b
    if funct3 == 1:
        return a << (b & 31)                    # 移位量只看低 5 位
    if funct3 == 2:
        return int(signed(a) < signed(b))
    if funct3 == 3:
        return int(a < b)
    if funct3 == 4:
        return a ^ b
    if funct3 == 5:
        return signed(a) >> (b & 31) if alt else a >> (b & 31)  # 负数右移，高位补 1
    if funct3 == 6:
        return a | b
    return a & b


def op_reg(cpu, insn):
    """add a0, a1, a2 这一类：两个操作数都来自寄存器。第 30 位区分 add / sub、srl / sra。"""
    rd, funct3, rs1, rs2 = fields(insn)
    set_reg(cpu, rd, alu(funct3, bits(insn, 30, 30), cpu.x[rs1], cpu.x[rs2]))


def op_imm(cpu, insn):
    """addi a0, a1, 5 这一类：第二个操作数是立即数。"""
    rd, funct3, rs1, _ = fields(insn)
    alt = funct3 == 5 and bits(insn, 30, 30)    # 只有右移看第 30 位；addi 的那一位是立即数
    set_reg(cpu, rd, alu(funct3, alt, cpu.x[rs1], imm_i(insn) & MASK))


def op_lui(cpu, insn):
    """lui a0, 0x12345：把高 20 位放进寄存器，低 12 位是 0。"""
    set_reg(cpu, bits(insn, 11, 7), imm_u(insn))


def op_auipc(cpu, insn):
    """auipc a0, 0x12345：高 20 位加上这条指令自己的地址。"""
    set_reg(cpu, bits(insn, 11, 7), cpu.pc + imm_u(insn))


EXEC[OP_REG] = op_reg           # 登记：step() 遇到这些操作码，就来调用这里的函数
EXEC[OP_IMM] = op_imm
EXEC[LUI] = op_lui
EXEC[AUIPC] = op_auipc
