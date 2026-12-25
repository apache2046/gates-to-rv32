# 练习 4　把 text 里的小写字母原地改成大写，别的字符不动。字符串以 0 结尾
        la    t0, text
        # 从这里往下写

        ebreak

        .data
text:   .asciz "hello, RV32"
        .zero 20               # 检查时会放进别的字符串
