"""第 2 步：寄存器运算、常数运算、大常数。检查：make ex-step2"""
from step1 import *             # 上一步写的东西全部接过来用


def signed(value):
    """把 0 到 2^32 - 1 的数当成 32 位补码来看。"""
    return sign_extend(value, 32)


def set_reg(cpu, rd, value):
    """写寄存器：只留低 32 位（用 & MASK）；写 x0 没有任何效果。以后每条指令都通过它写寄存器。"""
    todo("set_reg")


def alu(funct3, alt, a, b):
    """十种运算。a、b 是 0 到 2^32 - 1 的数。结果不用截断，set_reg 会做。
      funct3   alt = 0                       alt = 1
        0      add                           sub
        1      sll   左移，移位量只看 b 的低 5 位
        2      slt   有符号比较，小于得 1，否则得 0
        3      sltu  无符号比较
        4      xor
        5      srl   右移，高位补 0          sra   右移，高位补符号位
        6      or
        7      and
    Python 的 >> 用在负数上，高位补的就是 1。"""
    todo("alu")


def op_reg(cpu, insn):
    """add a0, a1, a2 这一类：两个操作数都来自寄存器。第 30 位区分 add / sub、srl / sra。"""
    todo("op_reg")


def op_imm(cpu, insn):
    """addi a0, a1, 5 这一类：第二个操作数是立即数，先用 & MASK 变成 0 到 2^32 - 1 的数。
    想一想：第 30 位在 srai 里表示“算术右移”，在 addi 里它是什么？"""
    todo("op_imm")


def op_lui(cpu, insn):
    """lui a0, 0x12345：把高 20 位放进寄存器，低 12 位是 0。"""
    todo("op_lui")


def op_auipc(cpu, insn):
    """auipc a0, 0x12345：高 20 位加上这条指令自己的地址。"""
    todo("op_auipc")


EXEC[OP_REG] = op_reg           # 登记：step() 遇到这些操作码，就来调用这里的函数
EXEC[OP_IMM] = op_imm
EXEC[LUI] = op_lui
EXEC[AUIPC] = op_auipc
