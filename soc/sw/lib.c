// 打印函数：全部建立在“往一个地址写一个字节”之上。
#include "soc.h"

void uart_putc(char c)
{
    while ((UART_STATUS & 1) == 0)      // 上一个字节还没发完：等
        ;
    UART_TX = (uint32_t)c;
}

void uart_puts(const char *s)
{
    while (*s)
        uart_putc(*s++);
}

void uart_dec(uint32_t value)
{
    char buf[10];
    int n = 0;
    do {
        buf[n++] = (char)('0' + value % 10);    // RV32I 没有除法指令：编译器在这里调用库函数 __umodsi3
        value /= 10;
    } while (value);
    while (n)
        uart_putc(buf[--n]);
}

void uart_hex(uint32_t value)
{
    for (int shift = 28; shift >= 0; shift -= 4)
        uart_putc("0123456789abcdef"[(value >> shift) & 15]);
}
