# 练习 wake：把慢活往后推。定时器的 handler 只做最急的一点事，就去发一个软件中断；慢活由软件中断的 handler 去做。
#   定时器中断：每次把 ticks 加 1；ticks 是 3 的倍数时，请求一次软件中断
#   软件中断：  往串口打一个 *，把 flag 写成 1，叫醒主程序
#   主程序：    睡（wfi），醒了看 flag；一共被叫醒 4 次就停机
# 要补的有三处，都标着 TODO。正确时串口上正好是 ****，停机时 ticks（在 s1 里）是 12。
        .equ  MSIP,     0x02000000 # 写 1：请求软件中断；写 0：撤掉
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000
        .equ  UART,     0x10000000
        .equ  PERIOD,   150

        la    sp, stack_top
        la    t0, handler
        csrw  mtvec, t0
        li    t0, MTIME
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        li    t0, MTIMECMP
        sw    zero, 4(t0)
        sw    t1, 0(t0)
        # TODO ①：定时器中断之外，还要允许软件中断
        li    t0, 0x80
        csrw  mie, t0
        csrsi mstatus, 8

        li    s0, 4                # 还要被叫醒几次
        la    s2, flag
sleep:
            wfi                    # 有中断来才往下走（也可能无缘无故醒来，所以醒了要看 flag）
            lw    t0, 0(s2)
            beqz  t0, sleep
            sw    zero, 0(s2)
            addi  s0, s0, -1
            bnez  s0, sleep
        csrci mstatus, 8
        la    t0, ticks
        lw    s1, 0(t0)
        ebreak

handler:
        addi  sp, sp, -16
        sw    t0, 0(sp)
        sw    t1, 4(sp)
        csrr  t0, mcause
        andi  t0, t0, 15
        addi  t0, t0, -7
        bnez  t0, soft

timer:
        li    t0, MTIMECMP         # 约下一次
        lw    t1, 0(t0)
        addi  t1, t1, PERIOD
        sw    t1, 0(t0)
        la    t0, ticks
        lw    t1, 0(t0)
        addi  t1, t1, 1
        sw    t1, 0(t0)
        # TODO ②：ticks 是 3 的倍数时，请求软件中断（没有除法指令，想想怎样判断）
        j     leave

soft:
        # TODO ③：撤掉请求，打一个 *，把 flag 写成 1

leave:
        lw    t1, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret

        .data
ticks:  .word 0
flag:   .word 0
left:   .word 3                    # 给 ② 用：离下一个 3 的倍数还差几次。不想用也可以不用
        .zero 64
stack_top:
