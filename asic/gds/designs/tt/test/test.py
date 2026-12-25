# SPDX-License-Identifier: Apache-2.0
# Tiny Tapeout 的服务器会先用它测 RTL，做完版图以后再用它测门级网表。
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge


@cocotb.test()
async def test_counter(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    want = 0
    for i in range(600):                       # 会回绕两次
        en = i % 5 != 2                        # 每五拍停一拍
        dut.ui_in.value = int(en) | 0xA0       # 高位随便填，不应当有影响
        await FallingEdge(dut.clk)
        want = (want + en) % 256
        assert dut.uo_out.value == want, f"第 {i} 拍：{dut.uo_out.value}，应当是 {want}"
    assert dut.uio_oe.value == 0
