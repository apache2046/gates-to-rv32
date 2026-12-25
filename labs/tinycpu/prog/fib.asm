# Fibonacci 数列：1 1 2 3 5 8 13 21，后一个数是前两个的和
        set r0, 13          # r1 走到 13 就停
        set r1, 1
        set r2, 1
loop:   out r1
        out r2
        add r1, r1, r2      # 往前走一个
        add r2, r2, r1      # 再走一个
        jne r1, loop
        out r1
        out r2
stop:   jne r2, stop
