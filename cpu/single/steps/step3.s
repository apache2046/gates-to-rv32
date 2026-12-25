# 第三步的小测试：八条访存指令
        addi  t0, zero, 0x200  # 数据放在 0x200 开始的地方
        addi  t1, zero, -1
        sw    t1, 0(t0)        # 先把这个字写成全 1，好看清后面改了哪几个字节
        addi  t2, zero, 0x12
        sb    t2, 1(t0)        # 只改第 1 个字节
        lw    a0, 0(t0)
        addi  t3, zero, -2047  # 低 16 位是 0xF801
        sh    t3, 2(t0)        # 只改高半个字
        lw    a1, 0(t0)
        lb    a2, 3(t0)        # 0xF8，补符号位
        lbu   a3, 3(t0)        # 0xF8，补 0
        lh    a4, 2(t0)
        lhu   a5, 2(t0)
        sw    a1, 4(t0)        # 再写到下一个字，读回来
        lw    a6, 4(t0)
        ebreak
