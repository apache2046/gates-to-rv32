# 嵌套中断：定时器的 handler 要忙一阵子，中途来了一个更急的软件中断。
# NEST = 1 时 handler 自己把总开关重新打开，允许别人插队；NEST = 0 时急的那个只能干等。
# 串口上看得见次序：( 和 ) 是定时器 handler 的头尾，! 是软件中断的 handler
        .equ  MSIP,     0x02000000
        .equ  MTIME,    0x0200BFF8
        .equ  MTIMECMP, 0x02004000
        .equ  UART,     0x10000000
        .equ  NEST,     1

        la    sp, stack_top
        la    t0, handler
        csrw  mtvec, t0
        li    s0, UART
        li    s1, 0                # 主程序等着看它变成 1
        li    t0, MTIME
        lw    t1, 0(t0)
        addi  t1, t1, 60
        li    t0, MTIMECMP
        sw    zero, 4(t0)
        sw    t1, 0(t0)
        li    t0, 0x88
        csrw  mie, t0              # 软件中断、定时器中断都允许
        csrsi mstatus, 8
1:      beqz  s1, 1b
        ebreak

handler:
        addi  sp, sp, -16          # 每一层都在栈上有自己的一格
        sw    t0, 0(sp)
        sw    t1, 4(sp)
        csrr  t0, mepc             # 打开总开关之前，必须先存好这两个：
        sw    t0, 8(sp)            # 再来一次中断，硬件就会改写它们
        csrr  t0, mstatus
        sw    t0, 12(sp)
        csrr  t0, mcause
        andi  t0, t0, 15
        addi  t0, t0, -3
        beqz  t0, soft

timer:
        li    t0, MTIMECMP
        li    t1, -1
        sw    t1, 4(t0)            # 撤掉这一次的请求，免得一打开开关又被自己打断
        li    t0, '('
        sb    t0, 0(s0)
        li    t0, NEST << 3
        csrs  mstatus, t0          # NEST = 1：重新打开总开关
        li    t0, MSIP
        li    t1, 1
        sw    t1, 0(t0)            # 急事来了（这里由自己触发，真实系统里来自外面）
        li    t0, 20
2:      addi  t0, t0, -1           # 剩下的活还要干很久
        bnez  t0, 2b
        li    t0, ')'
        sb    t0, 0(s0)
        li    s1, 1
        csrci mstatus, 8           # 恢复现场之前先关上
        j     leave

soft:
        li    t0, MSIP
        sw    zero, 0(t0)          # 撤掉请求
        li    t0, '!'
        sb    t0, 0(s0)

leave:
        lw    t0, 12(sp)
        csrw  mstatus, t0
        lw    t0, 8(sp)
        csrw  mepc, t0
        lw    t1, 4(sp)
        lw    t0, 0(sp)
        addi  sp, sp, 16
        mret

        .data
        .zero 64
stack_top:
