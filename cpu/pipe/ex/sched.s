# 这段程序在完整的流水线上 stall 3 次。只调整指令的先后，不增不减，让它一次都不停。
# 结果不能变：a0 = 95，v 里最后三个字是 30、40、25。
        la    s0, v
        lw    t0, 0(s0)        # 10
        lw    t1, 4(s0)        # 20
        add   t2, t0, t1       # 30
        sw    t2, 16(s0)
        lw    t3, 8(s0)        # 30
        add   t4, t0, t3       # 40
        sw    t4, 20(s0)
        lw    t5, 12(s0)       # 45
        sub   t6, t5, t1       # 25
        sw    t6, 24(s0)
        add   a0, t2, t4
        add   a0, a0, t6       # 95
        ebreak

        .data
v:      .word 10, 20, 30, 45, 0, 0, 0
