# 练习 14.1：一个最小的“系统调用”。a7 = 要哪种服务，a0、a1 = 参数，结果从 a0 拿回来。
#   a7 = 1：a0 + a1        a7 = 2：a0 - a1
# 补全 handler。除了 a0，别的寄存器在返回时都要和进来时一样。
#     make run-ex_syscall CORE=rv32_core        正确时停机后 a0 = 42
        la    t0, handler
        csrw  mtvec, t0
        li    t0, 7                # t0 在主程序里还要用：处理程序不能改它
        li    a0, 30
        li    a1, 19
        li    a7, 1
        ecall                      # a0 = 30 + 19 = 49
        mv    a1, t0
        li    a7, 2
        ecall                      # a0 = 49 - 7 = 42
        ebreak

handler:
        # TODO：按 a7 算出结果，把 mepc 加 4，然后返回
        mret
