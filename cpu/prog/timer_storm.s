# 练习 14.2：中断来得比处理程序还快。
# 定时器中断：主程序只管数数，每隔 PERIOD 个周期被打断一次。
# 处理程序往串口打一个点，再和定时器约好下一次。打断满 5 次，主程序结束
        .equ  TIMER,  0x20000000   # +0 mtime（现在的时间），+8 mtimecmp（到这个时间就请求中断）
        .equ  UART,   0x10000000
        .equ  PERIOD, 5            # 和 timer.s 只差这一个数

        la    t0, handler
        csrw  mtvec, t0
        li    s0, TIMER
        lw    t1, 0(s0)            # 现在的时间
        addi  t1, t1, PERIOD
        sw    zero, 12(s0)
        sw    t1, 8(s0)            # mtimecmp = 现在 + PERIOD
        li    t0, 0x80
        csrw  mie, t0              # 允许定时器中断（MTIE）
        csrsi mstatus, 8           # 打开总开关（MIE）
        li    a0, 0                # a0：主程序数的数
        li    s1, 0                # s1：被打断了几次
        li    t2, 5
loop:
            addi  a0, a0, 1
            blt   s1, t2, loop
        ebreak

handler:                           # 只用 t3、t4：主程序不碰它们，省去了保存和恢复
        li    t3, UART
        li    t4, '.'
        sb    t4, 0(t3)
        li    t3, TIMER
        lw    t4, 8(t3)
        addi  t4, t4, PERIOD
        sw    t4, 8(t3)            # 约下一次；mtimecmp 变大的同时，这一次的中断请求也就撤掉了
        addi  s1, s1, 1
        mret
