"""练习：31 选 1 的读口，用库里的单元一个一个搭。

port(t, sel, data) 返回输出那根线。
    t             cellnet 的网表：t.nand2_1(a, b) 放一个单元，返回它的输出
    sel[1 … 31]   选择线，高有效，最多一根为 1；一根都不是 1 时（读 x0）应当输出 0
    data[1 … 31]  31 个字的同一位
要求：功能对，面积不超过 131 µm²。

各种单元占多大（µm²），! 是取反：
    nand2_1 3.75    nor2_1 3.75     nand3_1 5.00    nand4_1 6.26    nor3_1 5.00    nor4_1 6.26    inv_1 3.75
    or3_1   6.26    or4_1  7.51     a22oi_1 7.51    !(A1·A2 + B1·B2)               a222oi_1 10.01  !(A1·A2 + B1·B2 + C1·C2)
    a221oi_1 8.76   !(A1·A2 + B1·B2 + C1)           a21oi_1 5.00    !(A1·A2 + B1)
输入照这里写的次序给。
"""


def port(t, sel, data):
    # 每个字一个与非门，再用与非、或非一级一级并起来
    low = [t.nand2_1(sel[w], data[w]) for w in range(1, 32)] + ["1"]
    high = [t.nand4_1(*low[i:i + 4]) for i in range(0, 32, 4)]
    a, b = t.nor4_1(*high[:4]), t.nor4_1(*high[4:])
    return t.nand2_1(a, b)
