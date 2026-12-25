# 把 4 个数各乘 3 存回原处，再加起来（a0 = 3 × (1 + 2 + 3 + 4) = 30）
        addi  s0, zero, nums
        addi  s1, s0, 16
        addi  a0, zero, 0
again:  lw    t0, 0(s0)
        slli  t1, t0, 1
        add   t1, t1, t0
        sw    t1, 0(s0)
        add   a0, a0, t1
        addi  s0, s0, 4
        bne   s0, s1, again
        ebreak

        .data
nums:   .word 1, 2, 3, 4
