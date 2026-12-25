# 练习 wake 的一种解法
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
        li    t0, 0x88             # ① 第 7 位定时器，第 3 位软件
        csrw  mie, t0
        csrsi mstatus, 8

        li    s0, 4                # 还要被叫醒几次
        la    s2, flag
sleep:
            wfi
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
        la    t0, left             # ② 另记一个倒数的：减到 0 就发一次，再从 3 数起
        lw    t1, 0(t0)
        addi  t1, t1, -1
        sw    t1, 0(t0)
        bnez  t1, leave
        li    t1, 3
        sw    t1, 0(t0)
        li    t0, MSIP             # 请求软件中断。现在总开关关着，它会等到 mret 之后才进来
        li    t1, 1
        sw    t1, 0(t0)
        j     leave

soft:
        li    t0, MSIP             # ③ 先撤掉请求，不然一返回又进来
        sw    zero, 0(t0)
        li    t0, UART
        li    t1, '*'
        sb    t1, 0(t0)
        la    t0, flag
        li    t1, 1
        sw    t1, 0(t0)

leave:
        lw    t1, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret

        .data
ticks:  .word 0
flag:   .word 0
left:   .word 3
        .zero 64
stack_top:
