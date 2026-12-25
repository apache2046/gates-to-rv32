// 练习：补全环形缓冲的三个函数 count、put、take，别的都不用动。
#include "serial.h"

#ifdef __riscv_zicsr
#define SIZE 128u                                      // 2 的幂：下标可以一直加下去，取低几位就是位置

typedef struct {
    volatile uint32_t head, tail;                      // 一共放进去几个、取走几个。head 只有放的一方改，tail 只有取的一方改
    volatile uint8_t  data[SIZE];
} ring_t;

static ring_t rx, tx;
volatile uint32_t serial_lost, serial_irqs;

// 现在缓冲里有几个。空的时候是 0，满的时候是 SIZE：128 个位置都要用得上
static uint32_t count(const ring_t *r)
{
    (void)r;
    return 0;                                          // 在这里写
}

// 放进去一个。调用的人已经看过，还有地方。提醒：对方随时可能在你的两句话之间来看
static void put(ring_t *r, uint8_t c)
{
    (void)r, (void)c;                                  // 在这里写
}

// 取走最早的一个。调用的人已经看过，不是空的
static uint8_t take(ring_t *r)
{
    (void)r;
    return 0;                                          // 在这里写
}

static void on_uart(void)
{
    serial_irqs++;
    for (uint8_t why; !((why = UART_IIR) & 1); ) {     // 第 0 位为 0：还有事。一次把所有的原因都处理完
        switch (why & 0x0e) {
        case 0x06:                                     // 线路出错：读一次 LSR 就清掉了
            if (UART_LSR & 0x02)
                serial_lost++;
            break;
        case 0x04:                                     // 收够了触发的个数
        case 0x0c:                                     // 不够多，但是等太久了
            while (UART_LSR & LSR_DR) {
                const uint8_t c = UART_RBR;
                if (count(&rx) < SIZE)
                    put(&rx, c);
                else
                    serial_lost++;
            }
            break;
        case 0x02:                                     // 发送 FIFO 空了：最多塞 16 个
            for (int i = 0; i < 16 && count(&tx); i++)
                UART_THR = take(&tx);
            if (!count(&tx))
                UART_IER = 0x05;                       // 没有东西要发，就别再来问
            break;
        }
    }
}

void serial_init(uint32_t divisor, int priority)
{
    uart_init(divisor);
    UART_FCR = 0x87;                                   // 收到 8 个中断一次，剩下 8 个的位置给“来不及”的时候用
    UART_IER = 0x05;                                   // 收到了，线路出错
    irq_handler(IRQ_UART, priority, on_uart);
}

int serial_read(void)
{
    return count(&rx) ? take(&rx) : -1;
}

void serial_write(const void *data, uint32_t n)
{
    for (const uint8_t *p = data; n; n--) {
        if (count(&tx) == SIZE) {                      // 满了：打开发送中断，等处理函数腾出地方
            UART_IER = 0x07;
            while (count(&tx) == SIZE) { }
        }
        put(&tx, *p++);
    }
    UART_IER = 0x07;                                   // 有东西要发了。FIFO 要是空着，马上就来一次中断
}

void serial_puts(const char *s)
{
    uint32_t n = 0;
    while (s[n])
        n++;
    serial_write(s, n);
}

uint32_t serial_room(void)
{
    return SIZE - count(&tx);
}

void serial_flush(void)
{
    while (count(&tx) || !(UART_LSR & LSR_TEMT)) { }
}
#endif
