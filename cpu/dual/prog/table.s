# 填一张表：每一项等于前两项之和。算出来的数马上就存
        la    a1, t
        li    t0, 0
        li    t1, 1
        li    a0, 24
loop:   add   t2, t0, t1
        sw    t2, 0(a1)
        mv    t0, t1
        mv    t1, t2
        addi  a1, a1, 4
        addi  a0, a0, -1
        bnez  a0, loop
        lw    a4, -4(a1)       # 第 24 项：75025
        ebreak

        .data
t:      .zero 96
