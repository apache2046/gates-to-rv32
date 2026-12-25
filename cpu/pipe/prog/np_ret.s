# 函数体里一上来就用 ra：最短的函数只有一条 ret
        addi  a0, zero, 20
        jal   nothing
        addi  a0, a0, 1
        jal   nothing
        addi  a0, a0, 1        # a0 = 22
        ebreak
nothing: ret
