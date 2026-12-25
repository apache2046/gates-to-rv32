"""minisim：一个事件驱动仿真器，够跑时钟、寄存器和测试台。

    这里的写法                            SystemVerilog
    q.val    q.set(v)    q.nba(v)         q    q = v;    q <= v;
    yield 5  yield 0  yield posedge(clk)  #5;  #0;  @(posedge clk);
    @sim.initial                          initial begin … end
    @sim.always(posedge(clk))             always_ff @(posedge clk) …
    @sim.comb                             always_comb …
    print(…)    sim.strobe(函数)           $display(…);    $strobe(…);
"""
import heapq
import random


class Unknown:
    """x：不知道是几。拿它去算，结果还是 x，除非另一个操作数已经把结果定死了。"""
    def _x(self, *_):
        return self
    __add__ = __radd__ = __sub__ = __rsub__ = __xor__ = __rxor__ = _x
    __and__ = __rand__ = lambda self, other: 0 if other == 0 else self
    __or__ = __ror__ = lambda self, other: 1 if other == 1 else self
    __bool__ = lambda self: False               # if (x) 当成“不成立”
    __repr__ = lambda self: "x"


X = Unknown()


# 事件：（哪个信号，怎样的变化才算）。几个事件用 + 连起来，就是 @(a or b)
def posedge(sig): return [(sig, lambda old, new: new == 1 or old == 0)]
def negedge(sig): return [(sig, lambda old, new: new == 0 or old == 1)]
def change(sig): return [(sig, lambda old, new: True)]


class Signal:
    def __init__(self, sim, name, width, val):
        self.sim, self.name, self.mask, self._val = sim, name, (1 << width) - 1, val
        self.waiters = []                       # 在等我变化的进程：（票，怎样才算）
        self.wave = {0: val}                    # 波形：时刻 → 从那一刻起的值

    @property
    def val(self):
        self.sim.reads.append(self)             # 记下读过谁，always_comb 靠它知道该盯哪些信号
        return self._val

    def set(self, new):
        """q = new：当场生效，并叫醒等它的进程。"""
        old, self._val = self._val, new if new is X else new & self.mask
        if old == self._val:
            return
        self.wave[self.sim.now] = self._val
        for ticket, hit in self.waiters:
            if ticket and hit(old, self._val):
                self.sim.active.append(ticket.pop())        # 一张票只用一次
        self.waiters = [w for w in self.waiters if w[0]]

    def nba(self, new):
        """q <= new：右边此刻已经算好了，写入留到 NBA 区。"""
        self.sim.nbas.append((self, new))


class Sim:
    LIMIT = 10_000                              # 同一时刻跑了这么多步还没完，就当成停不下来

    def __init__(self, seed=None):
        self.now, self.serial = 0, 0
        self.future = []                        # 日程表：（时刻，序号，进程）
        self.active, self.inactive, self.nbas, self.last = [], [], [], []
        self.signals, self.reads = {}, []
        # 给了种子，就在 active 区里随便挑一个先跑；不给，就按排队的先后
        self.rng = random.Random(seed) if seed is not None else None

    def signal(self, name, width=1, val=X):
        self.signals[name] = Signal(self, name, width, val)
        return self.signals[name]

    # ── 进程都是生成器：yield 说明“等什么”，等到了就从那里接着跑 ──
    def initial(self, body):
        self.active.append(body())

    def always(self, events):
        def register(body):
            def loop():
                while True:
                    yield events
                    body()
            self.initial(loop)
        return register

    def comb(self, body):
        def loop():
            while True:
                body()                          # 跑的时候读过谁，都记在 self.reads 里
                yield [e for s in dict.fromkeys(self.reads) for e in change(s)]
        self.initial(loop)

    def strobe(self, action):
        self.last.append(action)

    # ── 调度 ──
    def resume(self, process):
        """让一个进程跑到它下一次要等的地方。"""
        self.reads = []
        wait = next(process, None)              # 接着跑，直到它交出下一个“等什么”
        if wait is None:                        # initial 块走到头了
            return
        if wait == 0:                           # yield 0：排到 inactive 区
            self.inactive.append(process)
        elif isinstance(wait, int):             # yield 5：记进日程表
            self.serial += 1
            heapq.heappush(self.future, (self.now + wait, self.serial, process))
        else:                                   # yield posedge(clk)：到信号那里登记
            ticket = [process]
            for sig, hit in wait:
                sig.waiters.append((ticket, hit))

    def run(self, until):
        while True:
            steps = 0
            while self.active or self.inactive or self.nbas:
                steps += 1
                if steps > self.LIMIT:
                    raise RuntimeError(f"时刻 {self.now}：跑了 {self.LIMIT} 步还没有安定下来")
                if self.active:                                     # ① active 区：先跑谁都行
                    k = self.rng.randrange(len(self.active)) if self.rng else 0
                    self.resume(self.active.pop(k))
                elif self.inactive:                                 # ② inactive 区：等 #0 的进程
                    self.active, self.inactive = self.inactive, []
                else:                                               # ③ NBA 区：记下的写入一起生效
                    todo, self.nbas = self.nbas, []
                    for sig, new in todo:
                        sig.set(new)
            for action in self.last:                                # ④ postponed 区：$strobe
                action()
            self.last = []
            if not self.future or self.future[0][0] > until:
                return
            self.now = self.future[0][0]                            # 彻底没事了，时间才往前走
            while self.future and self.future[0][0] == self.now:
                self.active.append(heapq.heappop(self.future)[2])
