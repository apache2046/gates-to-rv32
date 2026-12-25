"""练习 drive：写好两个协程，把一个字节送进 FIFO，从 FIFO 取出一个字节。

规矩：valid 和 ready 在同一个时钟沿上都是 1，这个字节才算过去了。
await RisingEdge(dut.clk) 之后读到的是沿之前的值，正好用来判断“刚才那个沿上成交了没有”。
"""
from cocotb.triggers import RisingEdge


async def send(dut, byte):
    """送一个字节。对方收下之后才返回，返回前把 in_valid 放下"""
    dut.in_valid.value = 1
    dut.in_data.value = byte
    await RisingEdge(dut.clk)                      # 现在只等了一个沿，不管对方收没收下
    dut.in_valid.value = 0


async def recv(dut):
    """取一个字节，返回它的值。真的取到之后才返回，返回前把 out_ready 放下"""
    return 0                                       # 写在这里
