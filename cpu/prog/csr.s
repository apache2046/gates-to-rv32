# CSR 指令：六条各试一次。mscratch 是一个专门留给程序随便读写的 CSR
        li     t0, 0x12345678
        csrrw  a0, mscratch, t0    # 读出旧值（0），写入 0x12345678
        csrrs  a1, mscratch, zero  # 源是 x0：只读不写。a1 = 0x12345678
        li     t1, 0xFF
        csrrc  a2, mscratch, t1    # 读出 0x12345678，再把低 8 位清零
        csrrsi a3, mscratch, 5     # 读出 0x12345600，再把第 0、2 位置 1
        csrrci a4, mscratch, 1     # 读出 0x12345605，再把第 0 位清零
        csrrwi a5, mscratch, 31    # 读出 0x12345604，写入 31
        csrr   a6, mscratch        # 伪指令：csrrs a6, mscratch, zero。a6 = 31
        csrr   a7, misa            # 一个只读的常数：0x40000100，表示 RV32I
        ebreak
