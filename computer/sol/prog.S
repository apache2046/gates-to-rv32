# 参考答案：反应计时器，19 个字。没有除法，就一边等一边数：每过 12 500 下，a0 加一。
    .globl start
start:
    lui  t0, 0x10010            # GPIO
    lui  t1, 0x0200c            # mtime 在 0x0200_c000 前面 8 个字节
    li   t2, 2
    sw   t2, 0(t0)              # 绿灯亮
    lw   t3, -8(t1)             # t3：上一个整毫秒的时刻
    li   t4, 12500
    li   a0, 0
again:
    lw   t5, 4(t0)
    andi t5, t5, 16
    bnez t5, done               # A 按下了
    lw   t5, -8(t1)
    sub  t5, t5, t3
    bltu t5, t4, again          # 还不到一毫秒
    add  t3, t3, t4             # 加 12 500，不是重新去读 mtime：零头丢了，会越走越慢
    addi a0, a0, 1
    j    again
done:
    sw   zero, 0(t0)
    ret
