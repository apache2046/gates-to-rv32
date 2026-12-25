"""给 fp16 的乘法和加法准备测试向量，标准答案由 Python 算。

    python3 fpvec.py mul 输出文件      特殊值两两配对，尾数的积“正好一半”的全部情况，再加十万组随机数
    python3 fpvec.py full 输出文件     特殊值，再加 1024 × 1024 种尾数组合各一次（一百多万组，仿真要半分钟）
    python3 fpvec.py add 输出文件      两个数同号，阶码差 0 – 13 都有

每行 12 个十六进制数字：a、b、应有的结果，各 4 个。
fp16 换成 Python 的 float（64 位浮点）没有误差；两个 fp16 的积和同号的和在 64 位里也是精确的。
换回 fp16 用 struct 的 'e' 格式，它按 IEEE 754 舍入：向最近的数，正好一半取偶数。
"""
import random
import struct
import sys

MIN_NORMAL = 2.0 ** -14


def value(h: int) -> float:
    return struct.unpack("<e", struct.pack("<H", h))[0]


def pack(x: float, sign: int) -> int:
    """x 是精确值。太大给无穷大，比最小的规格化数还小给 0。"""
    if abs(x) < MIN_NORMAL:
        return sign << 15
    try:
        return struct.unpack("<H", struct.pack("<e", x))[0]
    except OverflowError:
        return (sign << 15) | 0x7C00


def dress(rnd, mantissa: int) -> int:
    """给一个尾数配上随机的符号和阶码。"""
    return rnd.randrange(2) << 15 | rnd.randrange(1, 31) << 10 | mantissa


def is_tie(ma: int, mb: int) -> bool:
    """两个尾数的积，丢掉的部分是不是正好一半。"""
    p = (1024 + ma) * (1024 + mb)
    return p % 2048 == 1024 if p >= 1 << 21 else p % 1024 == 512


def mul_vectors(full: bool):
    rnd = random.Random(1)
    special = [0x0000, 0x8000, 0x3C00, 0xBC00, 0x7BFF, 0xFBFF, 0x0400, 0x8400, 0x3BFF, 0x3C01]
    yield from ((a, b) for a in special for b in special)
    pairs = ((ma, mb) for ma in range(1024) for mb in range(1024))
    yield from ((dress(rnd, ma), dress(rnd, mb)) for ma, mb in pairs if full or is_tie(ma, mb))
    if not full:
        yield from ((dress(rnd, rnd.randrange(1024)), dress(rnd, rnd.randrange(1024))) for _ in range(100000))


def add_vectors():
    rnd = random.Random(2)
    special = [0x0000, 0x3C00, 0x7BFF, 0x0400, 0x3BFF, 0x3C01, 0x7800, 0x1000]
    for a in special:
        for b in special:
            yield a, b
            yield a | 0x8000, b | 0x8000
    for _ in range(100000):
        s, ea = rnd.randrange(2) << 15, rnd.randrange(1, 31)
        eb = min(30, max(1, ea + rnd.randrange(-13, 14)))
        yield s | ea << 10 | rnd.randrange(1024), s | eb << 10 | rnd.randrange(1024)


kind, path = sys.argv[1], sys.argv[2]
rows = []
for a, b in (add_vectors() if kind == "add" else mul_vectors(kind == "full")):
    x, z = value(a), value(b)
    want = pack(x + z, a >> 15) if kind == "add" else pack(x * z, (a ^ b) >> 15)
    rows.append(f"{a:04x}{b:04x}{want:04x}")
with open(path, "w", encoding="ascii") as f:
    f.write(f"{len(rows):012x}\n" + "\n".join(rows) + "\n")        # 第一行是个数
