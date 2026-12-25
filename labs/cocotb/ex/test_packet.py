"""练习 packet 的测试：随机的包，随机的停顿；再故意弄坏一个字节，看校验管不管用。"""
import random

import cocotb
from cocotb.queue import Queue
from cocotb.triggers import RisingEdge, Timer, with_timeout
from fifo_env import Env
from packet import BadPacket, recv_packet, send_packet


class PacketEnv(Env):
    """在 FIFO 的环境上加一个 take()：真正读出来的字节排成一队"""

    async def start(self):
        self.bytes = Queue()
        await super().start()
        cocotb.start_soon(self._pull())
        cocotb.start_soon(self._collect())

    async def _pull(self):
        while True:
            await self.sink.todo.put((random.choice((0, 0, 0, 1, 5)), 0))

    async def _collect(self):
        while True:
            await RisingEdge(self.dut.clk)
            if self.dut.out_valid.value and self.dut.out_ready.value:
                await self.bytes.put(int(self.dut.out_data.value))

    async def take(self):
        return await self.bytes.get()


@cocotb.test()
async def packets(dut):
    env = PacketEnv(dut)
    await env.start()
    sent = [bytes(random.randrange(256) for _ in range(random.choice((1, 2, random.randint(3, 60))))) for _ in range(20)]

    async def talk():
        for p in sent:
            await send_packet(env, p)

    cocotb.start_soon(talk())
    for i, want in enumerate(sent):
        got = await with_timeout(recv_packet(env), 50, "us")
        assert got == want, f"第 {i + 1} 个包：收到 {len(got)} 个字节，应为 {len(want)} 个字节，内容也要一样"
    await Timer(1, unit="ns")


@cocotb.test()
async def by_hand(dut):
    """线上的每个字节都和约定逐个核对：收发两边错得一样，光靠互相收发看不出来"""
    env = PacketEnv(dut)
    await env.start()
    wire = bytes((3, 0x11, 0x22, 0x33, 0x66))      # 长度、内容、校验：11 + 22 + 33 = 66
    await send_packet(env, wire[1:4])
    for i, want in enumerate(wire):
        got = await with_timeout(env.take(), 50, "us")
        assert got == want, f"发 11 22 33 这个包，线上的第 {i + 1} 个字节应为 {want:02x}，实际是 {got:02x}"
    for b in wire:
        await env.source.todo.put((0, b))
    got = await with_timeout(recv_packet(env), 50, "us")
    assert got == wire[1:4], f"线上是 {wire.hex(' ')}，应当收到 11 22 33，实际收到 {got.hex(' ')}"
    await Timer(1, unit="ns")


@cocotb.test()
async def damaged(dut):
    env = PacketEnv(dut)
    await env.start()
    for b in (3, 0x11, 0x22, 0x33, 0x67):          # 校验应当是 66
        await env.source.todo.put((0, b))
    try:
        got = await with_timeout(recv_packet(env), 50, "us")
    except BadPacket:
        pass
    else:
        assert False, f"校验不对的包应当 raise BadPacket，却返回了 {got!r}"
    await Timer(1, unit="ns")
