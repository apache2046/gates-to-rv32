"""第二步：日程表上记的不再是“某个信号变成几”，而是“哪段代码该跑了”。能跑没有延迟的组合逻辑。

    python3 -B step2.py          二选一，四段组合逻辑，把每一轮都打印出来
    python3 -B step2.py loop     一个组合环，看它怎样停不下来
"""
import heapq
import sys

from step1 import NAND, NOT


class Signal:
    def __init__(self, sim, name, val="x"):
        self.sim, self.name, self.val = sim, name, val
        self.readers = []                       # 读我的那些代码块
        self.wave = {0: val}

    def set(self, val):
        """阻塞赋值 =：当场生效，再把读它的代码块排进待办。"""
        if self.val == val:
            return
        self.val = self.wave[self.sim.now] = val
        for block in self.readers:
            if block not in self.sim.active:    # 已经排着队的不用再排一次
                self.sim.active.append(block)


class Sim:
    LIMIT = 1000                                # 同一时刻转了这么多轮还没完，就当成停不下来

    def __init__(self, trace=lambda *_: None):
        self.now, self.serial, self.trace = 0, 0, trace
        self.agenda = []                        # 以后的事：(时刻, 序号, 代码块)
        self.active = []                        # 此刻就该跑的代码块

    def at(self, time, block):
        self.serial += 1
        heapq.heappush(self.agenda, (time, self.serial, block))

    def always(self, block, *reads):
        """reads 里任何一个信号变了，就把 block 从头跑一遍。"""
        for s in reads:
            s.readers.append(block)
        self.active.append(block)               # always_comb 在时刻 0 先跑一次

    def run(self, until):
        while True:
            turn = 0
            while self.active:                                      # 时间不动，一轮一轮跑到没事可做
                turn += 1
                if turn > self.LIMIT:
                    raise RuntimeError(f"时刻 {self.now}：转了 {self.LIMIT} 轮还没有安定下来")
                batch, self.active = self.active, []
                for block in batch:
                    block()
                self.trace(self.now, turn, [b.__name__ for b in batch])     # 打印这一轮，给人看的
            if not self.agenda or self.agenda[0][0] > until:
                return
            self.now = self.agenda[0][0]                            # 这一刻彻底没事了，时间才往前走
            while self.agenda and self.agenda[0][0] == self.now:
                self.active.append(heapq.heappop(self.agenda)[2])


def mux(quiet=False):
    def show(time, turn, names):
        if not quiet:
            print(f"{time:>3}  {turn:>2}    {ns.val} {p.val} {q.val} {y.val}    {' '.join(names)}")
    sim = Sim(show)
    a, b, s = [Signal(sim, n, 1) for n in "abs"]
    ns, p, q, y = [Signal(sim, n) for n in ("ns", "p", "q", "y")]

    def calc_q(): q.set(NOT(NAND(b.val, s.val)))           # always_comb q  = b & s;
    def calc_ns(): ns.set(NOT(s.val))                      # always_comb ns = ~s;
    def calc_y(): y.set(NAND(NOT(p.val), NOT(q.val)))      # always_comb y  = p | q;
    def calc_p(): p.set(NOT(NAND(a.val, ns.val)))          # always_comb p  = a & ns;
    sim.always(calc_q, b, s)
    sim.always(calc_ns, s)
    sim.always(calc_y, p, q)
    sim.always(calc_p, a, ns)

    def drive(): s.set(0)
    sim.at(10, drive)
    sim.run(until=20)
    return a, b, s, ns, p, q, y


def loop():
    def show(time, turn, names):
        if time == 10 and turn < 8:
            print(f"时刻 {time} 第 {turn} 轮    a={a.val} b={b.val}    {names[0]}")
    sim = Sim(show)
    en, a, b = Signal(sim, "en", 0), Signal(sim, "a"), Signal(sim, "b")

    def calc_a(): a.set(NAND(en.val, b.val))               # always_comb a = ~(en & b);
    def calc_b(): b.set(a.val)                             # always_comb b = a;
    sim.always(calc_a, en, b)
    sim.always(calc_b, a)

    def drive(): en.set(1)
    sim.at(10, drive)
    sim.run(until=20)


if __name__ == "__main__":
    if "loop" in sys.argv:
        try:
            loop()
        except RuntimeError as err:
            sys.exit(f"停不下来：{err}")
    else:
        print("时刻 轮   ns p q y    这一轮跑了")
        mux()
