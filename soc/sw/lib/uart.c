// 串口最简单的用法：一次一个字节，轮询。
#include "lib.h"

void uart_putc(char c)
{
    while (!(UART_LSR & LSR_THRE)) { }          // 上一个字节还在排队：等
    UART_THR = (uint8_t)c;
}

void uart_puts(const char *s)
{
    while (*s)
        uart_putc(*s++);
}

int uart_poll(void)
{
    return UART_LSR & LSR_DR ? UART_RBR : -1;
}

char uart_getc(void)
{
    int c;
    do c = uart_poll(); while (c < 0);
    return (char)c;
}

void uart_init(uint32_t divisor)
{
    if (divisor) {
        UART_LCR = 0x83;                        // 第 7 位 DLAB = 1：0、1 号寄存器换成分频系数
        UART_DLL = (uint8_t)divisor;
        UART_DLM = (uint8_t)(divisor >> 8);
    }
    UART_LCR = 0x03;                            // 8 个数据位，没有校验，1 个停止位
    UART_FCR = 0x07;                            // 打开 FIFO，两个方向都清空
}
