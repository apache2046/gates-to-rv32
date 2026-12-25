# 1 + 2 + … + 10
        set r0, 10
        set r1, 0
        set r2, 0
        set r3, 1
loop:   add r2, r2, r1      # 加进和里
        add r1, r1, r3      # 下一个数
        jne r1, loop
        out r2
stop:   jne r3, stop
