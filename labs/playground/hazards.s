# 三种 hazard。在“五级流水”里逐个关掉开关，看哪一行开始算错
        li    t0, 100          # 后面改成 5：谁读到 100，谁就读早了
        li    t3, 200          # 后面换成 val：读到 200 也是读早了
        li    a4, 0            # 应该一直是 0
        nop
        li    t0, 5            # ① 数据 hazard：下面三条就要用 t0
        addi  a0, t0, 1        #    应为 6
        addi  a1, t0, 2        #    应为 7
        addi  a2, t0, 3        #    应为 8
        lw    t3, 60(zero)     # ② load-use：取出 val，下一条就要用
        addi  a3, t3, 1        #    应为 1001
        beq   zero, zero, over # ③ 控制 hazard：一定跳
        addi  a4, a4, 1        #    不该执行
        addi  a4, a4, 2        #    不该执行
        addi  a4, a4, 4        #    不该执行
over:   ebreak

        .data
val:    .word 1000             # 它的地址正好是 60（看左边）
