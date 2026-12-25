"""给用 cocotb 的读者：参考模型是一个 Python 的 class，随机激励，
每个周期把看得见的东西全部对一遍。

    make judge TB=sol/cocotb/test_model.py
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer

SEED = 1                                            # 换一个种子，就是另一套题目
NAMES = ["CTRL", "PRESC", "PERIOD", "CMP", "COUNT", "CAPT", "FLAG", "7 号地址"]


class Model:
    """规格书 S1 – S16。edge() 走一个时钟沿：先看清楚发生了什么，
    再按“标志、计数、软件写、生效值”的次序更新。"""

    def __init__(self):
        self.en = self.one = self.ie = 0
        self.presc = self.cmp = self.count = self.capt = self.flag = 0
        self.period = 0xFFFF
        self.use = (0, 0xFFFF, 0)                   # 生效值：PRESC、PERIOD、CMP
        self.age = self.cap = 0

    def tick(self):
        return self.en and self.age == self.use[0]

    def will_wrap(self):
        """下一个沿会不会回零。出题的时候也用得上：会，就故意去撞。"""
        return self.tick() and self.count >= self.use[1]

    def edge(self, rst, we, addr, wdata, cap):
        if rst:
            self.__init__()
            return
        running, tick, wrap = self.en, self.tick(), self.will_wrap()
        rise = cap and not self.cap
        if we and addr == 6:
            self.flag &= ~wdata & 7
        if wrap:
            self.flag |= 1
        if rise:
            if self.flag & 2:
                self.flag |= 4
            else:
                self.flag |= 2
                self.capt = self.count
        self.cap = cap
        self.age = self.age + 1 if running and not tick else 0
        if tick:
            self.count = 0 if wrap else self.count + 1
        if wrap and self.one:
            self.en = 0
        if we and addr == 0:
            self.en, self.one = wdata & 1, wdata >> 1 & 1
            self.ie = wdata >> 4 & 7
        elif we and addr == 1:
            self.presc = wdata & 0xFF
        elif we and addr == 2:
            self.period = wdata
        elif we and addr == 3:
            self.cmp = wdata
        if not running or wrap:
            self.use = (self.presc, self.period, self.cmp)

    def regs(self):
        ctrl = self.ie << 4 | self.one << 1 | self.en
        return [ctrl, self.presc, self.period, self.cmp,
                self.count, self.capt, self.flag, 0]

    def pins(self):
        pwm = self.en and self.count < self.use[2]
        return int(pwm), int(self.flag & self.ie != 0)


class Bench:
    def __init__(self, dut):
        self.dut, self.m, self.n = dut, Model(), 0
        cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    async def step(self, rst=0, we=0, addr=0, wdata=0, cap=0, look=range(8)):
        """从下降沿走到下一个下降沿：给输入，过一个上升沿，核对。
        look 是要读哪几个地址。"""
        d = self.dut
        d.rst.value, d.we.value, d.cap.value = rst, we, cap
        d.addr.value, d.wdata.value = addr, wdata
        await RisingEdge(d.clk)
        self.m.edge(rst, we, addr, wdata, cap)
        await Timer(1, unit="ns")
        d.we.value = 0
        want = self.m.regs()
        when = f"第 {self.n} 个周期之后"
        for a in look:
            d.addr.value = a
            await Timer(100, unit="ps")
            got = d.rdata.value
            assert got == want[a], (
                f"{when} {NAMES[a]} 是 {got}，模型说 {want[a]:016b}")
        got = (d.pwm.value, d.irq.value)
        assert got == self.m.pins(), (
            f"{when} pwm、irq 是 {got}，模型说 {self.m.pins()}")
        self.n += 1
        await FallingEdge(d.clk)


def data_for(rng, m, addr):
    """写进 addr 的数。旋钮都在这里：小的数要多，边界值也要有。"""
    if addr == 0:
        return rng.choice([1, 1, 3, 3, 0]) | rng.randrange(8) << 4
    if addr == 1:
        return rng.choice([0, 0, 0, 0, 1, 2])
    if addr == 6:
        return rng.randrange(8)
    if addr == 2 and rng.random() < 0.85:
        return rng.randrange(6)                     # PERIOD 一大，很久都等不到回零
    near = (m.count + rng.randrange(-1, 2)) & 0xFFFF
    return rng.choice([rng.randrange(6)] * 5 + [near, 0x7FFF, 0x8000, 0xFFFF])


@cocotb.test()
async def random_ops(dut):
    dut._log.info(f"种子 {SEED}")
    rng, b, cap = random.Random(SEED), Bench(dut), 0
    await b.step(rst=1)
    for i in range(4000):
        p_write = (0.7, 0.2, 0.04)[i // 200 % 3]    # 忙、一般、闲，轮着来
        if b.m.will_wrap():
            p_write = 0.6                           # 模型说下一个沿要回零：多撞几次
        cap ^= rng.random() < 0.15
        addr = rng.choice([0, 0, 0, 0, 1, 2, 2, 2, 3, 3, 3, 6, 6, 4, 5, 7])
        await b.step(rst=int(rng.random() < 0.01),
                     we=int(rng.random() < p_write), addr=addr,
                     wdata=data_for(rng, b.m, addr), cap=int(cap))


@cocotb.test()
async def long_run(dut):
    """跑得够久：什么也不碰，让 COUNT 走过 4096。这时只看 COUNT，省时间。"""
    b = Bench(dut)
    await b.step(rst=1)
    await b.step(we=1, addr=0, wdata=1)
    for _ in range(4200):
        await b.step(look=(4,))
