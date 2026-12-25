/* 链接脚本：告诉链接器存储器长什么样，每一段放在哪里。
   __ram_size 由 Makefile 用 --defsym 给出，和仿真的 RAM 一样大；__stack_size 是给栈留的最小地方 */
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    ram (rwx) : ORIGIN = 0x80000000, LENGTH = __ram_size
}

SECTIONS
{
    .text : {
        KEEP(*(.init))                            /* crt0 必须在最前面：复位以后从 RAM 的第一个字开始执行 */
        *(.text .text.*)
    } > ram

    .rodata : ALIGN(4) {                          /* 字符串、常数表 */
        *(.rodata .rodata.* .srodata .srodata.*)
    } > ram

    .data : ALIGN(16) {                           /* 有初值的全局变量 */
        *(.data .data.*)
        __global_pointer$ = . + 0x800;            /* gp ± 2 KiB 之内的，一条指令就能访问 */
        *(.sdata .sdata.*)
    } > ram

    .bss (NOLOAD) : ALIGN(16) {                   /* 没有初值的：只留地方，不占文件，由 crt0 清零 */
        __bss_start = .;
        *(.sbss .sbss.* .bss .bss.* COMMON)
        . = ALIGN(16);
        __bss_end = .;
    } > ram

    __stack_top  = ORIGIN(ram) + LENGTH(ram);     /* 栈从 RAM 的末尾往下长 */
    __heap_start = __bss_end;                     /* 中间剩下的给 malloc（NEWLIB=1 时才有） */
    __heap_end   = __stack_top - __stack_size;
    ASSERT(__heap_start <= __heap_end, "RAM 装不下：程序加上栈超过了 RAM 的大小")

    /DISCARD/ : { *(.eh_frame .eh_frame.* .note .note.*) }
}
