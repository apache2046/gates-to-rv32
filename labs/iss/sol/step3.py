"""第 3 步：条件分支和跳转。检查：make ex-step3"""
from step2 import *


def taken(funct3, a, b):
    """六种比较，返回这条分支跳不跳。funct3：0 beq，1 bne，4 blt，5 bge，6 bltu，7 bgeu。"""
    if funct3 < 4:
        yes = a == b
    elif funct3 < 6:
        yes = signed(a) < signed(b)
    else:
        yes = a < b
    return not yes if funct3 & 1 else yes       # 最低位是 1 的，正好是前一种反过来


def op_branch(cpu, insn):
    """beq a0, a1, 目标：成立就把下一条的地址改成 pc + 立即数，不成立什么都不做。"""
    _, funct3, rs1, rs2 = fields(insn)
    if taken(funct3, cpu.x[rs1], cpu.x[rs2]):
        cpu.next_pc = cpu.pc + imm_b(insn)


def op_jal(cpu, insn):
    """jal ra, 目标：返回地址（pc + 4）写进 rd，跳到 pc + 立即数。"""
    set_reg(cpu, bits(insn, 11, 7), cpu.pc + 4)
    cpu.next_pc = cpu.pc + imm_j(insn)


def op_jalr(cpu, insn):
    """jalr ra, 8(a0)：跳到 rs1 + 立即数，并把目标的最低位清零；返回地址写进 rd。"""
    rd, _, rs1, _ = fields(insn)
    target = (cpu.x[rs1] + imm_i(insn)) & ~1    # 先算目标，再写 rd：两者可能是同一个寄存器
    set_reg(cpu, rd, cpu.pc + 4)
    cpu.next_pc = target


EXEC[BRANCH] = op_branch
EXEC[JAL] = op_jal
EXEC[JALR] = op_jalr
