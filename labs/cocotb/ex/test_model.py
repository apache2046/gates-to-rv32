"""练习 model 的测试：先用几组手算的数核对模型本身，再拿它去查电路。"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ReadOnly, RisingEdge, Timer
from model import Model


@cocotb.test()
async def by_hand(dut):
    """这几步是手算的，和电路无关：模型自己得先是对的"""
    m = Model()
    steps = [((1, 0, 0, 0), (0, 0)), ((0, 0, 1, 100), (100, 0)), ((0, 0, 1, 27), (127, 0)), ((0, 0, 1, 1), (127, 1)), ((0, 0, 0, 50), (127, 1)),
             ((0, 0, 1, -128), (-1, 0)), ((0, 0, 1, -127), (-128, 0)), ((0, 0, 1, -1), (-128, 1)), ((0, 1, 1, 5), (0, 0))]
    for i, (inputs, want) in enumerate(steps):
        got = tuple(m.step(*inputs))
        assert got == want, f"手算的第 {i + 1} 步 (rst, clr, en, x) = {inputs}：模型给出 {got}，应为 {want}"
    await Timer(1, unit="ns")


@cocotb.test()
async def against_dut(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    m, edge = Model(), RisingEdge(dut.clk)
    for i in range(3000):
        inputs = (int(i < 2 or random.random() < 0.005), int(random.random() < 0.02), int(random.random() < 0.7),
                  random.choice((-128, -1, 0, 1, 127, random.randint(-128, 127), random.randint(-60, 60))))
        dut.rst.value, dut.clr.value, dut.en.value = inputs[:3]
        dut.x.value = inputs[3]
        await edge
        want = tuple(m.step(*inputs))
        await ReadOnly()
        got = dut.y.value.to_signed(), int(dut.sat.value)
        assert got == want, f"第 {i + 1} 步 (rst, clr, en, x) = {inputs}：电路给出 {got}，模型说 {want}"
        await Timer(1, unit="ns")
