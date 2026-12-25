# 手算用的六条指令。第一条取数，后面两条接着等它；第四条也写 t0，和第一条只是碰巧同名。
# 前面凑了几条 nop，让这六条正好占 ROB 的第 1 到第 6 项：编号就是第几条
        la    s0, v
        li    a2, 3
        li    a3, 10
        li    a4, 40
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        lw    t0, 0(s0)        # #1
        mul   t1, t0, a2       # #2：等 #1 的 t0
        add   t2, t1, a3       # #3：等 #2 的 t1
        addi  t0, a4, 1        # #4：也写 t0，谁也不用等
        sub   t3, t0, a3       # #5：要的是 #4 的 t0
        sw    t3, 4(s0)        # #6：等 #5 的 t3
        ebreak

        .data
v:      .word 7, 0
