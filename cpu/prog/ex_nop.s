# 练习 12.1：这段程序在单周期处理器上算出 a0 = 30。
# 给它垫上尽量少的 nop（必要时调整指令的顺序），让它在朴素的流水线上也得到同样的结果：
#     make run-ex_nop CORE=rv32_pipe FORWARD=0 STALL=0 FLUSH=0
        li    t0, 3
        li    t1, 4
        add   t2, t0, t1       # 7
        slli  t3, t2, 2        # 28
        addi  a0, t3, 2        # 30
        ebreak
