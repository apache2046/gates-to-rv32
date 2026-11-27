// 练习 15.1 的一种解法
#include "soc.h"

static const uint8_t table[] = {0x52, 0x56, 0x33, 0x32, 0x49, 0x00, 0xff, 0x80, 0x7f, 0x10, 0x01};

static void hex2(uint8_t b)
{
    uart_putc("0123456789abcdef"[b >> 4]);
    uart_putc("0123456789abcdef"[b & 15]);
}

static void dump(const uint8_t *p, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) {
        if (i % 8 == 0) {
            if (i)
                uart_putc('\n');
            uart_hex(i);
            uart_putc(':');
        }
        uart_putc(' ');
        hex2(p[i]);
    }
    uart_putc('\n');
}

int main(void)
{
    dump(table, sizeof table);
    return 0;
}
