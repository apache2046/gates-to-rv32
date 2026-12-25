"""第二步：在时钟沿上读和写，读到的是旧值还是新值？写进去的什么时候生效？"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer


@cocotb.test()
async def when(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    for s in (dut.in_valid, dut.in_data, dut.out_ready):
        s.value = 0
    dut.rst.value = 1
    await RisingEdge(dut.clk)
    await RisingEdge(dut.clk)
    dut.rst.value = 0
    dut.in_valid.value = 1                         # 在沿上写：这个沿已经过去了，电路要到下一个沿才看得到
    dut.in_data.value = 0x77
    await RisingEdge(dut.clk)
    before = int(dut.out_valid.value)              # 刚到沿上就读：寄存器还是沿之前的样子
    await ReadOnly()                               # 等到这一时刻的一切都尘埃落定
    after = int(dut.out_valid.value)
    print(f"写入的那个时钟沿：刚到沿上读，out_valid = {before}；等到稳定以后再读，out_valid = {after}")
    assert (before, after) == (0, 1)
    await FallingEdge(dut.clk)
    dut.in_valid.value = 0
    await Timer(1, unit="ns")
    print("所以：await RisingEdge 之后读到的是沿之前的值，写进去的在沿之后才生效，没有竞争")
