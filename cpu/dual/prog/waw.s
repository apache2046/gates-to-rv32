# 一对里的两条都写 t0。后面的人要的是第二条写的那个值，不管从哪里拿
        li    a0, 0
        li    a1, 0
        nop
        nop
        li    t0, 1            # 这两条是一对
        li    t0, 2
        add   a0, a0, t0       # 紧跟着用：从 MEM 段拿，应得 2
        nop
        nop
        nop
        nop
        nop
        nop
        add   a1, a1, t0       # 隔得很远才用：从寄存器堆读，也应得 2
        ebreak
