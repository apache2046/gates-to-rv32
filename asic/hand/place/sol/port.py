"""参考答案：三个字合用一个 a222oi，每个字只摊到 3.3 µm²。
它输出低有效，下一级正好用与非门并。"""


def port(t, sel, data):
    low = []
    for w in range(1, 31, 3):
        three = [x for k in range(w, w + 3) for x in (sel[k], data[k])]
        low.append(t.a222oi_1(*three))
    low.append(t.nand2_1(sel[31], data[31]))
    a, b, c = t.nand4_1(*low[0:4]), t.nand4_1(*low[4:8]), t.nand3_1(*low[8:])
    return t.or3_1(a, b, c)
