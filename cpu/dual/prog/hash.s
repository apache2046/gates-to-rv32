# 两个互不相干的散列值，各处理一半的字
        la    a1, w
        li    s0, 5381
        li    s1, 5381
        li    a0, 8
loop:   lw    t0, 0(a1)
        slli  t1, s0, 5
        add   t1, t1, s0
        xor   s0, t1, t0
        lw    t2, 32(a1)
        slli  t3, s1, 5
        add   t3, t3, s1
        xor   s1, t3, t2
        addi  a1, a1, 4
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

        .data
w:      .word 3, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8, 9, 7, 9, 3
