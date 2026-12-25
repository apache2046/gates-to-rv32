# 主角是第 5 条：lw a2, 8(a1)。它前后的指令都和它无关，好让五段都是满的
        addi  a1, zero, table  # a1 = 0x28
        addi  a5, zero, 7
        addi  a6, zero, 9
        addi  a7, zero, 1
        lw    a2, 8(a1)        # 主角：从 0x28 + 8 = 0x30 取一个字，应得 33
        add   t0, a5, a6
        xor   t1, a5, a7
        or    t2, a6, a7
        sub   t3, a6, a5
        ebreak

        .data
table:  .word 11, 22, 33, 44
