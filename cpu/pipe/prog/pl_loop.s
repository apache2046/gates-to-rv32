# 1 + 2 + 3：每一圈都有数据 hazard，圈尾还有一条成立的分支
        li    a0, 0
        li    t0, 1
        li    t1, 3
loop:   add   a0, a0, t0
        addi  t0, t0, 1
        ble   t0, t1, loop
        ebreak                 # a0 应得 6
