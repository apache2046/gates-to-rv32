# 第五步的小测试：jal、jalr、lui、auipc
        lui   a0, 0x12345      # a0 = 0x12345000
        addi  a0, a0, 0x678    # 两条合起来装入任意一个 32 位的数
        auipc a1, 0            # a1 = 这条指令自己的地址
        jal   ra, twice        # 调用函数：返回地址存进 ra
        addi  a2, a0, 0        # 函数返回到这里
        addi  t0, a1, 25       # last 在 a1 后面 24 个字节；多加 1，故意让最低位是 1
        jalr  a3, 0(t0)        # 跳过去时最低位要清零
        ebreak                 # 不该走到这里
last:   jal   zero, done       # 写 x0：不保存返回地址
twice:  add   a0, a0, a0
        jalr  zero, 0(ra)      # 返回
done:   ebreak
