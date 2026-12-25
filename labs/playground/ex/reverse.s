# 练习 6　把 nums 里的 n 个数原地倒过来。n 可能是 0 或 1
        la    t0, nums         # t0：前面那个
        la    t1, n
        lw    t1, 0(t1)
        # 从这里往下写

        ebreak

        .data
n:      .word 5
nums:   .word 1, 2, 3, 4, 5, 0, 0, 0
