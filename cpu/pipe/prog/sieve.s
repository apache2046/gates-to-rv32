# 筛法：数出 200 以内有几个素数，结果放进 a0（应为 46）。mark[n] 为 1 表示 n 是合数
        la    s0, mark
        li    s1, 200          # 上限
        li    a0, 0            # 素数的个数
        li    t0, 2            # 正在看的数 n
num:    add   t1, s0, t0
        lbu   t2, 0(t1)        # mark[n]
        bnez  t2, comp         # 已经被划掉了
        addi  a0, a0, 1        # 没被划掉：是素数
        add   t3, t0, t0       # 从 2n 开始，每隔 n 划掉一个
        li    t4, 1
strike: bge   t3, s1, comp
        add   t1, s0, t3
        sb    t4, 0(t1)
        add   t3, t3, t0
        j     strike
comp:   addi  t0, t0, 1
        blt   t0, s1, num
        ebreak

        .data
mark:   .zero 200
