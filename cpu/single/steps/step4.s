# 第四步的小测试：六条分支。往回跳的那一条组成一个循环：把 1 到 4 加起来
        addi  a0, zero, 0      # a0：累加和
        addi  t0, zero, 1      # t0：当前要加的数
        addi  t1, zero, 4      # t1：上限
loop:   add   a0, a0, t0
        addi  t0, t0, 1
        bge   t1, t0, loop     # t1 >= t0 就回到 loop
        addi  t2, zero, -1     # 有符号是 -1，无符号是最大的数
        beq   t2, a0, bad      # 不成立
        bne   t2, a0, 1f       # 成立
        addi  a1, a1, 1        # 不该执行到这里
1:      blt   t2, t1, 2f       # -1 < 4：成立
        addi  a1, a1, 1
2:      bltu  t2, t1, bad      # 当作无符号数：不成立
        bgeu  t2, t1, 3f       # 成立
        addi  a1, a1, 1
3:      ebreak
bad:    addi  a1, zero, -1
        ebreak
