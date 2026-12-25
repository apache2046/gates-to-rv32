# 调用一次函数再回来
        li    a0, 5
        jal   twice
        addi  a1, a0, 1        # 应得 11
        ebreak
twice:  add   a0, a0, a0       # 应得 10
        ret
