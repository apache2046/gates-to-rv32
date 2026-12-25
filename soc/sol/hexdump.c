// 练习 hexdump 的一种解法
#include "lib.h"

static const uint8_t table[] = {0x52, 0x56, 0x33, 0x32, 0x49, 0x00, 0xff, 0x80, 0x7f, 0x10, 0x01};

static void dump(const uint8_t *p, uint32_t n)
{
    for (uint32_t i = 0; i < n; i++) {
        if (i % 8 == 0)
            printf(i ? "\n%08x:" : "%08x:", i);
        printf(" %02x", p[i]);
    }
    uart_putc('\n');
}

int main(void)
{
    dump(table, sizeof table);
    dump(table, 8);                         // 正好一行：后面不许多出一个空行
    return 0;
}
