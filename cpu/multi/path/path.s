# 每一类指令各执行一次。网页上的微操作表和“一个周期一个周期地走”，数全部来自这个程序的真实运行（make path）
        lui   s0, 0x1          # s0 = 0x1000，数据放在这里
        addi  a0, zero, 100
        addi  a1, zero, 7
        add   a2, a0, a1       # 107
        sub   a3, a1, a0       # -93，也就是 0xffffffa3
        sw    a3, 8(s0)        # 写整个字
        sb    a1, 9(s0)        # 只改其中一个字节：这个字变成 0xffff07a3
        lw    a5, 8(s0)
        lb    a6, 8(s0)        # 0xa3 补符号位，又是 -93
        blt   a0, a1, skip     # 100 < 7：不成立
        bltu  a0, a3, skip     # 当作无符号数，100 < 0xffffffa3：成立
        ebreak
skip:   auipc t0, 0x2          # t0 = 这条指令的地址 + 0x2000
        jal   ra, leaf
        ebreak
leaf:   jalr  t1, 0(ra)        # 跳回去，同时把自己后面一条的地址记进 t1
