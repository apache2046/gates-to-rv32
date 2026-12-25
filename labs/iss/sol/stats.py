"""数一数一个程序执行的都是什么指令。检查：make ex-stats"""
import rvsim


class Stats:
    def __init__(self):
        self.count = {}                 # 指令的名字 → 执行了几次
        self.forward = [0, 0]           # 往前（高地址）的分支：[执行了几次, 其中跳了几次]
        self.backward = [0, 0]          # 往回（低地址）的分支：同上

    def on_retire(self, r):
        """每执行一条指令调用一次，更新上面三样。"""
        insn = rvsim.decode(r.insn)
        self.count[insn.name] = self.count.get(insn.name, 0) + 1
        if insn.name in rvsim.BRANCHES:
            group = self.backward if insn.imm < 0 else self.forward
            group[0] += 1
            group[1] += r.next_pc != r.pc + 4

    def share(self, names):
        """names 里的这些指令一共占百分之几（0 到 100）。一条都没执行过时返回 0。"""
        total = sum(self.count.values())
        return 100 * sum(self.count.get(n, 0) for n in names) / total if total else 0
