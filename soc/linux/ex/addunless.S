# int add_unless(volatile int *p, int limit)
#     *p 还没有到 limit：加 1，返回 1。已经到了：什么也不做，返回 0。
#
# 发座位号、取一份资源，用的都是这个动作：“还有就拿一个，没有就算了”。没有哪一条 amo 指令能单独做完它。
# 下面这样写，两个线程同时来拿就会出错。用 lr.w、sc.w 改好：sc.w 失败就从头再来。
# 调用约定：参数在 a0（p）、a1（limit），返回值放 a0；t0 – t6 可以随便用。
    .text
    .globl  add_unless
add_unless:
    lw      t0, 0(a0)
    bge     t0, a1, full
    addi    t0, t0, 1
    sw      t0, 0(a0)
    li      a0, 1
    ret
full:
    li      a0, 0
    ret
