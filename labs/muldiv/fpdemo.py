"""浮点数的几个脾气，用单精度（fp32）演示。Python 的 float 是 64 位的，每一步都用 struct 换成 32 位再继续。

    python3 fpdemo.py
"""
import struct
from decimal import Decimal


def f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def bits(x: float) -> str:
    n = struct.unpack("<I", struct.pack("<f", x))[0]
    return f"{n >> 31:b} {n >> 23 & 255:08b} {n & 0x7FFFFF:023b}"


print("  0.1 存进去是", bits(0.1))
print("  读出来是    ", Decimal(f32(0.1)))
print()
big = f32(16777216.0)                               # 2 的 24 次方
print("  16777216 + 1 =", f"{f32(big + f32(1.0)):.0f}")
print("  16777216 + 2 =", f"{f32(big + f32(2.0)):.0f}")
print()
a, b, c = f32(1e8), f32(-1e8), f32(1.0)
print("  (1e8 − 1e8) + 1 =", f"{f32(f32(a + b) + c):.0f}")
print("  1e8 + (−1e8 + 1) =", f"{f32(a + f32(b + c)):.0f}")
print()
nan = f32(float("inf")) - f32(float("inf"))
print("  ∞ − ∞ = ", nan, "，它等于自己吗：", nan == nan, sep="")
