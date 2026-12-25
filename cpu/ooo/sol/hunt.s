# 乘的结果上总线的那个周期，正好派遣一条要用它的指令
        li    a1, 6
        li    a2, 7
        mul   t0, a1, a2
        nop                    # 用几条不相干的凑时间
        nop
        nop
        nop
        add   a0, t0, a1       # 派遣的周期 = 乘的结果上总线的周期：错过了，就再也等不到
        ebreak
