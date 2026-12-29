"""练习 mul8：8 × 8 位无符号乘法器的压缩树，先加谁？

部分积和最后的行波加法都写好了，中间这一步要你来：每一列有一堆（到达时间，线），反复拿出三位送进一个全加器，直到只剩两位。
现在的写法随手拿最后放进去的三位，结果是对的，但是最慢的路要 22 ns。只改挑选的办法和接哪只脚，不许多用单元，做到 6 ns 以内。

全加器从输入到 SUM 大约 550 ps，到 COUT 大约 400 ps；三只脚里 CIN 最快，A 最慢。
"""
SUM, COUT = 550, 400


def compress(n, col):
    """col[i]：第 i 列的 [(到达时间, 线), …]，原地改。"""
    for i in range(16):
        while len(col[i]) > 2:
            three = [col[i].pop() for _ in range(3)]
            (ta, a), (tb, b), (tc, c) = three
            co, s = n.fa_1(a, b, c)
            t = max(ta, tb, tc)
            col[i].append((t + SUM, s))
            if i + 1 < 16:
                col[i + 1].append((t + COUT, co))
