// 第一个 C 程序：打印一行字，再算一个数打印出来。
#include "soc.h"

static uint32_t sum_to(uint32_t n)
{
    uint32_t sum = 0;
    for (uint32_t i = 1; i <= n; i++)
        sum += i;
    return sum;
}

int main(void)
{
    uart_puts("Hello from C!\n");
    uart_puts("1 + 2 + ... + 100 = ");
    uart_dec(sum_to(100));
    uart_putc('\n');
    return 0;
}
