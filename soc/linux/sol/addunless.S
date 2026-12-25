# int add_unless(volatile int *p, int limit)：*p 还没有到 limit 就加 1，返回 1；已经到了就什么也不做，返回 0。
    .text
    .globl  add_unless
add_unless:
    lr.w    t0, (a0)            # 读，并且预约这个地址
    bge     t0, a1, full        # 已经满了：不写。留下的预约没有害处，下一次 lr 会换掉它
    addi    t0, t0, 1
    sc.w    t1, t0, (a0)        # 预约还在才写。t1 = 0 表示写成了
    bnez    t1, add_unless      # 中途被人插了一脚：刚才读的值可能已经过时，从 lr 重新来
    li      a0, 1
    ret
full:
    li      a0, 0
    ret
