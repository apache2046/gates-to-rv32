# 练习 4　把 text 里的小写字母原地改成大写，别的字符不动。字符串以 0 结尾
        la    t0, text
next:   lbu   t1, 0(t0)
        beqz  t1, done
        li    t2, 'a'
        bltu  t1, t2, skip     # 比 'a' 小，不是小写字母
        li    t2, 'z'
        bgtu  t1, t2, skip     # 比 'z' 大，也不是
        addi  t1, t1, -32
        sb    t1, 0(t0)        # 只写回这一个字节
skip:   addi  t0, t0, 1
        j     next
done:   ebreak

        .data
text:   .asciz "hello, RV32"
        .zero 20               # 检查时会放进别的字符串
