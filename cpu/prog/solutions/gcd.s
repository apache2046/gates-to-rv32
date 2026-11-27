# 练习 10.2 参考答案：辗转相减
        li    a0, 1071
        li    a1, 462
loop:   beq   a0, a1, done     # 相等：a0 就是最大公约数
        blt   a0, a1, less
        sub   a0, a0, a1       # a0 > a1：a0 -= a1
        j     loop
less:   sub   a1, a1, a0       # a0 < a1：a1 -= a0
        j     loop
done:   ebreak
