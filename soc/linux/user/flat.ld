/* 没有 MMU，程序装到哪里要到运行时才知道，所以从地址 0 开始链接，由内核在装载时把绝对地址逐个加上起点。
   内核装数据段时会把它的起点对齐到 32 字节，所以这里也要对齐，否则代码和数据的距离就变了。
   对齐之前先空出一个字：6.1.14 装载时会往紧挨着数据段前面的那个字里写数据段的地址，不空出来，代码恰好填满时最后一条指令就被盖掉
   （fs/binfmt_flat.c 里 “Update data segment pointers” 那一段；6.12 已经不写了） */
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS
{
    .text 0 : { *start.o(.text) *(.text .text.* .rodata .rodata.* .srodata .srodata.*) . = . + 4; . = ALIGN(32); }
    .data : { *(.data .data.* .sdata .sdata.*) . = ALIGN(16); }
    .bss : { *(.sbss .sbss.* .bss .bss.* COMMON) . = ALIGN(16); }
    /DISCARD/ : { *(.comment .note* .riscv.attributes .eh_frame*) }
}
