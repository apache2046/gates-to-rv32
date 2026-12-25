# 上电之后的第一段代码：设好栈，调用 main，然后停住
    .section .text.start
    .globl _start
_start:
    la   sp, _stack
    call main
halt:
    j    halt
