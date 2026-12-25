"""练习 drive 的测试：两侧各跑一个协程，时快时慢，最后核对每一个字节。"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer, with_timeout
from drive import recv, send


@cocotb.test()
async def drive_test(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.in_valid.value = dut.in_data.value = dut.out_ready.value = 0
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst.value = 0
    want = [random.randrange(256) for _ in range(300)]

    async def pause(slow):
        for _ in range(random.choice((0, 0, 1, random.randint(2, 12)) if slow else (0,))):
            await RisingEdge(dut.clk)

    async def writer():
        for i, b in enumerate(want):
            await pause(i // 50 % 2)
            await send(dut, b)

    async def reader():
        out = []
        for i in range(len(want)):
            await pause(1 - i // 50 % 2)
            out.append(await recv(dut))
        return out

    cocotb.start_soon(writer())
    got = await with_timeout(reader(), 200, "us")
    await Timer(1, unit="ns")
    for i, (g, w) in enumerate(zip(got, want)):
        assert g == w, f"第 {i + 1} 个字节取到 {g:02x}，应为 {w:02x}"
