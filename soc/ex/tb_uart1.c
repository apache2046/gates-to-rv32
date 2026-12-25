// 练习 uart1 的检查程序，不用改。第二个串口在 0x1008_0000，PLIC 的 11 号源。
// 它没有接到引脚上，所以用 16550 的回环功能：自己发，自己收。
#include "lib.h"

#define UART1(reg)  REG8(0x10080000u + (reg))
#define IRQ_UART1   11

static volatile uint32_t got;

static void on_uart1(void)
{
    while (UART1(5) & LSR_DR) {
        uart_putc((char)UART1(0));
        got++;
    }
}

int main(void)
{
    static const char text[] = "hello from UART1\n";
    UART1(4) = 0x10;                            // MCR：回环
    UART1(2) = 0x07;                            // FCR：打开 FIFO，清空
    UART1(1) = 0x01;                            // IER：收到就中断
    irq_handler(IRQ_UART1, 1, on_uart1);
    irq_on();
    for (uint32_t i = 0; text[i]; i++) {
        while (!(UART1(5) & LSR_THRE)) { }
        UART1(0) = (uint8_t)text[i];
    }
    while (got < sizeof text - 1) { }
    printf("%u bytes by interrupt\n", got);
    return 0;
}
