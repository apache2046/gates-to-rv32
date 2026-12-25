# boot.S：内核之前的那一小段代码（固件）。它和内核、设备树一起拼成一个映像，装进 RAM：
#
#     0x8000_0000   两条指令，跳到固件；再往后是内核，只有开头 8 个字节被这两条占了
#     0x8038_0000   固件，被占掉的那 8 个字节，设备树
#
# 处理器复位以后从 0x8000_0000 取第一条指令，内核偏偏也规定要从 0x8000_0000 放起。
# 办法是先借后还：固件的第一件事，就是把内核开头的 8 个字节放回去。
    .option norvc                               # 不用压缩指令：开头那两条要正好是 8 个字节
    .option norelax

    .section .entry, "ax"
    .globl _start
_start:
    lui     t0, %hi(firmware)
    jalr    x0, %lo(firmware)(t0)
    .incbin KERNEL, 8                           # 内核，从第 8 个字节起

    .section .firmware, "ax"
firmware:
    li      t0, 0x80000000
    lw      t1, borrowed                        # 一、还回那 8 个字节
    lw      t2, borrowed + 4
    sw      t1, 0(t0)
    sw      t2, 4(t0)
    fence.i                                     # 刚才写进内存的是指令，要让取指那一边看到
    csrr    a0, mhartid                         # 二、内核要求：a0 = hart 的编号
    la      a1, tree                            #                a1 = 设备树的地址
    jr      t0                                  # 三、进入内核，不再回来

    .balign 8
borrowed:
    .incbin KERNEL, 0, 8
    .balign 64
tree:
    .incbin TREE
