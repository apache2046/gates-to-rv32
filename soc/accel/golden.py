#!/usr/bin/env python3
"""矩阵加速器的标准答案：用普通的整数把同样的事做一遍，再给测试台出一份随机的考卷。

    python3 -B golden.py --n 8 --jobs 60 --seed 1                  随机的考卷：大小、位置、舍入、缓冲分几组，全都随机
    python3 -B golden.py --n 8 --one K=64,M=16,P=16,slots=2        只出一件指定的活。能指定的：K M P raw slots xslots shift zero max
                                                                   （max：权重和输入的绝对值不超过它，画图时用小一点的数）
考卷写进 -o 指定的文件，是一串十六进制的 32 位字，每行一个。先是内存最初的内容，然后一件活接一件活：
    开工前要改几个字，每处两个数：第几个字、新的值         把 X 和 W 放进内存
    X W OUT STRIDE K M P SLOTS SCALE CTRL 这十个寄存器的值，再加一个数：一共有几个乘加
    做完后应当变了几个字，每处两个数，格式同上             除了这些字，内存里别的地方都不许变
matmul 和 quant 两个函数就是加速器的定义，训练网络的 train.py 用的也是它们。
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

BASE = 0x8000_0000
WORDS = 16384                       # 测试台里的 RAM 有几个字
DEPTH = 512                         # 每条缓冲 RAM 有几个字


def s32(v: int) -> int:
    """只留低 32 位，当有符号数看：硬件的累加器就是这样绕回来的"""
    return (v + 2**31) % 2**32 - 2**31


def matmul(w: list[list[int]], bias: list[int], x: list[list[int]]) -> list[list[int]]:
    """sum[j][i] = bias[i] + Σ w[i][k] × x[j][k]"""
    return [[s32(b + sum(p * q for p, q in zip(row, xj))) for row, b in zip(w, bias)] for xj in x]


def quant(acc: int, mult: int, shift: int, zero: int) -> int:
    """acc × mult ÷ 2^shift，四舍五入，加零点，夹在 −128 … 127"""
    scaled = (acc * mult + (1 << (shift - 1))) >> shift          # Python 的 >> 向下取整，和硬件的算术右移一样
    return max(-128, min(127, scaled + zero))


class Memory:
    """一片内存：按字节写，按字读，记得住哪些字被写过"""

    def __init__(self, words: int, rng: random.Random):
        self.bytes = bytearray(rng.randbytes(4 * words))
        self.touched: set[int] = set()

    def put(self, addr: int, data: bytes) -> None:
        at = addr - BASE
        self.bytes[at:at + len(data)] = data
        self.touched.update(range(at // 4, (at + len(data) + 3) // 4))

    def word(self, i: int) -> int:
        return int.from_bytes(self.bytes[4 * i:4 * i + 4], "little")

    def changes(self) -> list[int]:
        """从上次问起，写过哪些字：[几个, 第几个字, 新的值, 第几个字, 新的值, …]"""
        out = [len(self.touched)]
        for i in sorted(self.touched):
            out += [i, self.word(i)]
        self.touched.clear()
        return out


def make_job(rng: random.Random, n: int, want: dict[str, int]) -> dict[str, int]:
    """一件活的设置：want 里给了的照给，没给的随机"""
    words = rng.choice([1, 2, rng.randint(1, 16), rng.randint(1, 60), rng.choice([127, 128, 255, 511])])
    job = {"K": 4 * words, "M": rng.choice([1, n, rng.randint(1, 5 * n)]), "P": rng.choice([1, n, rng.randint(1, 5 * n)]),
           "raw": rng.randint(0, 1), "mult": rng.randint(0x8000, 0xffff), "zero": rng.choice([-128, 0, rng.randint(-128, 127)]), "max": 128} | want
    w_fit, x_fit = min(255, DEPTH // (job["K"] // 4 + 1)), min(255, DEPTH // (job["K"] // 4))          # 缓冲最多当几组用
    size = int(job["K"] ** .5 * 5400)                                                                 # 和大约有多大：右移之后大致铺满 8 位，偶尔超出去
    unit = 4 * n if job["raw"] else n
    row = -(-job["M"] * (4 if job["raw"] else 1) // unit) * unit                                      # 一个输入的结果占几个字节，凑成 burst 的整数倍
    return {"slots": rng.choice([1, min(2, w_fit), w_fit, rng.randint(1, w_fit)]), "xslots": rng.choice([1, min(2, x_fit), x_fit, rng.randint(1, x_fit)]),
            "shift": max(1, min(47, 16 + size.bit_length() - rng.randint(5, 9))), "unit": unit,
            "stride": row + (0 if want else unit * rng.randint(0, 2))} | job


def place(rng: random.Random, job: dict[str, int]) -> dict[str, int] | None:
    """X、W、OUT 放在内存的哪里：谁先谁后、中间空多少都随机，按各自的要求对齐。放不下就返回 None"""
    size = {"x": job["P"] * job["K"], "w": job["M"] * (job["K"] + 4), "out": job["P"] * job["stride"]}
    align = {"x": 4, "w": 4, "out": job["unit"]}
    at, where = 0, {}
    for name in rng.sample(list(size), 3):
        at += rng.choice([0, 4, 64, 4 * rng.randint(0, 100)])
        at = -(-at // align[name]) * align[name]
        where[name] = BASE + at
        at += size[name]
    return where if at <= 4 * WORDS else None


def numbers(rng: random.Random, count: int, top: int) -> list[int]:
    """一行 int8。多数是随机的，少数整行都取边界值：最大的和、最小的和都要见过"""
    if rng.random() < .12:
        return [rng.choice([-128, 127])] * count if top == 128 else [top] * count
    return [rng.randint(-top, min(top, 127)) for _ in range(count)]


def write_job(rng: random.Random, mem: Memory, job: dict[str, int], where: dict[str, int]) -> list[int]:
    """考卷里的一件活"""
    k, top = job["K"], job["max"]
    x = [numbers(rng, k, top) for _ in range(job["P"])]
    w = [numbers(rng, k, top) for _ in range(job["M"])]
    big = 9 * top if top < 128 else 2**31 - 1 if rng.random() < .1 else 20000                         # 偏置多数不大，偶尔大到会绕回来
    bias = [rng.randint(-big, big) for _ in w]
    for j, row in enumerate(x):
        mem.put(where["x"] + j * k, bytes(v & 255 for v in row))
    for i, row in enumerate(w):
        mem.put(where["w"] + i * (k + 4), bias[i].to_bytes(4, "little", signed=True) + bytes(v & 255 for v in row))
    out = mem.changes()
    for j, row in enumerate(matmul(w, bias, x)):
        if job["raw"]:
            data = b"".join(v.to_bytes(4, "little", signed=True) for v in row)
        else:
            data = bytes(quant(v, job["mult"], job["shift"], job["zero"]) & 255 for v in row)
        mem.put(where["out"] + j * job["stride"], data)
    out += [where["x"], where["w"], where["out"], job["stride"], k, job["M"], job["P"], job["slots"] | job["xslots"] << 8,
            job["mult"] | job["shift"] << 16 | (job["zero"] & 255) << 24, 3 | job["raw"] << 2, k * job["M"] * job["P"]]
    return out + mem.changes()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--jobs", type=int, default=60)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--one", default="")
    ap.add_argument("-o", default="build/jobs.hex")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    want = {k: int(v, 0) for k, v in (t.split("=") for t in a.one.split(",") if t)}
    mem = Memory(WORDS, rng)
    out = [mem.word(i) for i in range(WORDS)]
    jobs = macs = 0
    while jobs < (1 if want else a.jobs):
        job = make_job(rng, a.n, want)
        where = place(rng, job)
        if where:
            out += write_job(rng, mem, job, where)
            jobs, macs = jobs + 1, macs + job["K"] * job["M"] * job["P"]
        elif want:
            sys.exit("这么大的一件活，测试台的 64 KiB 内存放不下")
    path = Path(a.o)
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(f"{v & 0xffffffff:08x}\n" for v in out) + "ffffffff\n")
    print(f"考卷 {path}：{jobs} 件活，{macs} 个乘加")
    return 0


if __name__ == "__main__":
    sys.exit(main())
