/* 启动 ROM 的链接脚本：代码和常数都在 4 KiB 的 ROM 里，RAM 里只借一小块栈，不许有全局变量 */
OUTPUT_ARCH(riscv)
ENTRY(_start)
MEMORY
{
    rom (rx)  : ORIGIN = 0x00001000, LENGTH = 4K
    ram (rw)  : ORIGIN = 0x80000000, LENGTH = __ram_size
}
SECTIONS
{
    .text : { KEEP(*(.init)) *(.text .text.*) *(.rodata .rodata.* .srodata .srodata.*) . = ALIGN(4); } > rom
    .data : { *(.data .data.* .sdata .sdata.* .bss .bss.* .sbss .sbss.* COMMON) } > ram
    ASSERT(SIZEOF(.data) == 0, "启动 ROM 里不能有全局变量：没有人替它清零、赋初值")
    __stack_top = ORIGIN(ram) + LENGTH(ram);
    /DISCARD/ : { *(.eh_frame .eh_frame.* .note .note.* .comment .riscv.attributes) }
}
