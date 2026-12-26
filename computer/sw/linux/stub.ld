/* 搬到内存最后 8 KiB 里去运行。没有全局变量，栈在片上 RAM 里（启动 ROM 设好的） */
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS
{
    . = 0x807fe000;
    .text : { KEEP(*(.init)) *(.text .text.*) *(.rodata .rodata.* .srodata .srodata.*) . = ALIGN(4); __end = .; }
    .data : { *(.data .data.* .sdata .sdata.* .bss .bss.* .sbss .sbss.* COMMON) }
    ASSERT(SIZEOF(.data) == 0, "stub 里不能有全局变量")
    /DISCARD/ : { *(.eh_frame .eh_frame.* .note .note.* .comment .riscv.attributes) }
}
