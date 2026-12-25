# 练习 8　把无符号数 x 用十进制打印到串口，前面不要多余的 0
# 不许用除法指令
        li    s0, 0x10000000   # 往这里写一个字节，就发出一个字符
        la    t0, x
        lw    s1, 0(t0)
        la    s2, powers       # s2：当前这一位的权
        li    s3, 0            # s3：前面打印过非 0 的数字没有
digit:  lw    t0, 0(s2)
        li    t1, 0            # t1：这一位是几
1:      bltu  s1, t0, 2f       # 减得动就减，减了几次就是几
        sub   s1, s1, t0
        addi  t1, t1, 1
        j     1b
2:      or    s3, s3, t1
        li    t2, 1
        beq   t0, t2, put      # 个位一定要打印：x 是 0 时也要有一个 0
        beqz  s3, next         # 还在开头的 0 里
put:    addi  t1, t1, '0'
        sb    t1, 0(s0)
next:   addi  s2, s2, 4
        bne   t0, t2, digit    # 刚做完个位就结束
        ebreak

        .data
x:      .word 2026
powers: .word 1000000000, 100000000, 10000000, 1000000
        .word 100000, 10000, 1000, 100, 10, 1
