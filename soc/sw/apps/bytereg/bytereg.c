// 串口的寄存器一个只占一个字节，四个挤在一个字里。每个写一次再读回来，看写的是不是它。
#include "lib.h"

#define UART_SCR REG8(UART_BASE + 7)                    // 草稿寄存器：写什么读出什么，别的用处没有

int main(void)
{
    UART_IER = 0x05;
    uint32_t ier = UART_IER;
    UART_IER = 0x00;
    UART_LCR = 0x1b;
    uint32_t lcr = UART_LCR;
    UART_LCR = 0x03;                                    // 改回 8 位、没有校验，下面还要用它打印
    UART_SCR = 0x5a;
    uint32_t scr = UART_SCR;
    UART_FCR = 0x01;                                    // 打开 FIFO；IIR 最高两位变成 11，说明真的打开了
    uint32_t iir = UART_IIR;
    printf("IER %x, LCR %x, SCR %x, FIFO %s\n", ier, lcr, scr, iir >> 6 == 3 ? "on" : "off");
    return ier == 0x05 && lcr == 0x1b && scr == 0x5a && iir >> 6 == 3 ? 0 : 1;
}
