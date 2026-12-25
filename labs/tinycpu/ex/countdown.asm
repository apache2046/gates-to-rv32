# 倒数：5 4 3 2 1 0。没有 sub 的时候，这件事很别扭
        set r0, 0
        set r1, 5
        set r2, 1
loop:   out r1
        sub r1, r2
        jne r1, loop
        out r1
stop:   jne r2, stop
