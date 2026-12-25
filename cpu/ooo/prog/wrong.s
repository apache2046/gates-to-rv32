# 猜错了方向：错路上的指令已经执行了一大半，一条也不能留下痕迹
        la    s0, v
        li    a0, 5
        li    a1, 5
        li    a2, 0
        li    a3, 0
        lw    t0, 0(s0)        # 前面有一条慢的，分支提交得很晚
        beq   a0, a1, over     # 要跳，取指时猜的是不跳
        addi  a2, a2, 1        # 错路：算完了，还没提交
        sw    a0, 4(s0)        # 错路：存数只记在队列里
        add   a3, a2, a2       # 错路
over:   add   a4, a2, t0
        lw    a5, 4(s0)        # 还是原来的值
        ebreak

        .data
v:      .word 11, 22
