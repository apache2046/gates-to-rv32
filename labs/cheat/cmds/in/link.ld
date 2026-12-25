/* 程序从 0x80000000 开始放，栈在 64 KB 的末尾 */
ENTRY(_start)
SECTIONS {
    . = 0x80000000;
    .text : { *(.text.start) *(.text*) }
    .data : { *(.data* .sdata*) }
    .bss  : { *(.bss* .sbss* COMMON) }
    _stack = 0x80010000;
}
