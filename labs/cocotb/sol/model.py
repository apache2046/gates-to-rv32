"""练习 model 的参考答案"""


class Model:
    def __init__(self):
        self.y, self.sat = 0, 0

    def step(self, rst, clr, en, x):
        if rst or clr:
            self.y, self.sat = 0, 0
        elif en:
            exact = self.y + x                     # 先算出不受位宽限制的准确结果
            self.y = max(-128, min(127, exact))    # 再夹到范围里
            self.sat = int(self.y != exact)        # 被夹过，就是饱和了
        return self.y, self.sat
