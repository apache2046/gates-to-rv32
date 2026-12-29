"""练习 myadd 的一份参考答案，更好的答案多得是。

Brent-Kung，反相门交替，半和借用产生门的输出。
"""


def build(n):
    # 产生和传播，都是低有效
    g = [{"low": n.nand2_1(n.a[i], n.b[i])} for i in range(32)]
    p = [{"low": n.nor2_1(n.a[i], n.b[i])} for i in range(32)]
    # !(a ^ b)，借用产生门，比 xnor2 便宜
    half_n = [n.o21ai_1(n.a[i], n.b[i], g[i]["low"]) for i in range(32)]

    def want(x, level):
        if level not in x:
            x[level] = n.inv_1(x["high" if level == "low" else "low"])
        return x[level]

    def merge(i, j, last):
        """第 i 位手里的一段，并上以第 j 位开头的一段。

        last：已经管到第 0 位，不用再算传播。
        """
        level = "low" if "low" in g[i] else "high"
        gh, ph, gl = want(g[i], level), want(p[i], level), want(g[j], level)
        if level == "low":
            g[i] = {"high": n.o21ai_1(ph, gl, gh)}
            p[i] = None if last else {"high": n.nor2_1(ph, want(p[j], level))}
        else:
            g[i] = {"low": n.a21oi_1(ph, gl, gh)}
            p[i] = None if last else {"low": n.nand2_1(ph, want(p[j], level))}

    for d in (1, 2, 4, 8, 16):          # 收
        for i in range(2 * d - 1, 32, 2 * d):
            merge(i, i - d, i == 2 * d - 1)
    for d in (8, 4, 2, 1):              # 补
        for i in range(3 * d - 1, 32, 2 * d):
            merge(i, i - d, True)
    n.s[0] = n.xor2_1(n.a[0], n.b[0])
    for i in range(1, 32):
        c = g[i - 1]
        if "high" in c:
            n.s[i] = n.xnor2_1(half_n[i], c["high"])
        else:
            n.s[i] = n.xor2_1(half_n[i], c["low"])
    n.s[32] = want(g[31], "high")
