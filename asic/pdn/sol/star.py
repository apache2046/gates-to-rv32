"""练习 star 的参考答案。

Vn =（Σ g_k V_k - p）÷ G，其中 G = Σ g_k。从 a 流进 n 的电流：
    ga (Va - Vn) = Σ_k（ga g_k ÷ G）(Va - V_k) + ga p ÷ G
第一项：a 和每个别的邻居 k 之间接一个 ga g_k ÷ G 的电导。
第二项：a 自己多取走 p 的 ga ÷ G 这一份。
"""


def remove(g: dict, pull: dict, n) -> None:
    near = g.pop(n)
    total, p = sum(near.values()), pull.pop(n, 0.0)
    for a, ga in near.items():
        del g[a][n]
        pull[a] = pull.get(a, 0.0) + p * ga / total
        for b, gb in near.items():
            if b != a:                       # 两个方向各走一次，每次只写 g[a][b]
                g[a][b] = g[a].get(b, 0.0) + ga * gb / total
