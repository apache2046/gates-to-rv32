"""里程碑 1 的参考答案：Zbb 的 18 条指令在汇编器和模拟器里的样子。"""
OP, OP_IMM = 0b0110011, 0b0010011          # 两个 opcode：寄存器运算、常数运算


def s32(x: int) -> int:
    """把 0 – 2^32-1 的数看成有符号数。"""
    return x - (1 << 32) if x >> 31 else x


def sext(x: int, n: int) -> int:
    """只留低 n 位，把其中最高的一位当符号。"""
    x &= (1 << n) - 1
    return x - (1 << n) if x >> (n - 1) else x


def ror(x: int, n: int) -> int:
    n &= 31
    return x >> n | x << (32 - n)          # 多出来的高位会被扔掉


def ctz(x: int) -> int:
    return (x & -x).bit_length() - 1 if x else 32


def orc_b(x: int) -> int:
    return sum(0xFF << k for k in (0, 8, 16, 24) if x >> k & 0xFF)


def rev8(x: int) -> int:
    return int.from_bytes(x.to_bytes(4, "little"), "big")


ZBB = {
    # 名字:   (写法, opcode, funct3, funct7,   rs2,  做什么)
    "andn":   ("R",  OP,     0b111, 0b0100000, None, lambda a, b: a & ~b),
    "orn":    ("R",  OP,     0b110, 0b0100000, None, lambda a, b: a | ~b),
    "xnor":   ("R",  OP,     0b100, 0b0100000, None, lambda a, b: ~(a ^ b)),
    "clz":    ("R1", OP_IMM, 0b001, 0b0110000, 0,    lambda a, b: 32 - a.bit_length()),
    "ctz":    ("R1", OP_IMM, 0b001, 0b0110000, 1,    lambda a, b: ctz(a)),
    "cpop":   ("R1", OP_IMM, 0b001, 0b0110000, 2,    lambda a, b: bin(a).count("1")),
    "min":    ("R",  OP,     0b100, 0b0000101, None, lambda a, b: min(a, b, key=s32)),
    "minu":   ("R",  OP,     0b101, 0b0000101, None, lambda a, b: min(a, b)),
    "max":    ("R",  OP,     0b110, 0b0000101, None, lambda a, b: max(a, b, key=s32)),
    "maxu":   ("R",  OP,     0b111, 0b0000101, None, lambda a, b: max(a, b)),
    "sext.b": ("R1", OP_IMM, 0b001, 0b0110000, 4,    lambda a, b: sext(a, 8)),
    "sext.h": ("R1", OP_IMM, 0b001, 0b0110000, 5,    lambda a, b: sext(a, 16)),
    "zext.h": ("R1", OP,     0b100, 0b0000100, 0,    lambda a, b: a & 0xFFFF),
    "rol":    ("R",  OP,     0b001, 0b0110000, None, lambda a, b: ror(a, -b)),
    "ror":    ("R",  OP,     0b101, 0b0110000, None, lambda a, b: ror(a, b)),
    "rori":   ("SH", OP_IMM, 0b101, 0b0110000, None, lambda a, b: ror(a, b)),
    "orc.b":  ("R1", OP_IMM, 0b101, 0b0010100, 7,    lambda a, b: orc_b(a)),
    "rev8":   ("R1", OP_IMM, 0b101, 0b0110100, 24,   lambda a, b: rev8(a)),
}
