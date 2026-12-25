"""数一数一个程序执行的都是什么指令。检查：make ex-stats；写好以后 make stats-hello 可以看任何一个程序

用的是现成的模拟器 rvsim。它每执行一条指令，就交来一份退休记录 r，这里用得到三项：
    r.insn 机器码        r.pc 这条指令的地址        r.next_pc 接下来执行的地址
rvsim.decode(r.insn) 把机器码拆开：.name 是指令的名字（例如 "addi"），.imm 是立即数。
rvsim.BRANCHES 是六条分支指令名字的列表。
"""
import rvsim
from helper import todo


class Stats:
    def __init__(self):
        self.count = {}                 # 指令的名字 → 执行了几次
        self.forward = [0, 0]           # 往前（高地址）的分支：[执行了几次, 其中跳了几次]
        self.backward = [0, 0]          # 往回（低地址）的分支：同上

    def on_retire(self, r):
        """每执行一条指令调用一次，更新上面三样。
        分支往哪个方向，看立即数的正负；接下来执行的不是 pc + 4，就是跳了。"""
        todo("on_retire")

    def share(self, names):
        """names 里的这些指令，一共占执行条数的百分之几（0 到 100）。一条都没执行过时返回 0。"""
        todo("share")
