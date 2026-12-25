# 把一个数用十六进制打印到串口
#   void puthex(unsigned x)     a0 = 要打印的数；总是打印 8 位，字母用小写

main:   li    sp, 0x1000
        li    a0, 0x0123cdef
        jal   puthex
        ebreak

puthex: li    t0, 0x10000000   # 串口
        li    t1, 8            # 还要打印几位
        li    t3, 10
digit:  srli  t2, a0, 28       # 最高的 4 位
        slli  a0, a0, 4        # 剩下的往上挪，下一次又能从最高处取
        blt   t2, t3, small
        addi  t2, t2, 'a' - 10 - '0'     # 10 – 15：换成字母
small:  addi  t2, t2, '0'
        sb    t2, 0(t0)
        addi  t1, t1, -1
        bnez  t1, digit
        ret
