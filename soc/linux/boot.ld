/* 映像里的两段各放在哪里。0x80380000 紧挨着内核的末尾（内核连同 .bss 到 0x80375750 为止），
   soc.dts 用 /memreserve/ 告诉内核这 64 KiB 有人占着 */
OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS
{
    .entry    0x80000000 : { *(.entry) }
    .firmware 0x80380000 : { *(.firmware) }
}
