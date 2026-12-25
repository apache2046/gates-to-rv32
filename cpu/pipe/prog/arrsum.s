# 数组求和。每一圈都是取数之后马上加：add 要 stall 一个周期，但只许执行一次
        la    a1, arr
        li    a2, 3            # 还剩几个
        li    a0, 0            # 累加和
next:   lw    t0, 0(a1)
        add   a0, a0, t0       # 应得 60
        addi  a1, a1, 4
        addi  a2, a2, -1
        bnez  a2, next
        ebreak

        .data
arr:    .word 10, 20, 30
