# 练习 3　nums 里有 n 个有符号数，数出负数有几个，放进 a0。n 可能是 0
        la    t0, nums         # t0：当前元素的地址
        la    t1, n
        lw    t1, 0(t1)        # t1：还剩几个
        li    a0, 0
loop:   beqz  t1, done         # 先判断再取数：n 是 0 时一个都不能取
        lw    t2, 0(t0)
        sltz  t2, t2           # 负数得 1，否则得 0
        add   a0, a0, t2
        addi  t0, t0, 4
        addi  t1, t1, -1
        j     loop
done:   ebreak

        .data
n:      .word 5
nums:   .word 4, -1, 0, -9, 7, 0, 0, 0
