# 不用 mul，用移位和加法做乘法：a0 = 13 × 11 = 143
        li    a1, 13           # 被乘数：每一轮左移一位
        li    a2, 11           # 乘数：每一轮看最低位，再右移一位
        li    a0, 0            # 积
loop:   andi  t0, a2, 1        # 乘数的最低位是 1 吗？
        beqz  t0, skip
        add   a0, a0, a1       # 是 1：把被乘数加进去
skip:   slli  a1, a1, 1
        srli  a2, a2, 1
        bnez  a2, loop         # 乘数里没有 1 了，提前结束
        ebreak
