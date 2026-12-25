"""FIFO 测试台的几层：Source 往里送，Sink 往外取，monitor 在旁边看，
Scoreboard 比对，Coverage 记下碰到过哪些情形。"""
import random
from collections import Counter

import cocotb
from cocotb.clock import Clock
from cocotb.queue import Queue
from cocotb.triggers import RisingEdge, Timer, with_timeout

DEPTH = 16


async def quiet_end():
    """测试的最后一步不要写信号。写操作要到这一时刻的末尾才执行，那时 Python 可能已经在收摊了：
    在 macOS 上配 Icarus，测试全部通过之后仿真器却会崩溃。等 1 ns 再结束，就没有这个问题"""
    await Timer(1, unit="ns")


# ── 激励 ────────────────────────────────────────────────────────────────────

def scene():
    """接下来一段流量的样子：（几笔，每笔之间最多空几个周期）。先定快慢，再定长短"""
    a_little, a_lot = random.randint(1, 3), random.randint(12, 20)
    max_gap = random.choice([0] * 4 + [a_little] * 3 + [a_lot] * 3)
    return random.randint(10, 20 if max_gap >= 12 else 60), max_gap


def traffic(n, corner=False):
    """产生 n 笔（间隔，数据）。corner：四分之三的数据是 00 或 FF"""
    left = max_gap = 0
    for _ in range(n):
        if left == 0:
            left, max_gap = scene()
        left -= 1
        extreme = corner and random.random() < 0.75
        data = random.choice((0x00, 0xFF)) if extreme else random.randrange(256)
        yield random.randint(0, max_gap), data


def pressure(n, side):
    """两侧配合着来（side：0 写，1 读）：写得快、读得慢，再反过来；
    然后都不快不慢；然后都很快。每 20 笔换一种"""
    plan = [(0, 20), (20, 0), (6, 6), (1, 1)]
    for i in range(n):
        extreme = random.random() < 0.75
        data = random.choice((0x00, 0xFF)) if extreme else random.randrange(256)
        yield random.randint(0, plan[i // 20 % 4][side]), data


# ── 两个 driver ─────────────────────────────────────────────────────────────

class Source:
    """往里送"""

    def __init__(self, dut):
        self.dut, self.todo = dut, Queue(maxsize=4)
        cocotb.start_soon(self._run())

    async def _run(self):
        edge, dut = RisingEdge(self.dut.clk), self.dut
        while True:
            gap, data = await self.todo.get()
            for _ in range(gap):
                await edge
            dut.in_valid.value = 1
            dut.in_data.value = data
            await edge
            while not dut.in_ready.value:          # 等到对方收下
                await edge
            dut.in_valid.value = 0


class Sink:
    """往外取"""

    def __init__(self, dut):
        self.dut, self.todo = dut, Queue(maxsize=4)
        cocotb.start_soon(self._run())

    async def _run(self):
        edge, dut = RisingEdge(self.dut.clk), self.dut
        while True:
            gap, _ = await self.todo.get()
            for _ in range(gap):
                await edge
            dut.out_ready.value = 1
            await edge
            while not dut.out_valid.value:         # 等到真的取走一个
                await edge
            dut.out_ready.value = 0


# ── 观察、比对、覆盖 ─────────────────────────────────────────────────────────

class Scoreboard:
    """参考模型就是一个列表"""

    def __init__(self):
        self.want, self.matched = [], 0

    def wrote(self, data):
        self.want.append(data)

    def read(self, data):
        assert self.want, f"第 {self.matched + 1} 次读出 {data:02x}，可是写进去的已经全读完了"
        first = self.want.pop(0)
        assert data == first, f"第 {self.matched + 1} 次读出 {data:02x}，应为 {first:02x}"
        self.matched += 1


class Coverage:
    """功能覆盖：一张“仓 → 次数”的表，41 个仓和 labs/oop 里的一样"""
    LEVEL = ("empty", "low", "high", "full")
    IN, OUT = ("idle", "push", "blocked"), ("idle", "pop", "held")

    def __init__(self):
        self.hits, self.level, self.stall = Counter(), 0, 0
        points = {"cp_level": self.LEVEL, "cp_in": self.IN, "cp_out": self.OUT,
                  # 不可能的组合不放进来：满了写不进去，没满就不会被挡住；空了没有东西可读
                  "level_in": [f"{l}+{i}" for l in self.LEVEL for i in self.IN
                               if i != ("push" if l == "full" else "blocked")],
                  "level_out": [f"{l}+{o}" for l in self.LEVEL for o in self.OUT
                                if (l == "empty") == (o == "idle")],
                  "in_out": [f"{i}+{o}" for i in self.IN for o in self.OUT],
                  "cp_data": ("zero", "ones", "other"),
                  "cp_stall": ("one", "short", "long", "huge")}
        self.bins = [(p, b) for p, names in points.items() for b in names]

    def sample(self, iv, ir, data, ov, ordy):
        n = self.level
        l = "empty" if n == 0 else "low" if n < 8 else "high" if n < DEPTH else "full"
        i = "idle" if not iv else "push" if ir else "blocked"
        o = "idle" if not ov else "pop" if ordy else "held"
        for b in (("cp_level", l), ("cp_in", i), ("cp_out", o),
                  ("level_in", f"{l}+{i}"), ("level_out", f"{l}+{o}"), ("in_out", f"{i}+{o}")):
            self.hits[b] += 1
        if i == "push":
            self.hits["cp_data", {0: "zero", 255: "ones"}.get(data, "other")] += 1
        if o == "held":
            self.stall += 1
        elif self.stall:
            s = self.stall
            name = "one" if s == 1 else "short" if s < 5 else "long" if s < 12 else "huge"
            self.hits["cp_stall", name] += 1
            self.stall = 0
        self.level += (i == "push") - (o == "pop")

    def report(self):
        holes = [f"{p}.{b}" for p, b in self.bins if not self.hits[p, b]]
        odd = [f"{p}.{b}" for p, b in self.hits if (p, b) not in self.bins and self.hits[p, b]]
        text = f"覆盖 {len(self.bins) - len(holes)} / {len(self.bins)} 个仓"
        if holes:
            text += f"，还没碰到：{'、'.join(holes)}"
        if odd:
            text += f"；按说不可能却出现了：{'、'.join(odd)}"
        return text


class Env:
    """把几件东西造出来，接好"""

    def __init__(self, dut):
        self.dut, self.sb, self.cov = dut, Scoreboard(), Coverage()
        cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())

    async def start(self):
        dut = self.dut
        dut.rst.value = 1
        dut.in_valid.value = dut.in_data.value = dut.out_ready.value = 0
        for _ in range(3):
            await RisingEdge(dut.clk)
        dut.rst.value = 0
        await RisingEdge(dut.clk)
        self.source, self.sink = Source(dut), Sink(dut)
        cocotb.start_soon(self._monitor())         # 后台协程里的断言不成立，整个测试也会失败

    async def _monitor(self):
        dut, edge = self.dut, RisingEdge(self.dut.clk)
        while True:
            await edge
            iv, ir, ov, ordy = (int(s.value) for s in
                                (dut.in_valid, dut.in_ready, dut.out_valid, dut.out_ready))
            if ov and ordy:
                self.sb.read(int(dut.out_data.value))
            if iv and ir:
                self.sb.wrote(int(dut.in_data.value))
            self.cov.sample(iv, ir, int(dut.in_data.value) if iv else 0, ov, ordy)

    async def run(self, writes, reads, n):
        """两侧各放一串流量，等到 n 笔全部对上"""
        async def feed(q, items):
            for x in items:
                await q.put(x)

        async def finished():
            while self.sb.matched < n:
                await RisingEdge(self.dut.clk)

        await self.start()
        cocotb.start_soon(feed(self.source.todo, writes))
        cocotb.start_soon(feed(self.sink.todo, reads))
        await with_timeout(finished(), (60 * n + 1000) * 10, "ns")               # 看门狗
        await quiet_end()
        print(f"  对上 {self.sb.matched} 笔，{self.cov.report()}")
