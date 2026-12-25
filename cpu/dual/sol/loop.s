# 取数和用它的指令之间隔开两对；两条访存、两条相关的指令都不放在同一对里
        la    a1, src
        la    a2, dst
        li    a3, 0
        li    a4, 0
        li    a0, 32
        .balign 8
loop:   lw    t0, 0(a1)
        addi  a1, a1, 4
        addi  a2, a2, 4
        addi  a0, a0, -1
        sw    t0, -4(a2)
        add   a3, a3, t0
        xor   a4, a4, t0
        bnez  a0, loop
        ebreak

        .data
src:    .word 3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3, 2, 3, 8, 4, 6, 2, 6, 4, 3, 3, 8, 3, 2, 7, 9, 5
dst:    .zero 128
