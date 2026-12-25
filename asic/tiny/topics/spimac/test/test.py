# SPDX-License-Identifier: Apache-2.0
"""SPI 乘加器的验收测试，只看需求表，不看 RTL 怎么写。RTL 和做完版图以后的门级网表用的是同一份。

这里的 Spi 是一个 SPI 主机（模式 0）：数据在 SCK 的下降沿之后换，在上升沿被采走。SCK 和 clk 没有关系，快慢也故意不匀。
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

CLEAR, MAC, READ = 0x80, 0x01, 0x02
CS, MOSI, MISO, SCK = 0, 1, 2, 3


class Spi:
    def __init__(self, dut, seed=1):
        self.dut, self.rng = dut, random.Random(seed)
        self.pins = 1 << CS
        dut.uio_in.value = self.pins

    def put(self, bit, v):
        self.pins = self.pins & ~(1 << bit) | v << bit
        self.dut.uio_in.value = self.pins

    async def half(self):
        """半个 SCK 周期：100 到 130 ns，每次都不一样。clk 是 20 ns，所以 SCK 最快 5 MHz。"""
        await Timer(self.rng.randrange(100_000, 130_000), unit="ps")

    async def send(self, data, bits=None):
        """拉低片选，送几个字节，再拉高。bits：只送这么多位就中途放弃。返回同时收到的字节。"""
        stream = [b >> i & 1 for b in data for i in range(7, -1, -1)][:bits]
        got = []
        self.put(CS, 0)
        await self.half()
        for b in stream:
            self.put(MOSI, b)
            await self.half()
            got.append(self.dut.uio_out.value[MISO])
            self.put(SCK, 1)
            await self.half()
            self.put(SCK, 0)
        await self.half()
        self.put(CS, 1)
        await self.half()
        await self.half()
        assert all(str(x) in "01" for x in got), "MISO 上有 x"
        return [int("".join(str(x) for x in got[k:k + 8]), 2) for k in range(0, len(got) // 8 * 8, 8)]

    async def mac(self, pairs):
        await self.send([MAC] + [x & 0xFF for p in pairs for x in p])

    async def read(self):
        got = await self.send([READ, 0, 0, 0])
        return int.from_bytes(bytes(got[1:]), "big", signed=True)


async def start(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    spi = Spi(dut)
    dut.rst_n.value = 0
    for _ in range(5):
        await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await Timer(100, unit="ns")
    return spi


def dot(pairs):
    return sum(a * b for a, b in pairs)


def some(rng, n):
    edge = (-128, 127, -1, 0, 1)
    return [(rng.choice(edge) if rng.random() < 0.3 else rng.randrange(-128, 128), rng.choice(edge) if rng.random() < 0.3 else rng.randrange(-128, 128)) for _ in range(n)]


@cocotb.test()
async def test_dot(dut):
    """S3：清零，送一串数，读回来。十二组随机的点积，长短不一，里面多放了几个 −128 和 127。"""
    spi, rng = await start(dut), random.Random(7)
    assert await spi.read() == 0, "复位以后累加器应当是 0"
    for k in range(12):
        ps = some(rng, rng.randrange(1, 13))
        await spi.send([CLEAR])
        await spi.mac(ps)
        got = await spi.read()
        assert got == dot(ps), f"第 {k + 1} 组（{len(ps)} 对）：读到 {got}，应当是 {dot(ps)}"
        assert int(dut.uo_out.value) == dot(ps) & 0xFF, "uo_out 应当是累加器的低 8 位"
    dut._log.info("十二组点积全部正确")


@cocotb.test()
async def test_split(dut):
    """S3、S4：一个长的点积分几次送，中间读几次，结果不变；送到一半放弃的那一对不算。"""
    spi, rng = await start(dut), random.Random(11)
    total = 0
    for k in range(8):
        ps = some(rng, 3)
        await spi.mac(ps)
        total += dot(ps)
        if k % 2:
            assert await spi.read() == total, f"第 {k + 1} 段之后不对"
        a, b = some(rng, 1)[0]
        await spi.send([MAC, a & 0xFF, b & 0xFF], bits=8 + 8 + rng.randrange(0, 8))       # 第二个数没有送完
        await spi.send([0x55, a & 0xFF, b & 0xFF])                                        # 不认识的命令
    assert await spi.read() == total, "没有送完的一对，或者不认识的命令，也被算进去了"
    await spi.send([CLEAR])
    assert await spi.read() == 0, "清零没有起作用"
    dut._log.info("分段、中断、不认识的命令，全部正确")


@cocotb.test()
async def test_wrap(dut):
    """S5：24 位装不下时绕回去，不停在最大值。511 个最大的积正好还装得下，再加 9 个就绕回到负数。"""
    spi = await start(dut)
    await spi.mac([(-128, -128)] * 511)
    assert await spi.read() == 16384 * 511, "加了 511 个最大的积（还装得下），结果不对：累加器是不是不到 24 位"
    await spi.mac([(-128, -128)] * 9)
    assert await spi.read() == 16384 * 520 - (1 << 24), "加到 520 个，应当绕回去变成负数"
    dut._log.info("511 个最大的积装得下，520 个绕回去，全部正确")


@cocotb.test()
async def test_pins(dut):
    """S2：没有选中时不碰 MISO，好让别的从机用；别的双向引脚一直是输入。"""
    spi = await start(dut)
    assert int(dut.uio_oe.value) == 0, "片选为 1 的时候，MISO 应当放开"
    spi.put(CS, 0)
    await Timer(200, unit="ns")
    assert int(dut.uio_oe.value) == 1 << MISO, f"片选为 0 的时候，uio_oe 应当只有第 2 位是 1，现在是 {dut.uio_oe.value}"
    spi.put(CS, 1)
    await Timer(200, unit="ns")
    assert int(dut.uio_oe.value) == 0, "片选回到 1 以后，MISO 没有放开"
    await Timer(7, unit="ns")
