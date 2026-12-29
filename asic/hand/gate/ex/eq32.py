"""练习 eq32：32 位相等比较器，直接用库单元搭。eq = 1 表示 a 和 b 每一位都相同。

要求：面积不超过 360 µm²，延迟不超过 800 ps。工具综合 `a == b` 的成绩见 make show B=eq。
n.a、n.b 是两串输入线，n.eq[0] 是输出。单元名就是函数名，例如 n.xor2_1(x, y)。
"""


def build(n):
    # 现在这样是对的，可是一条链串过 32 位，太慢，也太大。
    same = n.xnor2_1(n.a[0], n.b[0])
    for i in range(1, 32):
        same = n.and2_0(same, n.xnor2_1(n.a[i], n.b[i]))
    n.eq[0] = same
