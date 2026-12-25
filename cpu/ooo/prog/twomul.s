# 两条乘法一起派遣，第二条要用第一条的结果
        li    a0, 6
        li    a1, 7
        mul   t0, a0, a1
        mul   t1, t0, a1
        ebreak
