# 第四组：jal、jalr、lui、auipc
        lui   a0, 0x12345      # a0 = 0x12345000
        auipc a1, 0            # a1 = 这条指令自己的地址
        auipc a2, 1            # a2 = 这条指令的地址 + 0x1000
        jal   ra, fn           # 调用：ra = 下一条指令的地址
        mv    a3, ra           # 回到这里时 ra 还是那个地址
        la    t0, target
        addi  t0, t0, 1        # 故意让最低位是 1
        jalr  a4, 0(t0)        # jalr 会把目标的最低位清零；a4 = 返回地址
        ebreak                 # 不该走到这里
target: li    a5, 77
        jal   zero, done       # 写 x0：不保存返回地址，就是伪指令 j
        ebreak
fn:     li    a6, 55
        jalr  zero, 0(ra)      # 伪指令 ret
done:   ebreak
