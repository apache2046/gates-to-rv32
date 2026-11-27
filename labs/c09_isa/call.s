# 函数调用：quad(x) = twice(twice(x))，结果留在 a0（应为 40）
main:   li    sp, 0x1000       # 栈顶。栈向低地址生长
        li    a0, 10           # 第一个参数放在 a0
        jal   quad             # 调用：把下一条指令的地址存进 ra，然后跳过去
        ebreak                 # 返回值也在 a0

# quad 自己还要调用别的函数，ra 会被覆盖，所以先把它存到栈上
quad:   addi  sp, sp, -16      # 在栈上要 16 个字节
        sw    ra, 12(sp)       # 保存返回地址
        jal   twice
        jal   twice
        lw    ra, 12(sp)       # 取回返回地址
        addi  sp, sp, 16       # 把栈还回去
        ret                    # 跳回 ra

# twice 不调用别人（叶子函数），不用碰栈
twice:  add   a0, a0, a0
        ret
