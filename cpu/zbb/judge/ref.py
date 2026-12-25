"""裁判用的 Zbb：编码和语义。做项目的时候先别看，这里就是第一个里程碑的答案。

语义照手册第一卷 29.1 节的伪代码一位一位地写，故意不用任何捷径：慢，但是好核对。
它和参考答案 sol/isa.py 是两种写法，互相对过；又在模拟器上跑过官方的 18 个 Zbb 测试。
"""
OP, OP_IMM = 0b0110011, 0b0010011


def bit(x: int, i: int) -> int:
    return x >> i & 1


def build(f) -> int:
    """第 i 位是 f(i) 的 32 位数。"""
    return sum(f(i) << i for i in range(32))


def signed(x: int) -> int:
    return sum(bit(x, i) << i for i in range(31)) - (bit(x, 31) << 31)


def highest(x: int) -> int:
    """最高的一个 1 在第几位；没有就是 -1（手册里的 HighestSetBit）。"""
    for i in range(31, -1, -1):
        if bit(x, i):
            return i
    return -1


def lowest(x: int) -> int:
    """最低的一个 1 在第几位；没有就是 32（手册里的 LowestSetBit）。"""
    for i in range(32):
        if bit(x, i):
            return i
    return 32


def byte(x: int, k: int) -> int:
    return x >> 8 * k & 0xFF


ZBB = {
    # 名字: (写法, opcode, funct3, funct7, rs2 那一格, 做什么)
    "andn": ("R", OP, 7, 0b0100000, None, lambda a, b: build(lambda i: bit(a, i) & (1 - bit(b, i)))),
    "orn": ("R", OP, 6, 0b0100000, None, lambda a, b: build(lambda i: bit(a, i) | (1 - bit(b, i)))),
    "xnor": ("R", OP, 4, 0b0100000, None, lambda a, b: build(lambda i: int(bit(a, i) == bit(b, i)))),
    "clz": ("R1", OP_IMM, 1, 0b0110000, 0, lambda a, b: 31 - highest(a)),
    "ctz": ("R1", OP_IMM, 1, 0b0110000, 1, lambda a, b: lowest(a)),
    "cpop": ("R1", OP_IMM, 1, 0b0110000, 2, lambda a, b: sum(bit(a, i) for i in range(32))),
    "min": ("R", OP, 4, 0b0000101, None, lambda a, b: a if signed(a) < signed(b) else b),
    "minu": ("R", OP, 5, 0b0000101, None, lambda a, b: a if a < b else b),
    "max": ("R", OP, 6, 0b0000101, None, lambda a, b: b if signed(a) < signed(b) else a),
    "maxu": ("R", OP, 7, 0b0000101, None, lambda a, b: b if a < b else a),
    "sext.b": ("R1", OP_IMM, 1, 0b0110000, 4, lambda a, b: build(lambda i: bit(a, min(i, 7)))),
    "sext.h": ("R1", OP_IMM, 1, 0b0110000, 5, lambda a, b: build(lambda i: bit(a, min(i, 15)))),
    "zext.h": ("R1", OP, 4, 0b0000100, 0, lambda a, b: build(lambda i: bit(a, i) if i < 16 else 0)),
    "rol": ("R", OP, 1, 0b0110000, None, lambda a, b: build(lambda i: bit(a, (i - (b & 31)) % 32))),
    "ror": ("R", OP, 5, 0b0110000, None, lambda a, b: build(lambda i: bit(a, (i + (b & 31)) % 32))),
    "rori": ("SH", OP_IMM, 5, 0b0110000, None, lambda a, b: build(lambda i: bit(a, (i + b) % 32))),
    "orc.b": ("R1", OP_IMM, 5, 0b0010100, 7, lambda a, b: sum((0xFF if byte(a, k) else 0) << 8 * k for k in range(4))),
    "rev8": ("R1", OP_IMM, 5, 0b0110100, 24, lambda a, b: sum(byte(a, 3 - k) << 8 * k for k in range(4))),
}
