# 练习 10　结果不变，让它在五级流水线上跑得更快：周期数要减到 60 以内
# a0 = 数组里每个数的 2 倍加 1，全部加起来。元素的个数固定是 8
        la    s0, nums
        addi  s1, s0, 32       # 数组末尾的地址，省掉计数器
        li    a0, 0
loop:   lw    t0, 0(s0)        # 一圈做两个：少跳一半
        lw    t1, 4(s0)
        addi  s0, s0, 8        # 这一条不等谁，正好填在读和用之间
        add   a0, a0, t0
        add   a0, a0, t1
        bne   s0, s1, loop
        slli  a0, a0, 1        # 先求和，最后一次乘 2、加 8 个 1
        addi  a0, a0, 8
        ebreak

        .data
nums:   .word 4, 9, 2, 7, 5, 1, 8, 6
