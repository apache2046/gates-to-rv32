# 第二组：取数和存数，共 8 条
        la    t0, buf
        li    t1, 0x11223344
        sw    t1, 0(t0)        # 写一个字
        lw    a0, 0(t0)        # 读回来：0x11223344
        li    t2, 0xAB
        sb    t2, 1(t0)        # 只改第 1 个字节 → 0x1122AB44
        lw    a1, 0(t0)
        li    t2, 0x8001
        sh    t2, 2(t0)        # 只改高半个字 → 0x8001AB44
        lw    a2, 0(t0)
        lb    a3, 3(t0)        # 0x80，符号扩展 → 0xFFFFFF80
        lbu   a4, 3(t0)        # 0x80，零扩展   → 0x00000080
        lh    a5, 2(t0)        # 0x8001 → 0xFFFF8001
        lhu   a6, 2(t0)        # 0x8001 → 0x00008001
        sw    a2, 4(t0)        # 再写到下一个字
        lw    a7, 4(t0)
        ebreak

        .data
buf:    .word 0, 0
