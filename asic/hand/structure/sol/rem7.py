"""x 除以 7 的余数，x 有 32 位。八进制的数字相加：8 除以 7 余 1。
每一步用三只全加器，把三个数字变成两个。

build() 返回一份网表。怎样得到它由你决定：
    helper.synth("rem7", "RTL 文件的路径")   用十来种省面积的设置综合，取最小的
    helper.polish(m, 目标 ps)                在一份网表上接着打磨（一两分钟）
    helper.C.Net(…)                          一个单元一个单元地搭
"""
from pathlib import Path

import helper

HERE = Path(__file__).resolve().parent


def build():
    n = helper.C.Net("rem7", x=("input", 32), r=("output", 3))
    x = [*n.x, "0"]                                    # 最高的数字只有两位
    d = [(x[i], x[i + 1], x[i + 2]) for i in range(0, 33, 3)]
    while len(d) > 2:
        s, c = [], []
        for k in zip(d.pop(0), d.pop(0), d.pop(0)):
            k = [q for q in k if q != "0"]
            cy, sm = n.fa_1(*k) if len(k) == 3 else n.ha_1(*k)
            s.append(sm)
            c.append(cy)
        d += [s, (c[2], c[0], c[1])]                   # 权为 8 的进位绕回最低位
    # 最后两个数字相加，最高位的进位也绕回来。每一位的进位从哪里来，绕着圈找：
    # 前一位；前一位让路，就看再前一位；两位都让路，就是自己这一位
    a, b = d
    g = [n.nand2_1(p, q) for p, q in zip(a, b)]         # 反相的“自己产生进位”
    k = [n.nor2_1(p, q) for p, q in zip(a, b)]          # “一定没有进位”
    s = []
    for i in range(3):
        u, v = (i - 1) % 3, (i - 2) % 3
        far = n.o21ai_0(k[v], g[i], g[v])
        c = n.o21ai_0(k[u], n.inv_1(far), g[u])
        s.append(n.xor2_1(n.xor2_1(a[i], b[i]), c))
    # 7 和 0 是同一个余数，把 7 改成 0
    all_ones = n.nand3_1(*s)
    for i in range(3):
        n.r[i] = n.and2_0(s[i], all_ones)
    return helper.polish(n.module(), 3000)
