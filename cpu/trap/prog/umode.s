# 用户态（U）：权限更小的一级。core_trap 只有 M 态，这个程序在模拟器上跑：
#     make iss-umode MAP=platform ISA=rv32iu_zicsr
        .equ  UART,     0x10000000
        .equ  FINISHER, 0x00100000
        .equ  MPP,      0x1800     # mstatus 的第 12:11 位：进 trap 之前是哪一级。00 = U，11 = M

        la    t0, handler
        csrw  mtvec, t0
        la    t0, user
        csrw  mepc, t0
        li    t0, MPP
        csrc  mstatus, t0          # MPP = 00
        mret                       # “返回”到一个从没去过的地方，同时降到 U 态

user:                              # ── 从这里起在 U 态 ──
        li    a7, 1                # 1 号服务：打印 a0 里的字符
        li    a0, 'A'
        ecall
        csrr  a1, mstatus          # 想看机器的状态：不许，非法指令
        li    t5, UART             # 想绕开内核，直接写串口
        li    t6, '!'
        sb    t6, 0(t5)            # 居然写进去了：特权级管 CSR，不管地址。管地址的是 PMP，这里没有
        li    a7, 2                # 2 号服务：结束程序
        ecall

handler:                           # ── 一进 trap 就是 M 态 ──
        csrr  t0, mcause
        li    t1, 8
        beq   t0, t1, service      # 8：来自 U 态的 ecall
        j     skip                 # 其余的（这里只有非法指令）：跳过那条指令
service:
        li    t1, 2
        beq   a7, t1, finish
        li    t1, UART
        sb    a0, 0(t1)            # 替它碰设备
skip:
        csrr  t0, mepc
        addi  t0, t0, 4
        csrw  mepc, t0
        mret                       # MPP 还是 00：回到 U 态
finish:
        li    t0, FINISHER
        li    t1, 0x5555
        sw    t1, 0(t0)
