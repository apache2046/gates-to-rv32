# 把几个数转成十进制：每一位数字先取余数，再求商，两次除法的操作数完全一样
    li   s0, 0                 # 数字之和
    li   a1, 10
    la   s1, numbers
    li   s2, 8                 # 8 个数
    lw   t0, 0(s1)             # 先访问一次存储器：刚复位时数据 cache 要自己清一遍，等它清完再开始计时
    slti zero, zero, 1         # 不起作用的指令，测试台看见它就开始数周期
number:
    lw   a0, 0(s1)
digit:
    remu a2, a0, a1            # a0 % 10
    divu a0, a0, a1            # a0 / 10
    add  s0, s0, a2
    bnez a0, digit
    addi s1, s1, 4
    addi s2, s2, -1
    bnez s2, number
    slti zero, zero, 2         # 看见它就停
    li   t0, 0x5555
    li   t1, 0x100000
    sw   t0, 0(t1)
stop:
    j    stop
    .align 4
numbers:
    .word 1234567890, 4294967295, 65536, 1000, 7, 99999999, 2147483647, 31415926
