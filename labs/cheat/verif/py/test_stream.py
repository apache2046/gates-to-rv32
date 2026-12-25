"""cocotb 测试的骨架：valid / ready 接口，两头随机，中间比对。DUT 是 hs_reg、skid、fifo 都行。"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer, with_timeout


async def source(dut, items, pct):
    """上游：每个数据之前随机空几个周期，举起 valid，等到被收下。"""
    for x in items:
        while random.random() >= pct:
            await RisingEdge(dut.clk)
        dut.in_valid.value = 1                      # 沿上写，沿过了才生效：和设计里的 <= 一样
        dut.in_data.value = x
        await RisingEdge(dut.clk)
        while not dut.in_ready.value:               # 沿上读，读到的是沿之前的值
            await RisingEdge(dut.clk)
        dut.in_valid.value = 0


async def sink(dut, got, n, pct):
    """下游：随机地收，收到的记下来。"""
    while len(got) < n:
        dut.out_ready.value = int(random.random() < pct)
        await RisingEdge(dut.clk)
        if dut.out_valid.value and dut.out_ready.value:
            got.append(int(dut.out_data.value))


@cocotb.test()
async def stream(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value, dut.in_valid.value, dut.in_data.value, dut.out_ready.value = 1, 0, 0, 0
    for _ in range(2):
        await RisingEdge(dut.clk)
    dut.rst.value = 0

    for in_pct, out_pct in ((0.5, 0.5), (1.0, 0.2), (0.2, 1.0), (1.0, 1.0)):
        want, got = [random.randrange(256) for _ in range(200)], []
        cocotb.start_soon(source(dut, want, in_pct))
        await with_timeout(sink(dut, got, len(want), out_pct), 100, "us")   # 卡住就报超时
        bad = [i for i in range(len(want)) if got[i] != want[i]]
        assert not bad, f"第 {bad[0]} 个不对"
    dut._log.info("核对 800 个")
    await Timer(1, unit="ns")
