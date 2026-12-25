"""三个测试：均匀随机；数据专挑 00 和 FF；两侧配合，一快一慢。N= 改变笔数"""
import os

import cocotb
from fifo_env import Env, pressure, traffic

N = int(os.environ.get("N", 1000))


@cocotb.test()
async def base_test(dut):
    await Env(dut).run(traffic(N), traffic(N), N)


@cocotb.test()
async def corner_test(dut):
    await Env(dut).run(traffic(N, corner=True), traffic(N), N)


@cocotb.test()
async def pressure_test(dut):
    await Env(dut).run(pressure(N, 0), pressure(N, 1), N)
