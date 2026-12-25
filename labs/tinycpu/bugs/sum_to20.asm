# 1 + 2 + … + 20：只改了 sum.asm 的第一行
        set r0, 20
        set r1, 0
        set r2, 0
        set r3, 1
loop:   add r1, r1, r3
        add r2, r2, r1
        jne r1, loop
        out r2
stop:   jne r3, stop
