# 写一个不超过 16 条指令的程序：乱序的核要比双发射多花一成以上的周期
        li    a0, 64
loop:   addi  a0, a0, -1
        bnez  a0, loop
        ebreak
