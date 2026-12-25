# 找出 5 个数里最大的一个，留在 a0（应为 9）
        la    a1, arr
        li    a2, 5            # 还剩几个
        li    a0, 0            # 目前最大的
next:   lw    t0, 0(a1)
        ble   t0, a0, skip     # 不比它大
        mv    a0, t0
skip:   addi  a1, a1, 4
        addi  a2, a2, -1
        bnez  a2, next
        ebreak

        .data
arr:    .word 3, 9, 2, 9, 7
