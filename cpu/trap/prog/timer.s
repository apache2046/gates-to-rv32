# 定时器中断：主程序只管数数，每隔 PERIOD 个周期被打断一次。
# handler 往串口打一个点，再和定时器约好下一次。打断满 5 次，主程序结束
        .equ  MTIME,    0x0200BFF8 # 现在的时间，每个周期加 1（64 位，这里只用低 32 位）
        .equ  MTIMECMP, 0x02004000 # 到这个时间就请求中断
        .equ  UART,     0x10000000
        .equ  PERIOD,   50

        la    t0, handler
        csrw  mtvec, t0
        li    a0, 0                # a0：主程序数的数
        li    s1, 0                # s1：被打断了几次。handler 要用它，所以要在开中断之前准备好
        li    t2, 5
        li    t1, MTIME
        lw    t1, 0(t1)
        addi  t1, t1, PERIOD
        li    s0, MTIMECMP
        sw    zero, 4(s0)          # 高 32 位
        sw    t1, 0(s0)            # mtimecmp = 现在 + PERIOD
        li    t0, 0x80
        csrw  mie, t0              # 第一道开关：允许定时器中断（MTIE）
        csrsi mstatus, 8           # 第二道，总开关（MIE）。从这里起随时会被打断
loop:
            addi  a0, a0, 1
            blt   s1, t2, loop
        ebreak

handler:                           # 只用 t3、t4：主程序不碰它们，所以不必保存
        li    t3, UART
        li    t4, '.'
        sb    t4, 0(t3)
        li    t3, MTIMECMP
        lw    t4, 0(t3)
        addi  t4, t4, PERIOD
        sw    t4, 0(t3)            # 约下一次。mtimecmp 变大，这一次的请求也就撤掉了
        addi  s1, s1, 1
        mret
