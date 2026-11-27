# 第一组：寄存器运算（R 型）和立即数运算（I 型），共 19 条
        li    a0, 100
        li    a1, 7
        li    t0, -100
        add   a2, a0, a1       # 107
        sub   a3, a0, a1       # 93
        and   a4, a0, a1       # 4
        or    a5, a0, a1       # 103
        xor   a6, a0, a1       # 99
        sll   a7, a0, a1       # 100 << 7 = 12800
        srl   s2, t0, a1       # 逻辑右移：高位补 0
        sra   s3, t0, a1       # 算术右移：高位补符号，-100 >> 7 = -1
        slt   s4, t0, a1       # -100 < 7：1
        sltu  s5, t0, a1       # 当作无符号数，-100 是个很大的数：0
        addi  s6, a0, -1       # 99
        andi  s7, a0, 0x0f     # 4
        ori   s8, a0, 0x0f     # 111
        xori  s9, a0, -1       # 按位取反
        slli  s10, a0, 4       # 1600
        srli  s11, t0, 28      # 0xf
        srai  t3, t0, 28       # -1
        slti  t4, t0, 0        # 1
        sltiu t5, a0, 101      # 1
        ebreak
