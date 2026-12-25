"""cocotb 的起步骨架。想用它，就把这个文件拷进 ex/bughunt/，在那里接着写。

一个 @cocotb.test() 是一个测试；assert 不成立就算没通过。裁判看的是：全部通过 = 放行，有一个没通过 = 报错。
"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

CTRL, PRESC, PERIOD, CMP, COUNT, CAPT, FLAG = range(7)


async def start(dut):
    """开时钟，复位一个周期。之后的动作都从下降沿开始。"""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.we.value = 0
    dut.cap.value = 0
    dut.addr.value = 0
    dut.wdata.value = 0
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst.value = 0


async def wr(dut, addr, data):
    """写一个寄存器，用掉一个周期。"""
    dut.we.value = 1
    dut.addr.value = addr
    dut.wdata.value = data
    await FallingEdge(dut.clk)
    dut.we.value = 0


async def rd(dut, addr):
    """读一个寄存器。读是组合的，等一小会儿就有结果，不用时钟沿。"""
    dut.addr.value = addr
    await Timer(100, unit="ps")
    return int(dut.rdata.value)


@cocotb.test()
async def reset_values(dut):
    await start(dut)
    got = [await rd(dut, a) for a in range(8)]
    assert got == [0, 0, 0xFFFF, 0, 0, 0, 0, 0], f"S1 复位值不对：{got}"
    await FallingEdge(dut.clk)


# 接着写 S2 到 S16。用 Python 写一个参考模型也很合适：一个 class，一个 step(rst, we, addr, wdata, cap) 函数
