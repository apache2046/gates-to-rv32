"""练习 mix 的参考答案：两个预测器都养着，再用一张表记住每条分支该听谁的"""
from predict import gshare, twobit


class mix:
    def __init__(self):
        self.a, self.b = twobit(1024), gshare(1024, 8)
        self.chooser = [1] * 1024                             # 0、1 听 a，2、3 听 b

    def guess(self, pc, target):
        one = self.b if self.chooser[(pc >> 2) % 1024] >= 2 else self.a
        return one.guess(pc, target)

    def learn(self, pc, target, taken):
        x, y, k = self.a.guess(pc, target), self.b.guess(pc, target), (pc >> 2) % 1024
        if x != y:                                            # 意见一致的时候，看不出该听谁的
            step = 1 if y == taken else -1
            self.chooser[k] = min(3, max(0, self.chooser[k] + step))
        self.a.learn(pc, target, taken)
        self.b.learn(pc, target, taken)
