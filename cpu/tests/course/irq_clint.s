# 中断测试一：定时器中断和软件中断（CLINT）。
# 官方的 riscv-tests 里没有中断，这里补上。不依赖中断到来的确切时刻，任何速度的处理器都能跑。
# 约定和官方测试相同：gp = 正在测第几项；通过时 gp = 1，写关机口 0x5555；失败写 (gp*2+1) << 16 | 0x3333。
#
#   第 2 项   软件中断：开着才进 handler，mcause、mepc、mstatus 都对
#   第 3 项   关着的时候只在 mip 里看得见，打开的那一刻立即进入
#   第 4 项   定时器中断：到点进入，把 mtimecmp 拨远以后 mip 里的请求消失
#   第 5 项   两个一起来：软件中断先于定时器中断
#   第 6 项   向量模式：入口是 基址 + 4 × 编号；异常仍然走基址
#   第 7 项   wfi：mstatus.MIE = 0 也会醒来，但不进 handler
#   第 8 项   用户态里中断总是开着的，不看 mstatus.MIE；返回后还在用户态
#   第 9 项   mret 的那一刻就检查中断：返回后的第一条指令之前进入
        .equ    CLINT, 0x02000000               # msip
        .equ    MTIMECMP, 0x02004000
        .equ    MTIME, 0x0200BFF8
        .equ    FINISHER, 0x00100000
        .equ    MIE, 8                          # mstatus 的位 3
        .equ    MSI, 1 << 3                     # mie / mip 里的位
        .equ    MTI, 1 << 7

_start: la      t0, handler
        csrw    mtvec, t0
        csrw    mie, zero
        csrci   mstatus, MIE
        li      s0, CLINT
        sw      zero, 0(s0)                     # 撤掉可能残留的软件中断
        call    timer_off
        la      s1, log                         # handler 每次把 mcause、mstatus、mepc 记在这里
        call    clear_log

        # ---- 2：软件中断
        li      gp, 2
        li      t0, MSI
        csrw    mie, t0
        csrsi   mstatus, MIE
        li      t0, 1
        sw      t0, 0(s0)                       # 请求；处理器可以晚几条指令才响应
1:      lw      t1, 0(s1)
        beqz    t1, 1b                          # 等 handler 记下来
        li      t2, 0x80000003
        bne     t1, t2, fail
        lw      t1, 4(s1)                       # handler 里看到的 mstatus：MIE = 0，MPIE = 1，MPP = 11
        li      t2, 0x1888
        and     t1, t1, t2
        li      t2, 0x1880
        bne     t1, t2, fail
        csrr    t1, mstatus                     # 回来以后：MIE = 1，MPIE = 1
        andi    t1, t1, 0x88
        li      t2, 0x88
        bne     t1, t2, fail
        lw      t1, 0(s0)                       # handler 已经撤掉了请求
        bnez    t1, fail

        # ---- 3：关着的时候不进去，打开的那一刻进去
        li      gp, 3
        call    clear_log
        csrci   mstatus, MIE
        li      t0, 1
        sw      t0, 0(s0)
1:      csrr    t1, mip                         # 请求看得见……
        andi    t1, t1, MSI
        beqz    t1, 1b
        lw      t1, 0(s1)                       # ……但没有人响应
        bnez    t1, fail
        la      s2, 2f                          # 打开之后的下一条指令就是被打断的那一条
        csrsi   mstatus, MIE
2:      lw      t1, 0(s1)
        beqz    t1, fail
        lw      t1, 8(s1)                       # handler 记下的 mepc
        bne     t1, s2, fail

        # ---- 4：定时器中断
        li      gp, 4
        call    clear_log
        li      t0, MTI
        csrw    mie, t0
        li      a0, 200
        call    timer_in                        # 200 个 tick 以后
1:      lw      t1, 0(s1)
        beqz    t1, 1b
        li      t2, 0x80000007
        bne     t1, t2, fail
        csrr    t1, mip                         # handler 把 mtimecmp 拨远，等请求消失了才返回
        andi    t1, t1, MTI
        bnez    t1, fail

        # ---- 5：两个一起来
        li      gp, 5
        csrci   mstatus, MIE
        call    clear_log
        li      t0, MSI | MTI
        csrw    mie, t0
        li      a0, 0
        call    timer_in
        li      t0, 1
        sw      t0, 0(s0)
        li      t2, MSI | MTI
1:      csrr    t1, mip                         # 等两个请求都到
        and     t1, t1, t2
        bne     t1, t2, 1b
        csrsi   mstatus, MIE
        nop
        nop
        lw      t1, 0(s1)                       # 先软件，后定时器
        li      t2, 0x80000003
        bne     t1, t2, fail
        lw      t1, 12(s1)
        li      t2, 0x80000007
        bne     t1, t2, fail

        # ---- 6：向量模式
        li      gp, 6
        call    clear_log
        la      t0, vectors
        addi    t0, t0, 1                       # 最低位是 1：向量模式
        csrw    mtvec, t0
        csrr    t1, mtvec
        bne     t0, t1, fail                    # 课程的处理器支持向量模式
        li      s3, 0
        li      t0, 1
        sw      t0, 0(s0)
1:      beqz    s3, 1b
        li      t2, 3                           # 从第 3 个入口进来的
        bne     s3, t2, fail
        li      s3, 0
        li      a0, 0
        call    timer_in
1:      beqz    s3, 1b
        li      t2, 7
        bne     s3, t2, fail
        li      s3, 0
        ecall                                   # 异常走基址，也就是第 0 个入口
        li      t2, 100
        bne     s3, t2, fail
        la      t0, handler
        csrw    mtvec, t0

        # ---- 7：wfi 在 MIE = 0 时也会醒
        li      gp, 7
        csrci   mstatus, MIE
        call    clear_log
        li      a0, 300
        call    timer_in
1:      wfi
        csrr    t1, mip                         # 允许无故醒来：看看是不是真的到点了
        andi    t1, t1, MTI
        beqz    t1, 1b
        lw      t1, 0(s1)                       # 没有进 handler
        bnez    t1, fail
        call    timer_off

        # ---- 8：用户态
        li      gp, 8
        csrr    t0, misa                        # 没有用户态的处理器跳过这一项
        srli    t0, t0, 20
        andi    t0, t0, 1
        beqz    t0, 9f
        call    clear_log
        li      t0, 0x1888                      # MPP = U，MPIE = 0：回到用户态以后 mstatus.MIE = 0
        csrc    mstatus, t0
        la      t0, 1f
        csrw    mepc, t0
        li      t0, 1
        sw      t0, 0(s0)
        mret
1:      lw      t1, 0(s1)                       # 用户态的第一条指令：中断可能就在它之前进来
        beqz    t1, 1b
        li      t2, 0x80000003
        bne     t1, t2, fail
        lw      t1, 4(s1)                       # MPP = 00：来自用户态
        srli    t1, t1, 11
        andi    t1, t1, 3
        bnez    t1, fail
        ecall                                   # 从用户态：handler 记下 8，并让我们留在 M 态
        lw      t1, 12(s1)
        li      t2, 8
        bne     t1, t2, fail

        # ---- 9：mret 立刻检查中断
9:      li      gp, 9
        csrci   mstatus, MIE
        call    clear_log
        li      t0, MSI
        csrw    mie, t0
        li      t0, 1
        sw      t0, 0(s0)
1:      csrr    t1, mip
        andi    t1, t1, MSI
        beqz    t1, 1b
        li      t0, 0x1880                      # MPP = M，MPIE = 1
        csrs    mstatus, t0
        la      s2, 2f
        csrw    mepc, s2
        mret
2:      lw      t1, 8(s1)                       # 被打断的正是返回后的第一条
        bne     t1, s2, fail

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

# ---- 子程序（只用 t3 – t6）
timer_off:                                      # mtimecmp = 最大值，再等 mip 里的请求消失
        li      t5, MTIMECMP
        li      t6, -1
        sw      t6, 4(t5)
        sw      t6, 0(t5)
1:      csrr    t5, mip
        andi    t5, t5, MTI
        bnez    t5, 1b
        ret
timer_in:                                       # mtimecmp = mtime + a0
        li      t5, MTIME
1:      lw      t3, 4(t5)
        lw      t4, 0(t5)
        lw      t6, 4(t5)
        bne     t3, t6, 1b                      # 读两半的中间进了位：重读
        add     a0, a0, t4
        sltu    t4, a0, t4
        add     t3, t3, t4
        li      t5, MTIMECMP
        li      t6, -1
        sw      t6, 0(t5)                       # 先写成最大，免得中途凑出一个太早的时刻
        sw      t3, 4(t5)
        sw      a0, 0(t5)
        ret
clear_log:
        sw      zero, 0(s1)
        sw      zero, 12(s1)
        la      s4, log                         # 下一次记在哪里
        ret

# ---- handler：记三个字 mcause、mstatus、mepc，再撤掉中断的原因，等它从 mip 里消失。只用 t5、t6、s4、s5
        .align  2
handler:
        csrr    s5, mcause
        sw      s5, 0(s4)
        csrr    t5, mstatus
        sw      t5, 4(s4)
        csrr    t5, mepc
        sw      t5, 8(s4)
        addi    s4, s4, 12
        bgez    s5, exception
        andi    s5, s5, 15
        addi    s5, s5, -3
        bnez    s5, timer
soft:   sw      zero, 0(s0)                     # 软件中断
1:      csrr    t5, mip
        andi    t5, t5, MSI
        bnez    t5, 1b
        mret
timer:  li      t5, MTIMECMP                    # 定时器中断：拨到最远
        li      t6, -1
        sw      t6, 4(t5)
        sw      t6, 0(t5)
1:      csrr    t5, mip
        andi    t5, t5, MTI
        bnez    t5, 1b
        mret
exception:                                      # ecall：跳过它，回到 M 态
        addi    t5, t5, 4
        csrw    mepc, t5
        li      t5, 0x1800
        csrs    mstatus, t5
        mret

# ---- 向量表：第 n 个入口给 s3 记下 n，再去撤掉中断
        .align  6
vectors:
        j       vec_exc                         # 0：异常
        j       fail
        j       fail
        j       vec_soft                        # 3
        j       fail
        j       fail
        j       fail
        j       vec_timer                       # 7
        j       fail
        j       fail
        j       fail
        j       fail                            # 11
vec_exc:
        li      s3, 100
        csrr    t5, mepc
        addi    t5, t5, 4
        csrw    mepc, t5
        mret
vec_soft:
        li      s3, 3
        j       soft
vec_timer:
        li      s3, 7
        j       timer

        .data
        .align  2
log:    .zero   64
