# 门级仿真用的小程序：排序、求和、用移位和加法做乘法，再把结果写成十六进制从串口发出去。
# 每一类指令都用到一点：算术、移位、比较、分支、按字节和按字的读写、函数调用。
# 寄存器都是先写后读：触发器搭的寄存器堆没有复位，上电时里面是 x。
        li    s0, 0x10000000          # 串口的发送寄存器
        la    a0, hello
        jal   ra, puts

        # ── 冒泡排序：8 个有符号数，从小到大 ──
        li    s1, 7                   # 还要扫几遍
pass:   la    t0, data
        mv    t1, s1                  # 这一遍比较几次
next:   lw    t2, 0(t0)
        lw    t3, 4(t0)
        bge   t3, t2, keep            # 已经是小的在前
        sw    t3, 0(t0)
        sw    t2, 4(t0)
keep:   addi  t0, t0, 4
        addi  t1, t1, -1
        bnez  t1, next
        addi  s1, s1, -1
        bnez  s1, pass

        # ── 加权求和：data[i] × (i + 1)，乘法用移位和加法做 ──
        la    s2, data
        li    s3, 1                   # i + 1
        li    s4, 0                   # 和
sum:    lw    a0, 0(s2)
        mv    a1, s3
        jal   ra, mul
        add   s4, s4, a0
        addi  s2, s2, 4
        addi  s3, s3, 1
        li    t0, 9
        blt   s3, t0, sum
        la    t0, result
        sw    s4, 0(t0)               # 测试台会来看这个字

        # ── 把结果写成 8 个十六进制数字 ──
        li    s5, 28
hex:    srl   t0, s4, s5
        andi  t0, t0, 15
        la    t1, digits
        add   t1, t1, t0
        lbu   t2, 0(t1)
        sb    t2, 0(s0)
        addi  s5, s5, -4
        bgez  s5, hex
        li    t2, 10                  # 换行
        sb    t2, 0(s0)
        ebreak

# a0 × a1，结果放在 a0；a1 不是负数
mul:    li    t0, 0
1:      andi  t1, a1, 1
        beqz  t1, 2f
        add   t0, t0, a0
2:      slli  a0, a0, 1
        srli  a1, a1, 1
        bnez  a1, 1b
        mv    a0, t0
        ret

# 从 a0 开始的字符串发到串口，遇到 0 结束
puts:   lbu   t0, 0(a0)
        beqz  t0, 3f
        sb    t0, 0(s0)
        addi  a0, a0, 1
        j     puts
3:      ret

        .data
data:   .word 1200, -35, 77, 4096, -900, 3, 58, 0
result: .word 0
digits: .ascii "0123456789abcdef"
hello:  .asciz "gates: "
