"""挑战：给模拟器加上 M 扩展，也就是乘除法。检查：make ex-mext"""
from step6 import *


def muldiv(funct3, a, b):
    """八种运算。a、b 是 0 到 2^32 - 1 的数。结果不用截断，set_reg 会做。
      0  mul     乘积的低 32 位
      1  mulh    高 32 位，两个都当有符号数
      2  mulhsu  高 32 位，a 有符号，b 无符号
      3  mulhu   高 32 位，两个都当无符号数
      4  div     有符号除，向 0 取整：-7 除以 2 得 -3。除以 0 得 -1
      5  divu    无符号除。除以 0 得 2^32 - 1
      6  rem     有符号余数，符号跟着被除数：-7 除以 2 余 -1。除以 0 得 a
      7  remu    无符号余数。除以 0 得 a
    小心：Python 的 // 和 % 是向下取整，-7 // 2 得 -4，-7 % 2 得 1，和 RISC-V 的规定不一样。"""
    todo("muldiv")


def legal_m(insn):
    """RV32IM 认得的指令：RV32I 的全部，再加上 OP_REG 里 funct7 = 0000001 的八条。"""
    todo("legal_m")


def op_reg_m(cpu, insn):
    """OP_REG 现在有两种：funct7 = 0000001 是乘除法，其余还交给原来的 op_reg。"""
    todo("op_reg_m")


EXEC[OP_REG] = op_reg_m         # 换掉第 2 步登记的那个
