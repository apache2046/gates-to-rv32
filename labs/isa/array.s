# s = 0; for (i = 0; i < 5; i++) s = s + v[i];
        la    t0, v            # t0：数组从哪里开始
        li    t1, 0            # t1：i
        li    t2, 5
        li    a0, 0            # a0：s
loop:   slli  t3, t1, 2        # i × 4：每个元素占 4 个字节
        add   t3, t0, t3       # t3 = v[i] 的地址
        lw    t4, 0(t3)        # t4 = v[i]
        add   a0, a0, t4
        addi  t1, t1, 1
        blt   t1, t2, loop
        ebreak

        .data
v:      .word 3, 1, 4, 1, 5
