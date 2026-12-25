"""第 1 步：取指和译码。检查：make ex-step1

凡是 todo(…) 的地方都等着你写：把那一行换成自己的代码。bits 和 imm_i 已经写好，其余的照着它们写。
"""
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
    """取出四个字段，次序是 rd、funct3、rs1、rs2。它们在机器码里的位置永远不变。
    用 bits 取四次，写成  return 第一个, 第二个, 第三个, 第四个"""
    todo("fields")


def sign_extend(value, width):
    """把 width 位的 value 当成补码，返回它代表的整数。sign_extend(0xFF8, 12) = -8
    最高位（第 width - 1 位）是 1，就减去 2 的 width 次方；是 0 就原样返回。"""
    todo("sign_extend")


def imm_i(insn):
    """I 型：12 位都在第 31 – 20 位。"""
    return sign_extend(bits(insn, 31, 20), 12)


def imm_s(insn):
    """S 型：高 7 位在第 31 – 25 位，低 5 位在第 11 – 7 位。
    两段用 << 挪到自己的位置，再用 | 合起来，最后做符号扩展。"""
    todo("imm_s")


def imm_b(insn):
    """B 型：[12] 在第 31 位，[11] 在第 7 位，[10:5] 在第 30 – 25 位，[4:1] 在第 11 – 8 位，最低位是 0。
    一共 13 位。"""
    todo("imm_b")


def imm_u(insn):
    """U 型：高 20 位原样留在第 31 – 12 位，低 12 位是 0。返回 0 到 2^32 - 1 的数。"""
    todo("imm_u")


def imm_j(insn):
    """J 型：[20] 在第 31 位，[10:1] 在第 30 – 21 位，[11] 在第 20 位，[19:12] 在第 19 – 12 位，最低位是 0。
    一共 21 位。"""
    todo("imm_j")


def fetch(cpu):
    """取出 cpu.pc 处的 4 个字节，拼成一个 32 位的数：最低的地址放最低的字节。
    pc 不是 4 的倍数，或者跑出了存储器，就 raise SimError(说明)。
    cpu.ram[地址] 是一个字节；存储器一共有 len(cpu.ram) 个字节。"""
    todo("fetch")


def step(cpu):
    """执行一条指令：
      1. 用 fetch 取出机器码，用 bits 取出操作码；
      2. 操作码不在 EXEC 里，就 raise SimError(说明)；
      3. 先把 cpu.next_pc 设成 pc + 4（跳转指令会改它）；
      4. 调用 EXEC[操作码](cpu, insn)；
      5. 把 cpu.next_pc 截成 32 位，放进 cpu.pc。"""
    todo("step")
