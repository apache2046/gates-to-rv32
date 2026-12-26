// load.c —— 把内核和设备树从 flash 搬进内存。格式见 linux.py。
#include "g1.h"

#define PACK ((const volatile uint32_t *)(FLASH_BASE + SLOT(4) + 0x1000))       // “G1LX” · 内核多少个字 · 设备树多少个字 · 校验和
#define TREE 0x80376000u                                                       // 和 linux.py 里的 AT_TREE 一致

uint32_t load(void)
{
    const uint32_t kernel = PACK[1], tree = PACK[2];
    if (PACK[0] != 0x584c3147) {
        uart_puts("no kernel in flash\n");
        for (;;) { }
    }
    uart_puts("loading Linux ");
    uint32_t sum = 0;
    const volatile uint32_t *from = PACK + 4;
    uint32_t *to = (uint32_t *)RAM_BASE;
    for (uint32_t i = 0; i < kernel + tree; ) {
        uint32_t line[8];                               // 一次搬 8 个字：flash 和 PSRAM 共用一组线，来回换手一次要二十几个周期
        for (int k = 0; k < 8; k++)
            line[k] = *from++;
        for (int k = 0; k < 8 && i < kernel + tree; k++, i++) {
            sum = (sum << 5 | sum >> 27) ^ line[k];
            if (i == kernel)
                to = (uint32_t *)TREE;
            *to++ = line[k];
        }
        if (i % 0x10000 == 0)
            uart_putc('.');
    }
    if (sum != PACK[3]) {
        uart_puts(" bad checksum\n");
        for (;;) { }
    }
    uart_puts(" ok\n");
    while (!(UART_LSR & LSR_TEMT)) { }
    return TREE;
}
