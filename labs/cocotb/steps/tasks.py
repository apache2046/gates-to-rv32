"""第三步：几件事同时做。只用时间，不碰电路，所以换什么电路都能跑。"""
import cocotb
from cocotb.queue import Queue
from cocotb.simtime import get_sim_time
from cocotb.triggers import First, Timer, with_timeout


def now():
    return int(get_sim_time("ns"))


@cocotb.test()
async def queues(dut):
    """生产者和消费者，中间隔着一个 Queue"""
    box = Queue(maxsize=2)                         # 最多放两件

    async def producer():
        for i in range(5):
            await box.put(i)                       # 满了就在这里等
            print(f"  {now():3} ns  放进 {i}")

    async def consumer():
        got = []
        for _ in range(5):
            await Timer(10, unit="ns")
            got.append(await box.get())            # 空了就在这里等
            print(f"  {now():3} ns       取出 {got[-1]}")
        return got

    cocotb.start_soon(producer())                  # 放到后台，自己马上往下走
    task = cocotb.start_soon(consumer())
    assert await task == [0, 1, 2, 3, 4]           # 等它做完，顺便拿到它 return 的东西


@cocotb.test()
async def watchdog(dut):
    """谁先完就听谁的；太久没有动静就算失败"""
    t0 = now()
    slow = cocotb.start_soon(_wait(500))
    quick = cocotb.start_soon(_wait(30))
    await First(slow, quick)
    print(f"  过了 {now() - t0} ns，先完的那个是 {'快的' if quick.done() else '慢的'}")
    slow.cancel()                                  # 剩下的那个不要了
    try:
        await with_timeout(_wait(1000), 50, "ns")
    except cocotb.triggers.SimTimeoutError:
        print(f"  又过了 50 ns，with_timeout 不耐烦了，报告超时（现在是第 {now()} ns）")
    else:
        assert False, "应当超时"


async def _wait(ns):
    await Timer(ns, unit="ns")
