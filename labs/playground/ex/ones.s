# 练习 5　数出 x 的二进制里有几个 1，放进 a0
        la    t0, x
        lw    t0, 0(t0)        # t0 = x
        li    a0, 0
        # 从这里往下写

        ebreak

        .data
x:      .word 0x12345678
