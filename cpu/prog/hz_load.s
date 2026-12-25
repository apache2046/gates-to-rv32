# 取数之后马上就用：数据要到 MEM 段的末尾才从存储器出来，forwarding 也来不及
        la    t0, val
        nop
        nop
        lw    t1, 0(t0)        # 从存储器取出 1000
        addi  t2, t1, 2        # 紧挨着就用 t1，应得 1002
        lw    t3, 0(t0)
        sw    t3, 4(t0)        # 紧挨着把刚取到的值存到下一个字
        lw    a0, 4(t0)        # 读回来看看，应得 1000
        ebreak

        .data
val:    .word 1000, 0
