# 取数、加 1、比较、存回去：取数后马上使用出现了两次，其中一次是分支在等
        la    a1, vals
        lw    t0, 0(a1)        # 5
        addi  t0, t0, 1        # 6
        lw    t1, 4(a1)        # 7
        beq   t0, t1, done     # 6 不等于 7，不跳
        sw    t0, 4(a1)        # 把 6 存到第二个字
        lw    a0, 4(a1)        # 应得 6
done:   ebreak

        .data
vals:   .word 5, 7
