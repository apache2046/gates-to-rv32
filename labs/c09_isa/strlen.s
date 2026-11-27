# 练习 9.3：数一数字符串里有多少个字符（不算结尾的 0），结果放在 a0
        la    t0, text         # t0：指向当前字符
        li    a0, 0            # a0：已经数了几个
        # TODO
        ebreak

        .data
text:   .asciz "Hello, RV32!"
