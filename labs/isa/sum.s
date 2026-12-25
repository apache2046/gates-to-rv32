# 把 1 到 10 加起来，结果留在 a0
        li    a0, 0            # a0：累加和
        li    t0, 1            # t0：当前要加的数
        li    t1, 10           # t1：上限
loop:   add   a0, a0, t0       # a0 = a0 + t0
        addi  t0, t0, 1        # t0 = t0 + 1
        ble   t0, t1, loop     # t0 <= t1 就回到 loop
        ebreak                 # 停机
