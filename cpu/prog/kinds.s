# 每一类指令各一条，用来看译码器给出的控制信号（make decode-kinds）。这个程序不是用来运行的。
        add   a0, a1, a2       # R 型：寄存器 ○ 寄存器
        sub   a0, a1, a2
        addi  sp, sp, -16      # I 型：寄存器 ○ 立即数
        srai  t0, t0, 4
        lw    ra, 12(sp)       # 取数
        sw    ra, 12(sp)       # 存数
        beq   a0, a1, skip     # 条件分支
        jal   ra, skip         # 跳转并保存返回地址
        jalr  zero, 0(ra)      # 跳到寄存器里的地址
        lui   a0, 0x12345      # 装入高 20 位
skip:   auipc a0, 0x1          # PC + 高 20 位
        ebreak
