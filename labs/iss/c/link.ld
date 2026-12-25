/* 链接脚本：告诉链接器存储器在哪里、有多大，各个段按什么次序放进去 */
ENTRY(_start)
MEMORY { RAM : ORIGIN = 0x00000000, LENGTH = 64K }
SECTIONS
{
    .text   : { *(.init) *(.text .text.*) } > RAM    /* 启动代码排在最前面：处理器从地址 0 开始 */
    .rodata : { *(.rodata .rodata.* .srodata .srodata.*) } > RAM
    .data   : { *(.data .data.* .sdata .sdata.*) } > RAM
    .bss    : {
        bss_start = .;                               /* “.” 是现在排到的地址 */
        *(.bss .bss.* .sbss .sbss.* COMMON)
        . = ALIGN(4);
        bss_end = .;
    } > RAM
    stack_top = ORIGIN(RAM) + LENGTH(RAM);           /* 栈从存储器的最高处开始用 */
}
