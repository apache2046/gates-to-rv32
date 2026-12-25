# 启动 ROM 的开头：复位以后的第一条指令在 0x1000。这时 RAM 里全是乱的，连栈都还没有。
        .section .init, "ax"
        .globl  _start
_start:
        la      sp, __stack_top         # 借 RAM 最高处的一小块当栈；要装进来的程序从 RAM 的最低处放起，碰不到它
        la      t0, trouble
        csrw    mtvec, t0
        call    boot                    # 返回要跳过去的地址
        fence.i                         # 刚写进 RAM 的是指令：D-cache 写回去，I-cache 忘掉旧的
        jr      a0

        .balign 4
trouble:                                # 出了任何异常，多半是没有 SPI、没有 flash：别再碰它，改从串口收
        la      sp, __stack_top
        call    serial_boot
        fence.i
        jr      a0
