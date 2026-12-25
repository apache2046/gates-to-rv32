# 递归：fib(n) = fib(n − 1) + fib(n − 2)，fib(0) = 0，fib(1) = 1
        li    sp, 0x10000
        li    a0, 6
        call  fib              # a0 = fib(6) = 8
        ebreak

fib:    li    t0, 2
        blt   a0, t0, leaf     # n 是 0 或 1：结果就是它自己
        addi  sp, sp, -16
        sw    ra, 12(sp)
        sw    s0, 8(sp)
        sw    s1, 4(sp)
        mv    s0, a0           # s0 = n
        addi  a0, s0, -1
        call  fib
        mv    s1, a0           # s1 = fib(n − 1)
        addi  a0, s0, -2
        call  fib              # a0 = fib(n − 2)
        add   a0, a0, s1
        lw    s1, 4(sp)
        lw    s0, 8(sp)
        lw    ra, 12(sp)
        addi  sp, sp, 16
leaf:   ret
