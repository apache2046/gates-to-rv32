# 逐位算 CRC-32：几乎全是移位、异或和分支，很少碰存储器，寄存器里的数一直在大面积翻转
        li    s0, 0x3000
        li    s1, 0xEDB88320   # 反射的 CRC-32 多项式
        li    a0, -1           # crc = 0xFFFFFFFF
        li    s2, 24           # 算 24 个字节
        li    s3, 0x9E         # 第一个字节
byte:   xor   a0, a0, s3
        li    t0, 8
bit:    andi  t1, a0, 1        # 最低位是 1 就要异或多项式
        neg   t1, t1           # 0 或者全 1
        and   t1, t1, s1
        srli  a0, a0, 1
        xor   a0, a0, t1
        addi  t0, t0, -1
        bnez  t0, bit
        addi  s3, s3, 37       # 下一个字节
        andi  s3, s3, 255
        addi  s2, s2, -1
        bnez  s2, byte
        not   a0, a0
        sw    a0, 0(s0)
        ebreak
