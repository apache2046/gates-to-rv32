/* 练习 badlink：这份链接脚本有三个错误，用它链接出来的程序各有各的怪病。找出来，改对。 */
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    ram (rwx) : ORIGIN = 0x80000000, LENGTH = __ram_size
}

SECTIONS
{
    .text : {
        *(.text .text.*)
        KEEP(*(.init))
    } > ram

    .rodata : ALIGN(4) {
        *(.rodata .rodata.* .srodata .srodata.*)
    } > ram

    .data : ALIGN(16) {
        *(.data .data.*)
        __global_pointer$ = . + 0x800;
        *(.sdata .sdata.*)
    } > ram

    .bss (NOLOAD) : ALIGN(16) {
        __bss_start = .;
        . = ALIGN(16);
        __bss_end = .;
        *(.sbss .sbss.* .bss .bss.* COMMON)
    } > ram

    __stack_top = ALIGN(16);

    /DISCARD/ : { *(.eh_frame .eh_frame.* .note .note.*) }
}
