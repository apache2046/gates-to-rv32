"""里程碑 1：告诉汇编器和模拟器，Zbb 的 18 条指令长什么样、做什么。

每条指令一行，六栏：
  写法     "R"   rd, rs1, rs2         三个寄存器
           "R1"  rd, rs1              只有一个源；机器码里本来放 rs2 的那 5 位是固定的数，填在第五栏
           "SH"  rd, rs1, 移位量       本来放 rs2 的那 5 位是移位量，第五栏填 None
  opcode   第  6 –  0 位              OP 或者 OP_IMM
  funct3   第 14 – 12 位
  funct7   第 31 – 25 位
  rs2      第 24 – 20 位              "R" 和 "SH" 由操作数决定，填 None
  做什么    lambda a, b: …            a 是 rs1 的值，b 是 rs2 的值（或移位量），都是 0 – 2^32-1 的整数；
                                      返回值只留低 32 位，所以负数可以直接返回，-1 就是 0xFFFFFFFF

编码和语义查手册：https://docs.riscv.org/reference/isa/v20260120/unpriv/b-st-ext.html 的 29.1.9 节，一条指令一小节。
注意 zext.h 和 rev8 在 RV32 和 RV64 上的编码不同，要看 RV32 的那一张图。
检查：make ex-isa
"""
OP, OP_IMM = 0b0110011, 0b0010011          # 两个 opcode：寄存器运算、常数运算


def s32(x: int) -> int:
    """把 0 – 2^32-1 的数看成有符号数。"""
    return x - (1 << 32) if x >> 31 else x


ZBB = {
    # 名字:   (写法, opcode, funct3, funct7,    rs2,  做什么)
    "andn":   ("R",  OP,     0b111, 0b0100000, None, lambda a, b: a & ~b),
    # TODO：其余 17 条
    #   orn  xnor             和 andn 是一家
    #   min  minu  max  maxu
    #   rol  ror  rori
    #   clz  ctz  cpop        只有一个源
    #   sext.b  sext.h  zext.h
    #   orc.b  rev8
}
