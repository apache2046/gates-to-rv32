# 把 1 到 10 加起来（同 sum.s），但专门为“朴素”的流水线重排过：
#   * 一条指令要用的寄存器，至少是 4 条指令之前写的：不够就垫 nop
#   * 每条分支后面垫两条 nop：分支成立时，这两条照样会被执行
        li    a0, 0            # a0：累加和
        li    t0, 1            # t0：当前要加的数
        li    t1, 10           # t1：上限
        nop
        nop
loop:   add   a0, a0, t0       # 用到的 t0：第一次是 4 条之前的 li，之后是上一圈的 addi
        addi  t0, t0, 1
        nop
        nop
        nop
        ble   t0, t1, loop     # 用到的 t0 是 4 条之前的 addi 写的
        nop                    # 分支后面的两个“空位”
        nop
        ebreak
