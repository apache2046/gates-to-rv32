# 启动 ROM 的开头。复位以后的第一条指令在 0x1000；后面两个是给别的程序跳进来用的入口（见 lib/g1.h）。
#
# 这份代码在两种芯片上都跑。变体 F 的处理器只有 RV32I，遇到 csrw、fence.i 会停住不动，所以先看铭牌，有才用。
        .section .init, "ax"
        .globl  _start
        .equ    ID, 0x10090000
        .equ    STACK, 0x0c
        .equ    FEATURES, 0x10

_start: j       reset                   # 0x1000
        j       run_flash               # 0x1004：a0 = 程序在 flash 里的位置
        j       run_serial              # 0x1008

# 每个入口都从这里开始：栈放到铭牌说的地方。变体 F 是 RAM 的最高处，变体 C 是片上 RAM
        .macro  prepare
        lui     s0, %hi(ID)
        lw      sp, STACK(s0)
        lw      s1, FEATURES(s0)
        andi    s1, s1, 1
        beqz    s1, 1f
        la      t0, trouble
        csrw    mtvec, t0               # 出了异常有人管
1:
        .endm

reset:
        prepare
        call    boot                    # 返回要跳过去的地址
        j       go

run_flash:
        mv      s2, a0
        prepare
        mv      a0, s2
        call    flash_boot
        j       go

run_serial:
        prepare
        call    serial_boot

go:     beqz    s1, 1f
        fence.i                         # 刚写进内存的是指令：D-cache 写回去，I-cache 忘掉旧的
1:      jr      a0

        .balign 4
trouble:                                # 只有变体 C 会来：说清楚是什么异常，然后等人从串口送一个好的来
        lui     s0, %hi(ID)
        lw      sp, STACK(s0)
        li      s1, 1
        csrr    a0, mcause
        csrr    a1, mepc
        csrr    a2, mtval
        call    report
        j       run_serial
