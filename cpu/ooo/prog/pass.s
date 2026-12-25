# 存数的地址要等除法，紧跟着的取数正好读同一个地方
        la    s0, v
        li    a0, 100
        li    a1, 25
        div   t0, a0, a1       # 34 个周期以后才知道是 4
        add   t0, t0, s0
        sw    a1, 0(t0)        # 写到 v + 4
        lw    a2, 4(s0)        # 读的也是 v + 4：要的是 25，不是原来的 2
        ebreak

        .data
v:      .word 1, 2
