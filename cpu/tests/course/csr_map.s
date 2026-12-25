# CSR 测试：哪些存在、哪些位写得进去。约定见 irq_clint.s。
#
#   第 2 项   M 态：4096 个编号逐个读一遍，该有的读得到，不该有的引发非法指令异常（mtval = 机器码）
#   第 3 项   U 态，mcounteren = 0：一个也读不到
#   第 4 项   U 态，mcounteren = 5：只有 cycle、instret（和高半）读得到
#   第 5 项   各个寄存器写全 1、写全 0，读回来的应当是规定的值
#   第 6 项   写只读的 CSR：非法指令；csrrs / csrrc 配 x0 只读不写，不算
# 要逐个试编号，只能边跑边改指令：把 csrrs a0, 编号, x0 写进 slot，执行 fence.i，再跳过去。
        .equ    FINISHER, 0x00100000

_start: la      t0, handler
        csrw    mtvec, t0
        csrw    mie, zero
        la      s0, slot
        li      s7, 0                           # 1：handler 遇到 ecall 时回到 s6

        # ---- 2
        li      gp, 2
        la      s1, machine_list
        csrr    t0, misa
        srli    t0, t0, 20
        andi    t0, t0, 1
        bnez    t0, 1f
        la      s1, machine_only_list           # 没有用户态：也就没有 mcounteren 和 menvcfg
1:      call    try_all

        # ---- 3、4：到用户态里再来两遍
        csrr    t0, misa
        srli    t0, t0, 20
        andi    t0, t0, 1
        beqz    t0, no_user
        li      gp, 3
        csrwi   mcounteren, 0
        la      s1, empty_list
        call    user_try_all
        li      gp, 4
        csrwi   mcounteren, 5
        la      s1, user_list
        call    user_try_all

        # ---- 5：写全 1、写全 0。表里每行：写进去的数；三条指令写、读、比
        li      gp, 5
        li      t1, -1
        csrw    mstatus, t1
        csrr    t2, mstatus
        csrw    mstatus, zero
        li      t3, 0x00221888                  # TW MPRV MPP MPIE MIE
        bne     t2, t3, fail
        csrr    t2, mstatus
        bnez    t2, fail                        # MPP 也能写成 00
        li      t1, 0x0800                      # MPP = 01：没有 S 态，得到 U
        csrw    mstatus, t1
        csrr    t2, mstatus
        bnez    t2, fail
        li      t1, 0x1000                      # MPP = 10：保留的编码，得到 U
        csrw    mstatus, t1
        csrr    t2, mstatus
        bnez    t2, fail
        csrw    mcounteren, t1
        csrr    t2, mcounteren
        bnez    t2, fail
        li      t1, -1
        csrw    mcounteren, t1
        csrr    t2, mcounteren
        li      t3, 7
        bne     t2, t3, fail
        csrw    menvcfg, t1
        csrr    t2, menvcfg
        bnez    t2, fail
        j       1f
no_user:
        li      gp, 5
        li      t1, 0                           # 没有用户态：MPP 永远是 11
        csrw    mstatus, t1
        csrr    t2, mstatus
        li      t3, 0x1800
        bne     t2, t3, fail
1:      li      t1, -1
        csrw    mie, t1
        csrr    t2, mie
        csrw    mie, zero
        li      t3, 0x888
        bne     t2, t3, fail
        csrr    t3, mip                         # mip 的三个位都是只读的
        csrw    mip, t1
        csrr    t2, mip
        bne     t2, t3, fail
        csrr    t4, mtvec
        csrw    mtvec, t1                       # 在这两条指令之间不能有异常
        csrr    t2, mtvec
        csrw    mtvec, t4
        li      t3, 0xFFFFFFFD                  # 位 1 固定是 0
        bne     t2, t3, fail
        csrw    mscratch, t1
        csrr    t2, mscratch
        bne     t2, t1, fail
        csrw    mcause, t1
        csrr    t2, mcause
        bne     t2, t1, fail
        csrw    mtval, t1
        csrr    t2, mtval
        bne     t2, t1, fail
        csrw    mepc, t1                        # 位 0 固定是 0；没有压缩指令时位 1 也是
        csrr    t2, mepc
        csrr    t3, misa
        andi    t3, t3, 4
        srli    t3, t3, 1                       # 有 C：2，没有：0
        addi    t3, t3, -4                      # 有 C：-2，没有：-4
        bne     t2, t3, fail
        csrw    mstatush, t1
        csrr    t2, mstatush
        bnez    t2, fail
        csrw    0xB03, t1                       # mhpmcounter3、mhpmevent31：读出固定是 0
        csrr    t2, 0xB03
        bnez    t2, fail
        csrw    0x33F, t1
        csrr    t2, 0x33F
        bnez    t2, fail
        csrr    t3, misa                        # misa 写不进去
        csrw    misa, zero
        csrr    t2, misa
        bne     t2, t3, fail
        li      t1, 0x12345678                  # 64 位计数器的两半分开写
        csrw    mcycleh, t1
        csrr    t2, mcycleh
        bne     t2, t1, fail
        csrw    mcycleh, zero
        csrw    minstreth, t1
        csrw    minstret, t1
        csrr    t2, minstret                    # 写进去的数，就是下一条指令读到的数
        bne     t2, t1, fail
        csrr    t2, minstreth
        bne     t2, t1, fail

        # ---- 6
        li      gp, 6
        li      s4, 0
        csrrs   a0, mhartid, zero
        csrrc   a0, cycle, zero
        csrrsi  a0, mvendorid, 0
        csrrci  a0, instret, 0
        bnez    s4, fail
        csrrw   a0, mhartid, zero               # 写 0 也是写
        addi    s4, s4, -1
        bnez    s4, fail
        csrrs   a0, cycle, t1
        addi    s4, s4, -1
        bnez    s4, fail
        csrrwi  zero, time, 0
        addi    s4, s4, -1
        bnez    s4, fail
        csrrci  a0, mconfigptr, 1
        addi    s4, s4, -1
        bnez    s4, fail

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

# ---- 逐个试 0 – 4095；s1 指向应当存在的区间表（起、止；以 -1 结束）
try_all:
        mv      s5, ra
        li      s2, 0
        li      s8, 4096
        li      s3, 0x00002573                  # csrrs a0, 0, x0
1:      slli    t1, s2, 20
        or      t1, t1, s3
        sw      t1, 0(s0)
        fence.i
        li      s4, 0                           # handler 遇到非法指令会把它加 1
        jalr    ra, s0, 0
        lw      t1, 0(s1)                       # 应当存在吗？
        bltu    s2, t1, 2f
        lw      t2, 4(s1)
        bnez    s4, fail                        # 应当存在，却引发了异常
        bne     s2, t2, 3f
        addi    s1, s1, 8                       # 这个区间完了
        j       3f
2:      addi    s4, s4, -1
        bnez    s4, fail                        # 不应当存在，却读到了
3:      addi    s2, s2, 1
        bne     s2, s8, 1b
        jr      s5

user_try_all:                                   # 在用户态里执行 try_all，再用 ecall 回来
        mv      s6, ra
        li      s7, 1
        li      t0, 0x1800
        csrc    mstatus, t0
        la      t0, 1f
        csrw    mepc, t0
        mret
1:      call    try_all
        ecall

        .align  2
handler:
        csrr    t5, mcause
        li      t6, 2
        beq     t5, t6, 1f
        li      t6, 8                           # 用户态的 ecall：带着 M 态回到 s6
        bne     t5, t6, fail
        beqz    s7, fail
        li      t5, 0x1800
        csrs    mstatus, t5
        csrw    mepc, s6
        mret
1:      csrr    t5, mepc                        # 非法指令：mtval 应当是它的机器码
        lw      t6, 0(t5)
        addi    t5, t5, 4
        csrw    mepc, t5
        csrr    t5, mtval
        bne     t5, t6, fail
        addi    s4, s4, 1
        mret

        .align  2
machine_list:
        .word   0x300, 0x301, 0x304, 0x306, 0x30A, 0x30A, 0x310, 0x310, 0x323, 0x33F, 0x340, 0x344
        .word   0xB00, 0xB00, 0xB02, 0xB1F, 0xB80, 0xB80, 0xB82, 0xB9F, 0xC00, 0xC02, 0xC80, 0xC82
        .word   0xF11, 0xF15, -1, -1
machine_only_list:
        .word   0x300, 0x301, 0x304, 0x305, 0x310, 0x310, 0x323, 0x33F, 0x340, 0x344
        .word   0xB00, 0xB00, 0xB02, 0xB1F, 0xB80, 0xB80, 0xB82, 0xB9F, 0xC00, 0xC02, 0xC80, 0xC82
        .word   0xF11, 0xF15, -1, -1
user_list:
        .word   0xC00, 0xC00, 0xC02, 0xC02, 0xC80, 0xC80, 0xC82, 0xC82
empty_list:
        .word   -1, -1

        .align  6
slot:   nop
        ret
        .align  6
