"""练习 lt32 的参考答案：第一级门就吃进两位，后面的树只有 16 项。

每一位的产生 g = !a·b，传播 p = !a + b。g 是 1 时 p 一定是 1，
所以最高位的 p 可以提到最外面（Ling 的办法）：
    小于 = p31 · ( (g31 + g30) + p30·p29·(g29 + g28) + … )
"""


def build(n):
    na, b = [n.inv_1(x) for x in n.a], n.b
    # 两位里有一位产生，低有效
    g = [n.a22oi_1(na[k + 1], b[k + 1], na[k], b[k]) for k in range(0, 32, 2)]
    # 错开一位的两位都传播，低有效
    p = [None]
    p += [n.o22ai_1(na[k], b[k], na[k - 1], b[k - 1]) for k in range(2, 32, 2)]
    low = True
    while len(g) > 1:
        gg, pp = [], []
        merge, both = (n.o21ai_1, n.nor2_1) if low else (n.a21oi_1, n.nand2_1)
        # k 是低段，k + 1 是高段；最右边一段的 p 没有人用
        for k in range(0, len(g), 2):
            gg.append(merge(p[k + 1], g[k], g[k + 1]))
            pp.append(both(p[k + 1], p[k]) if k else None)
        g, p, low = gg, pp, not low
    n.lt[0] = n.nor2_1(n.nor2_1(na[31], b[31]), g[0])        # 四级以后又是低有效
