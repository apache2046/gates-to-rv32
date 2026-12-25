/* 大地图的裸机程序：代码、常量、数据、.bss 依次放好，栈从 RAM 的末尾往下长 */
OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY { ram (rwx) : ORIGIN = 0x80000000, LENGTH = 1M }
SECTIONS
{
    .text   : { *(.text.init) *(.text .text.*) } > ram
    .rodata : { *(.rodata .rodata.* .srodata .srodata.*) } > ram
    .data   : ALIGN(16) { *(.data .data.*) __global_pointer$ = . + 0x800; *(.sdata .sdata.*) } > ram
    .bss (NOLOAD) : ALIGN(16)
    {
        __bss_start = .;
        *(.sbss .sbss.* .bss .bss.* COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > ram
    __stack_top = ORIGIN(ram) + LENGTH(ram);
    /DISCARD/ : { *(.comment .note .note.* .eh_frame .riscv.attributes) }
}
