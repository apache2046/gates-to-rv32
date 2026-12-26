# stub.S —— flash 里 4 号程序的开头。启动 ROM 把它（几百个字节）装到 0x8000_0000，那正是内核要住的地方，
# 所以它先把自己搬到内存的最后 8 KiB，再由 load.c 把内核从 flash 搬过来。链接的地址就是搬过去以后的地址。
        .section .init, "ax"
        .globl  _start
        .equ    ID, 0x10090000
_start:
        lui     t0, %hi(ID)
        lw      t0, 0x10(t0)            # FEATURES 第 0 位：有没有 CSR、中断和足够的内存
        andi    t0, t0, 1
        beqz    t0, small
        li      t0, 0x80000000
        lui     t1, %hi(_start)         # 要的是搬过去以后的地址，所以不能用 la：la 是从 pc 算起的，给出的是现在的地址
        addi    t1, t1, %lo(_start)
        lui     t2, %hi(__end)
        addi    t2, t2, %lo(__end)
1:      lw      t3, 0(t0)
        sw      t3, 0(t1)
        addi    t0, t0, 4
        addi    t1, t1, 4
        bltu    t1, t2, 1b
        fence.i
        lui     t0, %hi(moved)
        jr      %lo(moved)(t0)
moved:  call    load                    # 搬内核和设备树，返回设备树的地址；内核坏了就不回来
        mv      a1, a0
        fence.i
        li      a0, 0                   # 内核要求：a0 = hart 的编号，a1 = 设备树
        li      t0, 0x80000000
        jr      t0

small:                                  # 变体 F：说一声，回到监控程序。这时还在 0x8000_0000，正好用 la
        la      t1, sorry
        li      t2, 0x10000000          # 串口
3:      lbu     t3, 0(t1)
        beqz    t3, 5f
4:      lbu     t4, 5(t2)               # LSR 第 5 位：可以再发一个
        andi    t4, t4, 0x20
        beqz    t4, 4b
        sb      t3, 0(t2)
        addi    t1, t1, 1
        j       3b
5:      li      t0, 0x1000
        jr      t0
sorry:  .asciz  "Linux needs the big chip: interrupts and 8 MB behind a cache.\n"
        .balign 4
