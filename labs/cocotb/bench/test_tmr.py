"""倒计时器的测试台：一张寄存器表、一个总线类、一个参考模型。

规格书里的寄存器表，在 Python 里就是一个字典。NOSB=1 去掉参考模型，看看少了它会漏掉什么。
"""
import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.simtime import get_sim_time
from cocotb.triggers import RisingEdge, Timer

# 名字: (地址, 软件能写的位, 复位值, 硬件自己会改动的位)
REGS = {
    "ctrl":   (0x00, 0x0000_0007, 0x0000_0000, 0x0000_0001),
    "load":   (0x04, 0x0000_FFFF, 0x0000_00FF, 0),
    "count":  (0x08, 0,           0x0000_0000, 0x0000_FFFF),
    "status": (0x0C, 0,           0x0000_0000, 0x0000_0001),
    "id":     (0x10, 0,           0x544D_5201, 0),
}
CTRL, LOAD, COUNT, STATUS, ID = (r[0] for r in REGS.values())


class Model:
    """参考模型。不一个周期一个周期地数，而是记住“第几个时钟沿上会数到头”，要用的时候再算"""

    def __init__(self):
        self.en = self.loop = self.ie = self.done = 0
        self.load, self.stopped, self.zero_at = 0xFF, 0, 0

    def advance(self, t):
        """把第 t 个沿以及之前该发生的事都算上"""
        while self.en and self.zero_at <= t:
            self.done = 1
            if self.loop:
                self.zero_at += self.load + 1
            else:
                self.en = self.stopped = 0

    def count_after(self, t):
        return (self.zero_at - t - 1) & 0xFFFF if self.en else self.stopped

    def read(self, t, addr):
        """第 t 个沿上读，看到的是这个沿之前的状态"""
        self.advance(t - 1)
        return {CTRL: self.ie << 2 | self.loop << 1 | self.en, LOAD: self.load, COUNT: self.count_after(t - 1),
                STATUS: self.done, ID: 0x544D_5201}.get(addr & ~3, 0)

    def write(self, t, addr, data):
        """第 t 个沿上写：计数照常进行，然后软件写的值盖上去"""
        self.advance(t - 1)
        was_en, hit = self.en, self.en and self.zero_at == t
        self.advance(t)
        addr &= ~3
        if addr == CTRL:
            if data & 1:
                if not was_en:
                    self.zero_at = t + self.load + 1             # 0 → 1：装入，开始走
                elif not self.en:
                    self.zero_at = t + 1                         # 刚好这一沿停下，又写 1：接着走
            elif self.en:
                self.stopped = self.count_after(t)
            self.en, self.loop, self.ie = data & 1, data >> 1 & 1, data >> 2 & 1
        elif addr == LOAD:
            self.load = data & 0xFFFF
        elif addr == STATUS and data & 1 and not hit:            # 同一沿上又置又清：置 1 优先
            self.done = 0


class Bus:
    """读和写各是一个协程。有参考模型的话，每次访问都顺便核对"""

    def __init__(self, dut, model):
        self.dut, self.model = dut, model

    async def reset(self):
        dut = self.dut
        cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
        dut.rst.value = 1
        dut.req_valid.value = dut.req_write.value = dut.req_addr.value = dut.req_wdata.value = 0
        for _ in range(3):
            await RisingEdge(dut.clk)
        dut.rst.value = 0
        await RisingEdge(dut.clk)
        return self

    async def access(self, write, addr, data=0, gap=0):
        dut, edge = self.dut, RisingEdge(self.dut.clk)
        for _ in range(gap):
            await edge
        dut.req_valid.value = 1
        dut.req_write.value = write
        dut.req_addr.value = addr
        dut.req_wdata.value = data
        await edge
        while not dut.req_ready.value:
            await edge
        t, irq = int(get_sim_time("ns")) // 10, int(dut.irq.value)               # 被接受的那个沿
        dut.req_valid.value = 0
        await edge
        assert dut.rsp_valid.value == 1, "接受请求的下一个周期应当有应答"
        got = int(dut.rsp_rdata.value)
        if self.model:
            want = self.model.read(t, addr)
            assert irq == (self.model.done & self.model.ie), f"第 {t} 个周期 irq = {irq}，应为 {1 - irq}"
            if write:
                self.model.write(t, addr, data)
            else:
                assert got == want, f"第 {t} 个周期读 {addr:02x} 得到 {got:08x}，应为 {want:08x}"
        return got

    async def read(self, addr, gap=0):
        return await self.access(0, addr, 0, gap)

    async def write(self, addr, data, gap=0):
        await self.access(1, addr, data, gap)


async def start(dut):
    return await Bus(dut, None if os.environ.get("NOSB") else Model()).reset()


@cocotb.test()
async def reset_test(dut):
    """每个寄存器读一遍，和复位值比"""
    bus = await start(dut)
    for name, (addr, _, reset, _) in REGS.items():
        got = await bus.read(addr)
        assert got == reset, f"{name} 复位后是 {got:08x}，应为 {reset:08x}"
    await Timer(1, unit="ns")


@cocotb.test()
async def bash_test(dut):
    """每一位都翻过来写一次、再翻回去写一次。硬件自己会改的位不查"""
    bus = await start(dut)
    for name, (addr, writable, reset, volatile) in REGS.items():
        value = reset
        for bit in range(32):
            for _ in range(2):
                await bus.write(addr, value ^ 1 << bit)
                want = value ^ 1 << bit & writable
                got = await bus.read(addr)
                wrong = (got ^ want) & ~volatile
                assert wrong == 0, f"{name} 第 {bit} 位：读回 {got:08x}，应为 {want:08x}"
                value = want
    await Timer(1, unit="ns")


@cocotb.test()
async def isolate_test(dut):
    """写任何一个寄存器，都不应当动到别的寄存器"""
    bus = await start(dut)
    mirror = {name: r[2] for name, r in REGS.items()}
    for name, (addr, writable, _, _) in REGS.items():
        if name == "ctrl":                         # 写 CTRL 会启动计数，别的寄存器理应跟着变
            continue
        await bus.write(addr, 0xFFFF_FFFF)
        mirror[name] |= writable
        for other, (a, _, _, volatile) in REGS.items():
            got = await bus.read(a)
            assert (got ^ mirror[other]) & ~volatile == 0, f"写了 {name} 之后，{other} 变成 {got:08x}，应为 {mirror[other]:08x}"
    await Timer(1, unit="ns")


@cocotb.test()
async def event_test(dut):
    """走一遍软件会做的事：装数、启动、等完成、清标志"""
    bus = await start(dut)
    await bus.write(LOAD, 20)
    await bus.write(CTRL, 0b101)
    for _ in range(50):
        if await bus.read(STATUS):
            break
    else:
        assert False, "等了 50 次，DONE 还没有来"
    assert await bus.read(CTRL) == 0b100, "数完以后 EN 应当自己回到 0"
    await bus.write(STATUS, 0)
    assert await bus.read(STATUS) == 1, "写 0 不应当清掉 DONE"
    await bus.write(STATUS, 1)
    assert await bus.read(STATUS) == 0, "写 1 应当清掉 DONE"
    await Timer(1, unit="ns")


@cocotb.test()
async def race_test(dut):
    """清标志的时刻一个周期一个周期地挪，中间必有一次正好撞上数完的那个周期。由参考模型判断对错"""
    bus = await start(dut)
    await bus.write(LOAD, 6)
    for gap in range(10):
        await bus.write(STATUS, 1)
        await bus.write(CTRL, 1)
        await bus.write(STATUS, 1, gap)
        await bus.read(STATUS, 10)
    await Timer(1, unit="ns")


@cocotb.test()
async def random_test(dut):
    bus = await start(dut)
    for _ in range(int(os.environ.get("N", 1000))):
        addr = random.randrange(6) << 2            # 五个寄存器，外加一个没有定义的地址
        data = random.getrandbits(32) & (0xF if addr == LOAD else 0xFFFF_FFFF)   # LOAD 挑小的数
        await bus.access(random.randrange(2), addr, data, random.choice((0, 0, 0, random.randint(0, 12))))
    await Timer(1, unit="ns")
