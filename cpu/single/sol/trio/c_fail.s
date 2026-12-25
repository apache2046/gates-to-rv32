# beq、bne 比较的两个数只有第 17 位不同
        li    t0, 0x20000
        beqz  t0, over      # 不是 0，不该跳
        nop
over:   ebreak
