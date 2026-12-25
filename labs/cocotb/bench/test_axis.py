"""不自己写 driver：拿现成的 AXI-Stream 模型（cocotbext-axi）来测同一个 FIFO。

FIFO 两侧的 valid / ready / data，就是 AXI-Stream 里最核心的三根线，只是名字不同。说清名字怎么对应，就能用了。
"""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer, with_timeout
from cocotbext.axi import AxiStreamBus, AxiStreamSink, AxiStreamSource

N = int(os.environ.get("N", 1000))


class HsBus(AxiStreamBus):
    _signals = {"tdata": "data"}                   # 模型里叫 tdata，电路里叫 in_data / out_data
    _optional_signals = {"tvalid": "valid", "tready": "ready"}


def pauses(p):
    """每个周期以概率 p 停一下"""
    while True:
        yield random.random() < p


@cocotb.test()
async def axis_test(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    source = AxiStreamSource(HsBus(dut, "in"), dut.clk, dut.rst)
    sink = AxiStreamSink(HsBus(dut, "out"), dut.clk, dut.rst)
    dut.rst.value = 1
    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst.value = 0
    source.set_pause_generator(pauses(0.3))
    sink.set_pause_generator(pauses(0.6))
    data = bytes(random.randrange(256) for _ in range(N))
    await source.send(data)
    got = bytearray()
    while len(got) < N:
        frame = await with_timeout(sink.recv(), 100, "us")
        got += frame.tdata
    assert bytes(got) == data, f"第 {next(i for i, (x, y) in enumerate(zip(got, data)) if x != y) + 1} 个字节不对"
    await Timer(1, unit="ns")
    print(f"  {len(got)} 个字节原样送到")
