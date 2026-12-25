# 把一个 32 位数写成十六进制，从串口打印出来
        li    s0, 0x10000000   # 串口：写一个字节，就发出一个字符
        li    s1, 0x2026BEEF   # 要打印的数
        li    s2, 28           # 从最高的 4 位开始
digit:  srl   t0, s1, s2       # 把要打印的 4 位移到最低处
        andi  t0, t0, 15       # 只留这 4 位
        li    t1, 10
        blt   t0, t1, put
        addi  t0, t0, 7        # 字符表里 '9' 后面隔 7 个才是 'A'
put:    addi  t0, t0, '0'
        sb    t0, 0(s0)        # 发出去
        addi  s2, s2, -4
        bgez  s2, digit        # 8 个数字都打印完才停
        li    t0, '\n'
        sb    t0, 0(s0)
        ebreak
