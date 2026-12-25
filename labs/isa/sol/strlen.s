# 字符串的长度
#   int strlen(char *s)         a0 = 字符串的地址；返回值放在 a0

main:   li    sp, 0x1000
        la    a0, text
        jal   strlen
        ebreak

strlen: mv    t0, a0           # t0：当前位置；a0 留着开头的地址
next:   lbu   t1, 0(t0)
        beqz  t1, done
        addi  t0, t0, 1        # 字符是 1 个字节，每次加 1
        j     next
done:   sub   a0, t0, a0       # 长度 = 停下的地址 − 开头的地址
        ret

        .data
text:   .asciz "Hello, RV32!"
