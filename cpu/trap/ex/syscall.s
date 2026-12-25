# 练习 syscall：一个最小的“系统调用”。a7 = 要哪种服务，a0、a1 = 参数，结果从 a0 拿回来。
#     a7 = 1：a0 + a1        a7 = 2：a0 - a1        别的编号：a0 = -1
# 补全 handler。除了 a0，其余的寄存器在返回时都要和进来时一样；返回到 ecall 的下一条。
# 检查时会换上别的主程序，所以只有 handler: 以下的部分算数。
        la    t0, handler
        csrw  mtvec, t0
        li    t0, 7                # t0 在主程序里还要用，handler 不能弄坏它
        li    a0, 30
        li    a1, 19
        li    a7, 1
        ecall                      # a0 = 30 + 19 = 49
        mv    a1, t0
        li    a7, 2
        ecall                      # a0 = 49 - 7 = 42
        ebreak

handler:
        # TODO：按 a7 算出结果放进 a0，把 mepc 改成 ecall 的下一条，再返回
        mret
