# 四条取数全部提前：每一条要用的数，都至少隔了一条指令
        la    s0, v
        lw    t0, 0(s0)
        lw    t1, 4(s0)
        lw    t3, 8(s0)
        lw    t5, 12(s0)
        add   t2, t0, t1       # t1 是 3 条之前取的
        add   t4, t0, t3       # t3 也是
        sub   t6, t5, t1       # t5 也是
        sw    t2, 16(s0)
        sw    t4, 20(s0)
        sw    t6, 24(s0)
        add   a0, t2, t4
        add   a0, a0, t6
        ebreak

        .data
v:      .word 10, 20, 30, 45, 0, 0, 0
