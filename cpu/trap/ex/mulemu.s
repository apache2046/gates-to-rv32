# 练习 mulemu：处理器没有乘法指令，却要让用到 mul 的程序照样跑对。
# mul 在 core_trap 上是非法指令，会引发异常。handler 认出它，用软件算出乘积，写进它的目的寄存器，再回到下一条，
# 主程序完全察觉不到。操作系统就是这样让老处理器运行新指令的。
#
# mul rd, rs1, rs2 的机器码：   0000001 rs2 rs1 000 rd 0110011
# 规矩：· 只认 mul；别的非法指令一律跳到 give_up
#       · 除了 rd，所有的寄存器（包括 sp）回去时都和进来时一样；rd 是 x0 时什么也不改
#       · 两个源寄存器可以是任何一个，包括 sp 和刚被 handler 用过的那些
# 检查时会换上别的主程序，所以只有 handler: 以下的部分算数。
        la    sp, stack_top
        la    t0, handler
        csrw  mtvec, t0
        li    a0, 1234
        li    a1, 5678
        mul   a2, a0, a1           # a2 = 7006652
        li    a3, -3
        mul   a3, a3, a2           # a3 = -21019956
        ebreak

handler:
        # 提示用的框架：把全部寄存器存进 frame，第 n 个寄存器放在 frame + 4n。
        # 这样“第 rs1 号寄存器的值”就变成了“frame 里的第 rs1 个字”，可以用算出来的地址去取
        csrw  mscratch, t0         # t0 先寄存在这里，腾出一个寄存器来放 frame 的地址
        la    t0, frame
        sw    x1,   4(t0)
        sw    x2,   8(t0)
        # TODO：存完其余的（别忘了 mscratch 里的那一个），认出 mul，取出两个操作数，算，写回 frame，
        #       把 mepc 加 4，最后从 frame 里取回全部寄存器
        j     give_up

give_up:
        ebreak

        .data
        .align 2
frame:  .zero 128
        .zero 64
stack_top:
