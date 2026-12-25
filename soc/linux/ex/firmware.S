# 固件：处理器复位以后，内核之前的那几条指令。映像的样子和 boot.S 一样：
#     0x8000_0000   两条指令，跳到固件；再往后是内核，只有开头 8 个字节被这两条占了，原来的内容存在 borrowed
#     0x8038_0000   固件，然后是设备树，标号 tree
    .option norvc
    .option norelax

    .section .entry, "ax"
    .globl _start
_start:
    lui     t0, %hi(firmware)
    jalr    x0, %lo(firmware)(t0)
    .incbin KERNEL, 8

    .section .firmware, "ax"
firmware:
    # 现在直接跳到 0x80000000，那里仍然是上面的两条指令，于是又回到这里：一个永远出不去的圈子。
    # 要补的有三件事：
    #   一、把 borrowed 里的 8 个字节放回 0x80000000
    #   二、刚写进内存的是指令，让取指那一边也看得到
    #   三、按启动约定准备好 a0 和 a1
    li      t0, 0x80000000
    jr      t0

    .balign 8
borrowed:
    .incbin KERNEL, 0, 8
    .balign 64
tree:
    .incbin TREE
