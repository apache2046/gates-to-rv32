# 从不是 4 的倍数的地址读一个字
        la    t0, data
        lw    a0, 0(t0)        # 地址是 4 的倍数：没问题
        lw    a1, 1(t0)        # 地址不是 4 的倍数：会怎样？
        ebreak

        .data
data:   .word 0x44332211, 0x88776655
