# 和 align0.s 只差一条 nop：循环的入口错开了 4 个字节
        li    a0, 32
        nop
        nop
loop:   addi  t0, t0, 1
        addi  t1, t1, 1
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak
