# 练习 6　把 nums 里的 n 个数原地倒过来。n 可能是 0 或 1
        la    t0, nums         # t0：前面那个
        la    t1, n
        lw    t1, 0(t1)
        slli  t1, t1, 2
        add   t1, t0, t1
        addi  t1, t1, -4       # t1：后面那个，最后一个元素的地址
loop:   bgeu  t0, t1, done     # 两头碰上了（n 是 0 时一开始就成立）
        lw    t2, 0(t0)
        lw    t3, 0(t1)
        sw    t3, 0(t0)
        sw    t2, 0(t1)
        addi  t0, t0, 4        # 往中间走
        addi  t1, t1, -4
        j     loop
done:   ebreak

        .data
n:      .word 5
nums:   .word 1, 2, 3, 4, 5, 0, 0, 0
