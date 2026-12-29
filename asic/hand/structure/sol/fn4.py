"""四个输入、一个输出的小函数，真值表是 0x2aae（第 k 位是 {d,c,b,a} = k 时的 y）：
b、c、d 不全是 1 的时候，y 跟着 a 走；另外，只有 b 是 1 的时候，y 也是 1。
12 格的做法：n1 说“c、d 都是 0”；n2 是最后结果的反相，只有一种情形还没有处理；
第三个单元一起收尾。
可以用的单元：python3 -B exact.py cells 列出名字、引脚和格数。
"""


def build(n, a, b, c, d):
    n1 = n.nor2_1(c, d)
    n2 = n.a21oi_1(b, n1, a)
    return n.a31oi_1(b, c, d, n2)
