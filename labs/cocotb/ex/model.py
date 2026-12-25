"""练习 model：给饱和累加器写一个参考模型。规格在 satacc.sv 开头的注释里，电路本身先别看。

step() 每个时钟沿调用一次，参数是这个沿上的输入，返回沿之后 (y, sat) 应当是多少。
Python 的整数没有位宽，想加多大加多大，所以模型可以写得比电路更直接。
"""


class Model:
    def __init__(self):
        self.y, self.sat = 0, 0

    def step(self, rst, clr, en, x):               # x 已经是有符号的整数，-128 到 127
        if en:
            self.y += x                            # 只写了一点点，其余由你补上
        return self.y, self.sat
