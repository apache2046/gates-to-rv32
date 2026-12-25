/* 大地图用的链接脚本：程序从 0x8000_0000 开始，复位后第一条指令就是 _start。
 * 代码和数据隔开 64 字节对齐（上游隔开 4 KiB，生成的 hex 里会有大片的 0）。 */

OUTPUT_ARCH( "riscv" )
ENTRY(_start)

MEMORY
{
  ram (rwx) : ORIGIN = 0x80000000, LENGTH = 1M
}

SECTIONS
{
  .text : ALIGN(64)
  {
    *(.text.init)
    *(.text .text.*)
  } > ram

  .rodata : ALIGN(64)
  {
    *(.rodata .rodata.*)
  } > ram

  .data : ALIGN(64)
  {
    *(.data .data.*)
    *(.sdata .sdata.*)
  } > ram

  .bss (NOLOAD) : ALIGN(64)
  {
    *(.sbss .sbss.*)
    *(.bss .bss.*)
    *(COMMON)
    . = ALIGN(4);
  } > ram

  _end = .;

  /DISCARD/ : { *(.eh_frame*) *(.comment) }
}
