"""练习 acterm 的参考答案。"""
from line import DT


class AcTerm:
    def __init__(self, r, c):
        self.step = DT / (2 * c)              # 电容在一个时间步里的等效电阻
        self.g = 1 / (r + self.step)
        self.u, self.i = 0.0, 0.0             # 电容上的电压，支路里的电流

    def offer(self, t):
        return self.u + self.i * self.step    # 和 Cap 一样：这一步还没有电流的话，节点会停在哪里

    def settle(self, v):
        want = self.offer(0)
        self.i = (v - want) * self.g          # 电流要流过 r 和等效电阻两只
        self.u = want + self.i * self.step    # 电容只分到等效电阻上的那一份
