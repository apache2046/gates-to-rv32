"""练习 mul8 的参考答案：每次拿最早到的三位，其中最晚的一位接 CIN。"""
SUM, COUT = 550, 400


def compress(n, col):
    for i in range(16):
        while len(col[i]) > 2:
            col[i].sort(key=lambda x: x[0])
            (ta, a), (tb, b), (tc, c) = col[i][:3]
            del col[i][:3]
            co, s = n.fa_1(a, b, c)
            t = max(ta, tb, tc)
            col[i].append((t + SUM, s))
            if i + 1 < 16:
                col[i + 1].append((t + COUT, co))
