# 3 6 9 12 15：每圈加 3，加到 15 为止
        set r0, 15
        set r1, 0
        set r2, 3
loop:   add r1, r1, r2
        out r1
        jne r1, loop
stop:   jne r2, stop
