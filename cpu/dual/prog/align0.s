# 四条指令的循环转 32 圈，入口的地址是 8 的倍数
        li    a0, 32
        nop
loop:   addi  t0, t0, 1
        addi  t1, t1, 1
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak
