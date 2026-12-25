# 练习 7　写出函数 gcd：a0 = a0 和 a1 的最大公约数
# 遵守调用约定，不许用除法指令
        li    sp, 0x10000
        li    s0, 111          # 主程序在用 s0、s1，gcd 不许改掉
        li    s1, 222
        la    t0, x
        lw    a0, 0(t0)
        lw    a1, 4(t0)
        call  gcd
        ebreak

gcd:    beqz  a1, 2f           # gcd(a, 0) = a
1:      bltu  a0, a1, 1f       # a0 减到比 a1 小，剩下的就是余数
        sub   a0, a0, a1
        j     1b
1:      mv    t0, a0           # 交换：gcd(a, b) = gcd(b, a mod b)
        mv    a0, a1
        mv    a1, t0
        j     gcd
2:      ret                    # 只用了 a 和 t 寄存器，什么都不用保存

        .data
x:      .word 48
y:      .word 18
