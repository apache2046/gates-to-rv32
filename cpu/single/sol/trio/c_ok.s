# 只有第 18 位不同就没事
        li    t0, 0x40000
        beqz  t0, over      # 不是 0，不该跳
        nop
over:   ebreak
