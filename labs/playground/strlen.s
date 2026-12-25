# 字符串的长度：从头往后数，遇到 0 就停
        la    a0, text
        call  strlen           # 参数和结果都放在 a0
        ebreak

strlen: mv    t0, a0           # t0：往后走的指针，a0 留着开头的地址
next:   lbu   t1, 0(t0)        # 取一个字节
        beqz  t1, done         # 是 0，到头了
        addi  t0, t0, 1        # 一个字符占 1 个字节，地址加 1
        j     next
done:   sub   a0, t0, a0       # 长度 = 末尾的地址 − 开头的地址
        ret

        .data
text:   .asciz "RV32 自学"
