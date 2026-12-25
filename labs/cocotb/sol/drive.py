"""练习 drive 的参考答案"""
from cocotb.triggers import RisingEdge


async def send(dut, byte):
    dut.in_valid.value = 1
    dut.in_data.value = byte
    await RisingEdge(dut.clk)
    while not dut.in_ready.value:                  # 刚才那个沿上对方没有收，保持不动再等
        await RisingEdge(dut.clk)
    dut.in_valid.value = 0


async def recv(dut):
    dut.out_ready.value = 1
    await RisingEdge(dut.clk)
    while not dut.out_valid.value:
        await RisingEdge(dut.clk)
    byte = int(dut.out_data.value)                 # 成交的那个沿之前，数据还摆在那里
    dut.out_ready.value = 0
    return byte
