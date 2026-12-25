# 点积，一圈做两项
        la    a1, a
        la    a2, b
        li    a0, 8
        li    s0, 0
        li    s1, 0
loop:   lw    t0, 0(a1)
        lw    t1, 0(a2)
        mul   t2, t0, t1
        add   s0, s0, t2
        lw    t3, 4(a1)
        lw    t4, 4(a2)
        mul   t5, t3, t4
        add   s1, s1, t5
        addi  a1, a1, 8
        addi  a2, a2, 8
        addi  a0, a0, -1
        bnez  a0, loop
        add   a4, s0, s1
        ebreak

        .data
a:      .word 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
b:      .word 16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1
