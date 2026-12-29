"""练习 eq32 的参考答案。"""


def build(n):
    # 有一位不同就是 1
    differ = [n.xor2_1(n.a[i], n.b[i]) for i in range(32)]
    # 四位都相同才是 1
    quiet = [n.nor4_1(*differ[k:k + 4]) for k in range(0, 32, 4)]
    # 反相门一级一级交替，不用补反相器
    odd = [n.nand4_1(*quiet[k:k + 4]) for k in range(0, 8, 4)]
    n.eq[0] = n.nor2_1(*odd)
