# 数组求和：a0 = 7 − 3 + 12 + 40 − 6 = 50
        la    t0, nums         # t0：当前元素的地址
        la    t1, end          # t1：数组末尾之后的地址
        li    a0, 0            # a0：累加和
loop:   lw    t2, 0(t0)        # 取出一个元素
        add   a0, a0, t2
        addi  t0, t0, 4        # 一个字占 4 个字节，地址加 4
        bltu  t0, t1, loop     # 还没到末尾，再来一圈
        ebreak

        .data
nums:   .word 7, -3, 12, 40, -6
end:
