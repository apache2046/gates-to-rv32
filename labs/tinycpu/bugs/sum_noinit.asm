# 1 + 2 + … + 10
        set r0, 10
        set r2, 0
        set r3, 1
loop:   add r1, r1, r3      # 下一个数
        add r2, r2, r1      # 加进和里
        jne r1, loop
        out r2
stop:   jne r3, stop
