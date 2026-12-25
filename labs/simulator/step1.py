"""第一步：信号、时间、日程表。能跑由带延迟的门组成的电路。

    python3 -B step1.py          一个环形振荡器，从 0 跑到 30 ns
"""
import heapq


class Signal:
    def __init__(self, name, val="x"):
        self.name, self.val = name, val
        self.fanout = []                        # 我变了，要重新算的那些门
        self.wave = {0: val}                    # 波形：时刻 → 从那一刻起的值


class Sim:
    def __init__(self):
        self.now = 0
        self.agenda = []                        # 日程表：(时刻, 序号, 信号, 新值)，最早的总在最前
        self.serial = 0

    def at(self, time, sig, val):
        """记一条：到了 time，sig 变成 val。"""
        self.serial += 1                        # 序号让同一时刻的条目按记下的先后来做
        heapq.heappush(self.agenda, (time, self.serial, sig, val))

    def gate(self, out, func, *ins, delay):
        """一个门：哪个输入变了都要重新算，结果过 delay 之后出现在 out 上。"""
        def compute():
            self.at(self.now + delay, out, func(*[s.val for s in ins]))
        for s in ins:
            s.fanout.append(compute)
        compute()                               # 上电时先算一次

    def run(self, until):
        while self.agenda and self.agenda[0][0] <= until:
            self.now, _, sig, val = heapq.heappop(self.agenda)       # ① 取最早的一条，时间跳过去
            if sig.val == val:                                       # ② 没有变化：到此为止
                continue
            sig.val = sig.wave[self.now] = val                       #    有变化：改值，记进波形
            for compute in sig.fanout:                               # ③ 叫醒读它的门
                compute()                                            # ④ 门算出结果，又记一条


def NOT(a):
    return "x" if a == "x" else 1 - a


def NAND(a, b):
    if a == 0 or b == 0:                        # 有一个是 0，结果就定了，另一个不知道也没关系
        return 1
    return "x" if "x" in (a, b) else 0


def ring():
    sim = Sim()
    en, a, b, c = [Signal(n) for n in ("en", "a", "b", "c")]
    sim.gate(a, NAND, en, c, delay=1)           # assign #1 a = ~(en & c);
    sim.gate(b, NOT, a, delay=1)                # assign #1 b = ~a;
    sim.gate(c, NOT, b, delay=1)                # assign #1 c = ~b;
    sim.at(0, en, 0)
    sim.at(10, en, 1)
    sim.run(until=30)
    return en, a, b, c


def row(sig, until):
    """每 1 ns 一个字符，把波形摊成一行。"""
    out, val = "", "x"
    for t in range(until):
        val = sig.wave.get(t, val)
        out += str(val)
    return out


if __name__ == "__main__":
    for s in ring():
        print(f"{s.name:<3} {row(s, 30)}")
