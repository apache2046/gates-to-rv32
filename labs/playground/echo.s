# 回显：从串口收字符，小写变大写再发回去；收到句点就停
        li    s0, 0x10000000   # 串口：+0 收发数据，+5 状态
wait:   lbu   t0, 5(s0)
        andi  t0, t0, 1        # 状态的最低位是 1：有字符等着读
        beqz  t0, wait         # 没有就接着问，这叫轮询
        lbu   t1, 0(s0)        # 取走一个字符
        li    t2, 'a'
        blt   t1, t2, send
        li    t2, 'z'
        bgt   t1, t2, send
        addi  t1, t1, -32      # 'a' − 'A' = 32
send:   sb    t1, 0(s0)
        li    t2, '.'
        bne   t1, t2, wait
        ebreak
