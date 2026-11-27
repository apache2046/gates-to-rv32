# 往串口写一个字符串。
# 串口的发送寄存器在地址 0x1000_0000：往那里写一个字节，就发出一个字符。
        li    t0, 0x10000000   # t0 = 串口的地址
        la    t1, msg          # t1 = 字符串的地址
next:   lbu   t2, 0(t1)        # 取一个字符
        beqz  t2, done         # 遇到 0 就结束
        sb    t2, 0(t0)        # 写到串口
        addi  t1, t1, 1        # 下一个字符
        j     next
done:   li    a0, 0
        ebreak

        .data
msg:    .asciz "Hello, RV32I!\n"
