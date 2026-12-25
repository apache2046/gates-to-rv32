# 练习 3　nums 里有 n 个有符号数，数出负数有几个，放进 a0。n 可能是 0
        la    t0, nums         # t0：当前元素的地址
        la    t1, n
        lw    t1, 0(t1)        # t1：还剩几个
        li    a0, 0
        # 从这里往下写

        ebreak

        .data
n:      .word 5
nums:   .word 4, -1, 0, -9, 7, 0, 0, 0
