# 12 × 13，转圈加 12 次。寄存器不够用：13 和 1 轮流住在 r1 里，用之前再装一遍
        set r0, 12          # 一共加几次
        set r2, 0           # 积
        set r3, 0           # 已经加了几次
loop:   set r1, 13
        add r2, r2, r1      # 积加上 13
        set r1, 1
        add r3, r3, r1      # 次数加 1
        jne r3, loop
        out r2
stop:   jne r1, stop
