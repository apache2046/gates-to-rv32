# 每一次的地址都不靠上一次取回来的数：几十条取数可以同时在外面等
        li    a1, 0x4000
        li    a0, 40
        li    s0, 0
loop:   lw    t0, 0(a1)
        addi  a1, a1, 4
        add   s0, s0, t0
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak
