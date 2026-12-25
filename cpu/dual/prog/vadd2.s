# 和 vadd.s 是同样的九条指令，只换了次序。a3 提前加了 4，所以 sw 的偏移从 0 改成 -4
        la    a1, a
        la    a2, b
        la    a3, c
        li    a0, 16
loop:   lw    t0, 0(a1)
        addi  a1, a1, 4
        lw    t1, 0(a2)
        addi  a2, a2, 4
        addi  a0, a0, -1
        addi  a3, a3, 4
        add   t2, t0, t1
        sw    t2, -4(a3)
        bnez  a0, loop
        lw    a4, -4(a3)
        ebreak

        .data
a:      .word 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
b:      .word 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150
c:      .zero 64
