"""第 3 步：条件分支和跳转。检查：make ex-step3"""
from step2 import *


def taken(funct3, a, b):
    """六种比较，返回这条分支跳不跳（True 或 False）。a、b 是 0 到 2^32 - 1 的数。
    funct3：0 beq，1 bne，4 blt，5 bge，6 bltu，7 bgeu。"""
    todo("taken")


def op_branch(cpu, insn):
    """beq a0, a1, 目标：成立就把 cpu.next_pc 改成 pc + 立即数，不成立什么都不做。"""
    todo("op_branch")


def op_jal(cpu, insn):
    """jal ra, 目标：返回地址（pc + 4）写进 rd，跳到 pc + 立即数。"""
    todo("op_jal")


def op_jalr(cpu, insn):
    """jalr ra, 8(a0)：跳到 rs1 + 立即数，并把目标的最低位清零；返回地址写进 rd。
    小心：rd 和 rs1 可能是同一个寄存器，先做哪一件？"""
    todo("op_jalr")


EXEC[BRANCH] = op_branch
EXEC[JAL] = op_jal
EXEC[JALR] = op_jalr
