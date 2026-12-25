/* 写明有多大，装不下时链接器才会说 */
ENTRY(_start)
MEMORY { RAM (rwx) : ORIGIN = 0x80000000, LENGTH = 64K }
SECTIONS {
    .text : { *(.text.start) *(.text*) } > RAM
    .data : { *(.data* .sdata*) } > RAM
    .bss  : { *(.bss* .sbss* COMMON) } > RAM
    _stack = ORIGIN(RAM) + LENGTH(RAM);
}
