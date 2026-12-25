# 中断测试二：外部中断（PLIC）。中断源是串口的“发送寄存器空”，不需要外面输入任何东西。
# 约定见 irq_clint.s。
#
#   第 2 项   PLIC 里没有打开、或者优先级不高于门槛时，mip.MEIP = 0
#   第 3 项   打开以后 MEIP = 1；关着 mstatus.MIE 时不进 handler
#   第 4 项   外部中断进 handler：mcause = 0x8000000B，claim 读出 10
#   第 5 项   claim 之后请求消失；写回 complete 之前，同一个源不再请求
#   第 6 项   三种中断一起来：外部 > 软件 > 定时器
        .equ    CLINT, 0x02000000
        .equ    MTIMECMP, 0x02004000
        .equ    PLIC, 0x0C000000                # 优先级寄存器：+4 × 源的编号
        .equ    ENABLE, 0x0C002000
        .equ    CONTEXT, 0x0C200000             # +0 门槛，+4 claim / complete
        .equ    UART, 0x10000000
        .equ    FINISHER, 0x00100000
        .equ    SOURCE, 10                      # 串口是第 10 号
        .equ    MIE, 8
        .equ    MSI, 1 << 3
        .equ    MTI, 1 << 7
        .equ    MEI, 1 << 11

_start: la      t0, handler
        csrw    mtvec, t0
        csrci   mstatus, MIE
        li      s0, CLINT
        sw      zero, 0(s0)
        li      s6, MTIMECMP
        li      t0, -1
        sw      t0, 4(s6)
        sw      t0, 0(s6)
        li      s7, CONTEXT
        li      s8, UART
        la      s1, log
        mv      s4, s1
        li      t0, MSI | MTI | MEI
        csrw    mie, t0
        li      s9, MEI

        # ---- 2：一样一样打开，最后一样之前都没有请求
        li      gp, 2
        sb      zero, 1(s8)                     # 串口：先关掉全部中断
        lbu     t0, 2(s8)                       # 读 IIR，清掉残留的“发送空”
        li      t0, 7
        sw      t0, 0(s7)                       # 门槛 7：谁也过不去
        li      t0, 2
        sb      t0, 1(s8)                       # 串口：打开“发送寄存器空”中断，立刻请求
        call    settle
        csrr    t1, mip
        and     t1, t1, s9
        bnez    t1, fail
        li      t0, PLIC + 4 * SOURCE
        li      t1, 3
        sw      t1, 0(t0)                       # 优先级 3
        li      t0, ENABLE
        li      t1, 1 << SOURCE
        sw      t1, 0(t0)
        call    settle
        csrr    t1, mip                         # 门槛还是 7
        and     t1, t1, s9
        bnez    t1, fail
        li      t0, 3
        sw      t0, 0(s7)                       # 门槛等于优先级：还是不行，必须更高
        call    settle
        csrr    t1, mip
        and     t1, t1, s9
        bnez    t1, fail

        # ---- 3：门槛降到 2，请求出现，但 MIE 关着
        li      gp, 3
        li      t0, 2
        sw      t0, 0(s7)
1:      csrr    t1, mip
        and     t1, t1, s9
        beqz    t1, 1b
        lw      t1, 0(s1)
        bnez    t1, fail

        # ---- 4：打开 MIE
        li      gp, 4
        csrsi   mstatus, MIE
        nop
        lw      t1, 0(s1)
        li      t2, 0x8000000B
        bne     t1, t2, fail
        lw      t1, 4(s1)                       # claim 读出的号
        li      t2, SOURCE
        bne     t1, t2, fail

        # ---- 5：claim 与 complete。手工来一遍，不进 handler
        li      gp, 5
        csrci   mstatus, MIE
        sb      zero, 1(s8)
        li      t0, 2
        sb      t0, 1(s8)                       # 再请求一次
1:      csrr    t1, mip
        and     t1, t1, s9
        beqz    t1, 1b
        lw      t1, 4(s7)                       # claim
        li      t2, SOURCE
        bne     t1, t2, fail
        call    settle
        csrr    t1, mip                         # 认领了：不再请求，虽然串口的线还是高的
        and     t1, t1, s9
        bnez    t1, fail
        lw      t1, 4(s7)                       # 再 claim 一次：没有别的了，读出 0
        bnez    t1, fail
        sw      t2, 4(s7)                       # complete：线还是高的，于是又请求
1:      csrr    t1, mip
        and     t1, t1, s9
        beqz    t1, 1b

        # ---- 6：三种一起来
        li      gp, 6
        mv      s4, s1                          # 从头记
        sw      zero, 0(s6)                     # mtimecmp = 0：定时器中断
        sw      zero, 4(s6)
        li      t0, 1
        sw      t0, 0(s0)                       # 软件中断
        li      t2, MSI | MTI | MEI
1:      csrr    t1, mip
        and     t1, t1, t2
        bne     t1, t2, 1b
        csrsi   mstatus, MIE
        nop
        nop
        nop
        lw      t1, 0(s1)
        li      t2, 0x8000000B
        bne     t1, t2, fail
        lw      t1, 8(s1)
        li      t2, 0x80000003
        bne     t1, t2, fail
        lw      t1, 16(s1)
        li      t2, 0x80000007
        bne     t1, t2, fail

pass:   li      gp, 1
        li      a0, 0x5555
        j       1f
fail:   slli    gp, gp, 1
        ori     gp, gp, 1
        slli    a0, gp, 16
        li      t0, 0x3333
        or      a0, a0, t0
1:      li      t0, FINISHER
        sw      a0, 0(t0)
        j       1b

settle: li      t6, 20                          # 给中断线一点传播的时间
1:      addi    t6, t6, -1
        bnez    t6, 1b
        ret

# ---- handler：记两个字（mcause，claim 读出的号），撤掉原因，等它从 mip 里消失。只用 t5、t6、s4、s5
        .align  2
handler:
        csrr    s5, mcause
        sw      s5, 0(s4)
        sw      zero, 4(s4)
        bgez    s5, fail                        # 这里不该有异常
        andi    s5, s5, 15
        li      t5, 11
        bne     s5, t5, 1f
        lw      t6, 4(s7)                       # claim
        sw      t6, 4(s4)
        sb      zero, 1(s8)                     # 关掉串口的中断，线就低了
        lbu     t5, 2(s8)
        sw      t6, 4(s7)                       # complete
        li      t6, MEI
        j       3f
1:      li      t5, 3
        bne     s5, t5, 2f
        sw      zero, 0(s0)
        li      t6, MSI
        j       3f
2:      li      t5, -1
        sw      t5, 4(s6)
        sw      t5, 0(s6)
        li      t6, MTI
3:      csrr    t5, mip
        and     t5, t5, t6
        bnez    t5, 3b
        addi    s4, s4, 8
        mret

        .data
        .align  2
log:    .zero   64
