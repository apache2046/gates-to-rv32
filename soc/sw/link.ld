/* 链接脚本：告诉链接器存储器长什么样，各个段放在哪里。 */
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    ram (rwx) : ORIGIN = 0x00000000, LENGTH = 64K
}

SECTIONS
{
    .text : {
        *(.init)                  /* 启动代码排在最前面：处理器从地址 0 开始执行 */
        *(.text*)
    } > ram

    .rodata : { *(.rodata*) *(.srodata*) } > ram        /* 字符串、常数表 */
    .data   : { *(.data*) *(.sdata*) } > ram            /* 有初值的全局变量 */

    .bss (NOLOAD) : {
        . = ALIGN(4);
        __bss_start = .;
        *(.bss*) *(.sbss*) *(COMMON)                    /* 没有初值的全局变量：不占文件，由启动代码清零 */
        . = ALIGN(4);
        __bss_end = .;
    } > ram

    __stack_top = ORIGIN(ram) + LENGTH(ram);
}
