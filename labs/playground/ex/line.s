# 练习 1　算出 5 × x + 7，放进 a0。不许用乘法指令
        la    t1, x
        lw    t0, 0(t1)        # t0 = x
        # 从这里往下写

        ebreak

        .data
x:      .word 3                # 检查时会换成别的数，标号不要删
