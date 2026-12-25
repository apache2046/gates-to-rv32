# 连着两条都写 t0：后面的人该用哪一个？
        li    t0, 1
        li    t0, 2            # 又写了一次，这个才是最新的
        add   a0, t0, t0       # 应得 4
        sub   a1, a0, t0       # 应得 2
        ebreak
