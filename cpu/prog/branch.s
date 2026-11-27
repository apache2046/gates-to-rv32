# 第三组：六条条件分支。每条各走一次“成立”和“不成立”，a0 里每成立一次置一位
        li    a0, 0
        li    t0, -1           # 有符号是 -1，无符号是最大的数
        li    t1, 1
        beq   t0, t0, 1f       # 成立
        ebreak                 # 走到这里说明分支错了
1:      ori   a0, a0, 1
        beq   t0, t1, bad      # 不成立
        bne   t0, t1, 2f       # 成立
        ebreak
2:      ori   a0, a0, 2
        bne   t0, t0, bad      # 不成立
        blt   t0, t1, 3f       # -1 < 1：成立
        ebreak
3:      ori   a0, a0, 4
        blt   t1, t0, bad      # 1 < -1：不成立
        bge   t1, t0, 4f       # 1 >= -1：成立
        ebreak
4:      ori   a0, a0, 8
        bge   t0, t1, bad      # 不成立
        bltu  t1, t0, 5f       # 无符号：1 < 0xFFFFFFFF，成立
        ebreak
5:      ori   a0, a0, 16
        bltu  t0, t1, bad      # 不成立
        bgeu  t0, t1, 6f       # 成立
        ebreak
6:      ori   a0, a0, 32
        bgeu  t1, t0, bad      # 不成立
        li    a1, 5            # 往回跳的分支：数到 0
back:   addi  a1, a1, -1
        bnez  a1, back
        ebreak                 # 正常结束：a0 = 63
bad:    li    a0, -1
        ebreak
