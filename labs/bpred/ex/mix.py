"""练习 mix：两位计数器在 sort、divide 上更好，gshare 在 fib 上好得多。能不能两个都要？

现在 guess 只听 gshare 的。给每条分支配一个“听谁的”计数器：两个猜得不一样的时候，谁对了就往谁那边挪一格。
要求：九个程序的 MPKI 平均不超过 14.5，全部状态不超过 8192 位（检查脚本会自己数）。
试的时候用 make predict FILE=ex/mix.py ONLY=twobit,gshare,mix
"""
from predict import gshare, twobit


class mix:
    def __init__(self):
        self.a, self.b = twobit(1024), gshare(1024, 8)

    def guess(self, pc, target):
        return self.b.guess(pc, target)

    def learn(self, pc, target, taken):
        self.a.learn(pc, target, taken)
        self.b.learn(pc, target, taken)
