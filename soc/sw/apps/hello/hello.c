// 第一个 C 程序：打印一行字，再算一个数打印出来。
#include "lib.h"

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
    printf("1 + 2 + ... + 100 = %u\n", sum_to(100));
    return 0;
}
