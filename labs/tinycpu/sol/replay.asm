# 平方数：1 4 9 16 25。从 1 开始的连续奇数，加到第几个，就是几的平方
        set r0, 11          # 奇数走到 11 就停
        set r1, 1           # 奇数
        set r2, 0           # 平方
        set r3, 2           # 奇数每次加 2
loop:   add r2, r2, r1
        out r2
        add r1, r1, r3
        jne r1, loop
stop:   jne r3, stop
