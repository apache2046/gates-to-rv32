# 主程序做 8 次除法，同时有中断不停地来。handler 只数一数来了几次
        la    t0, handler
        csrw  mtvec, t0
        li    t0, 0x80         # mie.MTIE：允许定时器中断
        csrw  mie, t0
        csrsi mstatus, 8       # mstatus.MIE：总开关
        li    s11, 0
        li    a0, 8
        li    a1, 1000
        li    a2, 7
loop:   div   a3, a1, a2       # 142
        addi  a0, a0, -1
        bnez  a0, loop
        ebreak

        .balign 4
handler:
        addi  s11, s11, 1
        mret
