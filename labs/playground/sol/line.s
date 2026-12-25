# 练习 1　算出 5 × x + 7，放进 a0。不许用乘法指令
        la    t1, x
        lw    t0, 0(t1)        # t0 = x
        slli  a0, t0, 2        # 左移 2 位就是乘 4
        add   a0, a0, t0       # 4x + x
        addi  a0, a0, 7
        ebreak

        .data
x:      .word 3                # 检查时会换成别的数，标号不要删
