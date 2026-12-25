# CRC-32（以太网、zip 用的那一种），一位一位地算。"123456789" 的标准校验值是 0xCBF43926
        la    a1, text
        li    a2, 9            # 字节数
        li    a0, -1           # 初值全 1
        li    a3, 0xEDB88320   # 生成多项式（低位在前）
byte:   lbu   t0, 0(a1)
        xor   a0, a0, t0       # 刚取到就用
        li    t1, 8
bit:    andi  t2, a0, 1        # 看最低位
        srli  a0, a0, 1
        beqz  t2, even
        xor   a0, a0, a3       # 最低位是 1：异或上多项式
even:   addi  t1, t1, -1
        bnez  t1, bit
        addi  a1, a1, 1
        addi  a2, a2, -1
        bnez  a2, byte
        not   a0, a0           # 最后全部取反
        ebreak

        .data
text:   .ascii "123456789"
