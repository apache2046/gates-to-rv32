# 练习 12.1 的一种解法：每条指令要读的寄存器，都保证是至少 4 条指令之前写的。
        li    t0, 3
        li    t1, 4
        nop
        nop
        nop
        add   t2, t0, t1       # t1 是 4 条之前写的
        nop
        nop
        nop
        slli  t3, t2, 2
        nop
        nop
        nop
        addi  a0, t3, 2
        ebreak
