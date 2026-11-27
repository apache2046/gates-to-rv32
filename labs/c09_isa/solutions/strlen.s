# 练习 9.3 参考答案
        la    t0, text         # t0：指向当前字符
        li    a0, 0            # a0：已经数了几个
loop:   lbu   t1, 0(t0)        # 字符是 1 个字节，用 lbu
        beqz  t1, done
        addi  a0, a0, 1
        addi  t0, t0, 1        # 一个字符占 1 个字节
        j     loop
done:   ebreak

        .data
text:   .asciz "Hello, RV32!"
