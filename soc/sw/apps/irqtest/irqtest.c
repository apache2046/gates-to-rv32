// 平台自检：三种中断、异常的报告、优先级和抢先。不是教学用的程序，make check 每次都跑它。
#include "lib.h"

static volatile uint32_t soft, timer, uart, order[4], n_order;
static volatile uint32_t caught, caught_epc;

static void on_soft(void)  { MSIP = 0; soft++; }
static void on_timer(void) { timer_at(~0ull); timer++; }

// 串口的“可以再发了”：每次塞一个字节，发完就关掉
static const char *next = "interrupt-driven output\n";
static void on_uart(void)
{
    order[n_order++ & 3] = IRQ_UART;
    (void)UART_IIR;
    if (*next)
        UART_THR = (uint8_t)*next++;
    else
        UART_IER = 0, uart++;
}

void unexpected_trap(uint32_t cause, uint32_t epc, uint32_t tval)
{
    (void)tval;
    caught = cause;
    caught_epc = epc;
    csr_write(mepc, epc + ((*(uint16_t *)epc & 3) == 3 ? 4 : 2));       // 跳过出错的那一条
}

#define CHECK(what, ok) do { if (!(ok)) { printf("FAIL %s\n", what); exit(1); } } while (0)

int main(void)
{
    software_handler(on_soft);
    timer_handler(on_timer);
    irq_on();
    MSIP = 1;
    while (!soft) { }
    CHECK("software interrupt", soft == 1);

    const uint64_t t0 = time_now();
    timer_at(t0 + 2000);
    wait_for_interrupt();
    CHECK("timer interrupt after wfi", timer == 1 && time_now() - t0 >= 2000);

    uart_init(0);
    irq_handler(IRQ_UART, 3, on_uart);
    UART_IER = 2;
    while (!uart) { }
    CHECK("claim returns the source", order[0] == IRQ_UART);

    const uint32_t was = irq_off();                                     // 关掉总开关，软件中断要等
    MSIP = 1;
    for (int i = 0; i < 50; i++)
        __asm__ volatile("nop");
    CHECK("masked while off", soft == 1);
    irq_restore(was);
    while (soft != 2) { }

    __asm__ volatile(".4byte 0xffffffff");                              // 非法指令
    CHECK("illegal instruction", caught == 2);
    (void)REG32(0x10080000);                                            // 没有设备的地址
    CHECK("load access fault", caught == 5);
    REG32(0x40000000) = 1;
    CHECK("store access fault", caught == 7);
    __asm__ volatile("lw t0, 2(%0)" : : "r"(RAM_BASE) : "t0");             // 用 C 写的话，编译器会拆成两条 lhu
    CHECK("misaligned load", caught == 4);

    GPIO_OUT = 0x1234;
    CHECK("gpio", GPIO_OUT == 0x1234);
    CHECK("time does not go backwards", time_now() > t0);
    while (!(UART_LSR & LSR_TEMT)) { }
    printf("all good\n");
    return 0;
}
