/* 小地图：代码和常数从 0 开始放；0x8000 起留给要算的文字，最顶上是栈 */
ENTRY(_start)
SECTIONS
{
    . = 0;
    .text   : { *(.text.start) *(.text*) }
    .rodata : { *(.rodata*) *(.srodata*) }
    .data   : { *(.data*) *(.sdata*) }
    .bss    : { *(.bss*) *(.sbss*) *(COMMON) }
    ASSERT(. <= 0x8000, "程序太大，压到了 0x8000")
    /DISCARD/ : { *(.comment) *(.riscv.attributes) *(.note*) *(.eh_frame*) }
}
