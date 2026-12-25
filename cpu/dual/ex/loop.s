# 把 32 个字从 src 抄到 dst，同时算两个校验和。只改循环体里八条指令的先后，
# 让每圈只要 4 个周期。指针提前加过了，访存的偏移要跟着改；别的都不许改。
        la    a1, src
        la    a2, dst
        li    a3, 0
        li    a4, 0
        li    a0, 32
        .balign 8
loop:   lw    t0, 0(a1)
        sw    t0, 0(a2)
        add   a3, a3, t0
        xor   a4, a4, t0
        addi  a1, a1, 4
        addi  a2, a2, 4
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

        .data
src:    .word 3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3, 2, 3, 8, 4, 6, 2, 6, 4, 3, 3, 8, 3, 2, 7, 9, 5
dst:    .zero 128
