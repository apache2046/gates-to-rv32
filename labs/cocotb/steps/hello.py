"""第一步：最小的 cocotb 测试。被测电路是 FIFO：写进去一个字节，再看它有没有出来。"""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer


async def push_one(dut, byte):                     # 普通的协程：别的测试也可以拿来用
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())             # 时钟放到后台去跑
    dut.rst.value = 1
    dut.in_valid.value = 0
    dut.in_data.value = 0
    dut.out_ready.value = 0
    await FallingEdge(dut.clk)                     # await：在这里停下，等到时钟下降沿再往下走
    await FallingEdge(dut.clk)
    dut.rst.value = 0
    dut.in_valid.value = 1
    dut.in_data.value = byte
    await FallingEdge(dut.clk)
    dut.in_valid.value = 0


@cocotb.test()                                     # 这个装饰器说明：下面是一个测试
async def hello(dut):                              # dut 就是被测电路的顶层，端口名直接当属性用
    await push_one(dut, 0x5A)
    v, d = dut.out_valid.value, dut.out_data.value
    print(f"out_valid = {v}，out_data = {d}（十六进制 {int(d):02x}）")
    assert v == 1                                  # 断言不成立，测试就算失败
    assert d == 0x5A
    await Timer(1, unit="ns")


@cocotb.test(skip=True)                            # 平时跳过；make step-hello TEST=wrong 才跑
async def wrong(dut):
    """故意写错的期望值：看看失败时是什么样子"""
    await push_one(dut, 0x5A)
    got = int(dut.out_data.value)
    assert got == 0x5B, f"读出 {got:02x}，应为 5b"


@cocotb.test(skip=True)                            # make step-hello TEST=unknown
async def unknown(dut):
    """存储器里还没有写过东西，读出来是 x：能打印，变不成整数"""
    await Timer(1, unit="ns")
    print(f"out_data = {dut.out_data.value}")
    print(int(dut.out_data.value))
