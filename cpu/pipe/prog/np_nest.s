# 两层循环：数出 3 × 4 = 12
        addi  a0, zero, 0
        addi  t0, zero, 3
outer:  addi  t1, zero, 4
inner:  addi  a0, a0, 1
        addi  t1, t1, -1
        bnez  t1, inner
        addi  t0, t0, -1
        bnez  t0, outer
        ebreak
