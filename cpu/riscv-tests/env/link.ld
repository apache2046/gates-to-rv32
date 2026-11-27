/* 课程用链接脚本：一块从 0 开始的 64 KiB 平坦 RAM。
 * 代码在前（_start 在地址 0），数据紧随其后。 */

OUTPUT_ARCH( "riscv" )
ENTRY(_start)

MEMORY
{
  ram (rwx) : ORIGIN = 0x00000000, LENGTH = 64K
}

SECTIONS
{
  .text : ALIGN(4)
  {
    *(.text.init)
    *(.text .text.*)
  } > ram

  .rodata : ALIGN(4)
  {
    *(.rodata .rodata.*)
  } > ram

  .data : ALIGN(4)
  {
    *(.data .data.*)
    *(.sdata .sdata.*)
  } > ram

  .bss (NOLOAD) : ALIGN(4)
  {
    *(.sbss .sbss.*)
    *(.bss .bss.*)
    *(COMMON)
    . = ALIGN(4);
  } > ram

  _end = .;

  /DISCARD/ : { *(.eh_frame*) *(.comment) }
}
