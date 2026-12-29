"""四个输入、一个输出的小函数，真值表是 0x2aae（第 k 位是 {d,c,b,a} = k 时的 y）：
b、c、d 不全是 1 的时候，y 跟着 a 走；另外，只有 b 是 1 的时候，y 也是 1。
下面这份是对的，14 格。把它改到 12 格（15.01 µm²）：已经证明过，再小就没有了。
可以用的单元：python3 -B exact.py cells 列出名字、引脚和格数。
"""


def build(n, a, b, c, d):
    not_all = n.nand3_1(b, c, d)                  # b、c、d 不全是 1
    none = n.nor2_1(c, d)                         # c、d 都是 0
    return n.a22o_1(a, not_all, b, none)          # a·not_all + b·none
