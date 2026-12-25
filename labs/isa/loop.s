# n = 0; while (x != 0) { x = x >> 1; n = n + 1; }      写下 x 要用几位二进制
        li    a0, 1000         # x
        li    a1, 0            # n
loop:   beqz  a0, done         # 先判断：条件不成立就离开
        srli  a0, a0, 1        # 循环体
        addi  a1, a1, 1
        j     loop             # 回去重新判断
done:   ebreak
