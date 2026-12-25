# 练习：字符串的长度
#   int strlen(char *s)         a0 = 字符串的地址；返回值放在 a0
# 字符串以一个值为 0 的字节结尾，这个字节不算在长度里。

main:   li    sp, 0x1000       # 试跑：make try-strlen
        la    a0, text
        jal   strlen
        ebreak                 # a0 应当是 12

strlen: li    t0, 0            # t0：数到了几个
        # TODO：一个字节一个字节地读，读到 0 就停

        mv    a0, t0
        ret

        .data
text:   .asciz "Hello, RV32!"
