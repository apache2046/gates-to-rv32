// 定时器中断，用 C 写处理程序：每隔 PERIOD 个周期进一次，把计数显示在 GPIO 上；主程序负责打印。
#include "soc.h"

#define PERIOD 3000

static volatile uint32_t ticks;         // 处理程序写、主程序读：volatile 告诉编译器它随时会变

// interrupt 属性：编译器会在函数开头保存它用到的所有寄存器，结尾恢复，并用 mret 而不是 ret 返回
void __attribute__((interrupt("machine"))) on_trap(void)
{
    ticks++;
    GPIO = ticks;
    MTIMECMP += PERIOD;                 // 约下一次；这一写也撤掉了本次的中断请求
}

int main(void)
{
    csr_write(mtvec, (uint32_t)on_trap);
    MTIMECMP_HI = 0;
    MTIMECMP = MTIME + PERIOD;
    csr_write(mie, 0x80);               // MTIE：允许定时器中断
    csr_set(mstatus, 0x8);              // MIE：总开关

    uint32_t shown = 0;
    while (shown < 5) {
        if (ticks != shown) {           // 处理程序把 ticks 加了 1
            shown = ticks;
            uart_puts("tick ");
            uart_dec(shown);
            uart_putc('\n');
        }
    }
    return 0;
}
