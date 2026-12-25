# FFT 里的“蝶形”：x[i] 和 y[i] 换成它们的和与差，8 对
        la    a1, x
        la    a2, y
        li    a0, 8
        li    s0, 0
        li    s1, 0
loop:   lw    t0, 0(a1)
        lw    t1, 0(a2)
        add   t2, t0, t1
        sub   t3, t0, t1
        sw    t2, 0(a1)
        sw    t3, 0(a2)
        xor   s0, s0, t2       # 校验
        add   s1, s1, t3
        addi  a1, a1, 4
        addi  a2, a2, 4
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

        .data
x:      .word 9, 8, 7, 6, 5, 4, 3, 2
y:      .word 1, 1, 2, 3, 5, 8, 13, 21
