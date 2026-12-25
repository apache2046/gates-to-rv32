"""检查练习 fifo 和 prefetch：和这里另写的参考模型比 300 串随机访问。

    python3 test_sim.py fifo ex/fifo.py
"""
import importlib.util
import random
import sys
from collections import OrderedDict


def load(path):
    spec = importlib.util.spec_from_file_location("mine", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Model:
    """参考模型：每组一个有序字典，键是行号。order='fifo' 时命中不改次序"""

    def __init__(self, size, line, ways, order):
        self.line, self.ways, self.order = line, ways, order
        self.sets = [OrderedDict() for _ in range(size // line // ways)]
        self.moved = 0

    def bring(self, block):
        s = self.sets[block % len(self.sets)]
        if block in s:
            return
        self.moved += 1
        if len(s) == self.ways:
            s.popitem(last=False)
        s[block] = True

    def access(self, addr, prefetch=False):
        """返回 miss 了没有"""
        block = addr // self.line
        s = self.sets[block % len(self.sets)]
        if block in s:
            if self.order == "lru":
                s.move_to_end(block)
            return False
        self.bring(block)
        if prefetch:
            self.bring(block + 1)
        return True


def standard(what, trace, size, line, ways):
    m = Model(size, line, ways, "fifo" if what == "fifo" else "lru")
    n = sum(m.access(a, what == "prefetch") for a in trace)
    return n if what == "fifo" else (n, m.moved)


def random_trace(rng):
    """像程序一样走：多数时候往下一个字，隔一阵跳走，常常跳回几个老地方"""
    homes = [rng.randrange(0, 1 << 14) & ~3 for _ in range(5)]
    out, a = [], homes[0]
    for _ in range(rng.randint(50, 600)):
        out.append(a)
        a = (a + 4) if rng.random() < 0.7 else rng.choice(homes) + 4 * rng.randrange(8) if rng.random() < 0.8 else rng.randrange(1 << 14) & ~3
    return out


def main():
    what, mine = sys.argv[1], load(sys.argv[2])
    run = mine.misses if what == "fifo" else mine.simulate
    rng = random.Random(3)
    for k in range(300):
        line = 1 << rng.randint(3, 6)
        ways = 1 << rng.randint(0, 2)
        size = line * ways << rng.randint(0, 5)
        trace = random_trace(rng)
        want, got = standard(what, trace, size, line, ways), run(trace, size, line, ways)
        got = tuple(got) if isinstance(got, (tuple, list)) else got
        if got != want:
            names = "miss" if what == "fifo" else "（miss，搬进来几行）"
            print(f"FAIL  第 {k + 1} 串随机访问（{len(trace)} 次，容量 {size}，每行 {line}，{ways} 路）：{names} 你算出 {got}，应当是 {want}")
            return 1
    print(f"PASS  {what}：300 串随机访问都和参考模型一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
