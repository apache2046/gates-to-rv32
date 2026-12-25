# 练习：把一个数用十六进制打印到串口
#   void puthex(unsigned x)     a0 = 要打印的数；总是打印 8 位，字母用小写
# 串口的发送寄存器在 0x1000_0000，往那里 sb 一个字节就发出一个字符。
# 字符 '0' – '9' 的编码是 0x30 – 0x39，'a' – 'f' 是 0x61 – 0x66。汇编里可以直接写 li t0, '0'。

main:   li    sp, 0x1000       # 试跑：make try-puthex，应当打印 0123cdef
        li    a0, 0x0123cdef
        jal   puthex
        ebreak

puthex:
        # TODO：先打印最高的 4 位，再打印次高的 4 位……一共 8 次

        ret
