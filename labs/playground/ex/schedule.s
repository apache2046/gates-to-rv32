# 练习 10　结果不变，让它在五级流水线上跑得更快：周期数要减到 60 以内
# a0 = 数组里每个数的 2 倍加 1，全部加起来。元素的个数固定是 8
        la    s0, nums
        li    s1, 8
        li    a0, 0
loop:   lw    t0, 0(s0)
        slli  t0, t0, 1        # 刚读出来的数马上要用：每圈停 1 个周期
        addi  t0, t0, 1
        add   a0, a0, t0
        addi  s0, s0, 4
        addi  s1, s1, -1
        bnez  s1, loop         # 每次往回跳，白费 2 个周期
        ebreak

        .data
nums:   .word 4, 9, 2, 7, 5, 1, 8, 6
