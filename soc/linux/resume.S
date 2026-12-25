# resume.S：从 checkpoint 接着跑。checkpoint 是某一刻整个 RAM 的内容，RAM 里带着这段代码和一张表（lab.cpp 填写）。
# 它把设备、CSR、31 个寄存器一样一样放回原来的值，最后一条 mret 同时恢复特权级、中断开关和 pc，
# 于是处理器从被存下来的那一条接着往下走，内核察觉不到自己换过地方。
#
# 表里每一项是一个字：
#     0 – 1    内核开头被借走的 8 个字节
#     2 – 9    mstatus mepc mie mtvec mscratch mcause mtval mcounteren
#     10       设备的写操作有几个
#     11 – 41  x1 – x31
#     42 起    设备的写操作，每个三项：地址、数、几个字节（1 或 4）
    .option norvc
    .option norelax
    .section .resume, "ax"
    .globl  resume
resume:
    la      s0, state
    li      t0, 0x80000000                      # 和 boot.S 一样，先还回借走的 8 个字节
    lw      t1, 0(s0)
    lw      t2, 4(s0)
    sw      t1, 0(t0)
    sw      t2, 4(t0)
    fence.i

    lw      s2, 4*10(s0)                        # 设备：照着表一个一个写。定时器排在最后，时间就几乎没有走掉
    addi    s1, s0, 4*42
next:
    beqz    s2, csrs
    lw      t0, 0(s1)
    lw      t1, 4(s1)
    lw      t2, 8(s1)
    addi    s1, s1, 12
    addi    s2, s2, -1
    addi    t2, t2, -1
    beqz    t2, byte
    sw      t1, 0(t0)
    j       next
byte:
    sb      t1, 0(t0)
    j       next

csrs:
    lw      t0, 4*2(s0)
    csrw    mstatus, t0                         # MPIE、MPP 里放的是 mret 之后要变成的样子
    lw      t0, 4*3(s0)
    csrw    mepc, t0
    lw      t0, 4*5(s0)
    csrw    mtvec, t0
    lw      t0, 4*6(s0)
    csrw    mscratch, t0
    lw      t0, 4*7(s0)
    csrw    mcause, t0
    lw      t0, 4*8(s0)
    csrw    mtval, t0
    lw      t0, 4*9(s0)
    csrw    mcounteren, t0
    lw      t0, 4*4(s0)
    csrw    mie, t0

    .irp    n, 1,2,3,4,5,6,7,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31
    lw      x\n, 4*(10 + \n)(s0)
    .endr
    lw      s0, 4*(10 + 8)(s0)                  # s0（x8）一直指着这张表，最后才轮到它
    mret

    .org    0x200                               # 表固定在第 0x200 个字节，lab.cpp 照这个位置填；代码要是长过了头，汇编器会报错
state:
    .space  4*(42 + 3*80)
