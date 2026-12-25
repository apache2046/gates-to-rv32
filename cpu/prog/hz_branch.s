# 控制 hazard：分支在 EX 段才知道成立不成立，这时紧跟在它后面的两条指令已经进了流水线
        li    a0, 0
        li    t0, 1
        nop
        nop
        nop
        beq   t0, t0, over     # 一定成立
        addi  a0, a0, 1        # 不该执行
        addi  a0, a0, 2        # 不该执行
        addi  a0, a0, 4        # 不该执行（分支改向时它还没被取进来）
over:   addi  a1, a0, 100      # a0 应当还是 0，所以 a1 = 100
        ebreak
