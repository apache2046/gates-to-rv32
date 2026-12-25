# C 程序的开头：把 sp 放到 64 KiB 内存的顶上，调用 main，然后停机
        .section .text.start
        .globl  _start
_start: li      sp, 0x10000
        call    main
        ebreak
