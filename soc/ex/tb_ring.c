// 练习 ring 的测试程序：一边忙别的，一边收 300 个字（比缓冲大得多，下标要绕好几圈），再一口气交出去。
// 然后单独考 put 和 take：每次晚一个周期打断一次，把两个函数里的每一处都断一遍。
// 屏幕上打印出来的，和 ex/tb_ring.txt 逐字比较。
#include "serial.c"                                     // 读者写的那一份：要单独调用里面的 put 和 take

#define N 300
static volatile uint32_t sink;

static void work(void)                                  // 大约四千个周期，够对方打二十五个字
{
    uint32_t x = 1;
    for (int i = 0; i < 1000; i++)
        x = x * 1103515245u + 12345u;
    sink = x;
}

// ── 中断里扮演对方。put 的对方是取的人，take 的对方是放的人 ──
static ring_t probe;
static volatile uint32_t came, wrong;

static void taker(void)                                 // 看见有一个了，它就应当已经是新的
{
    timer_at(~0ull);
    came = 1;
    if (count(&probe) == 1 && probe.data[probe.tail % SIZE] != 'b')
        wrong++;
}

static void putter(void)                                // 看见有空位了，那里旧的就应当已经被读走
{
    timer_at(~0ull);
    came = 1;
    if (count(&probe) < SIZE)
        put(&probe, 'b');
}

static void interrupted(void)
{
    wrong = 0;
    timer_handler(taker);
    for (uint32_t d = 0; d < 300; d++) {
        probe.head = probe.tail = d;                    // 空的，那个位置上留着旧的内容
        probe.data[d % SIZE] = 'a';
        came = 0;
        timer_at(time_now() + d);
        put(&probe, 'b');
        while (!came) { }
    }
    printf("put,  interrupted at 300 moments: %u times the other side took a character that was not there yet\n", wrong);
    wrong = 0;
    timer_handler(putter);
    for (uint32_t d = 0; d < 300; d++) {
        probe.tail = d;                                 // 满的
        probe.head = d + SIZE;
        probe.data[d % SIZE] = 'a';
        came = 0;
        timer_at(time_now() + d);
        if (take(&probe) != 'a')
            wrong++;
        while (!came) { }
    }
    printf("take, interrupted at 300 moments: %u times the character was overwritten before it was read\n", wrong);
}

int main(void)
{
    static char text[N];
    uint32_t n = 0;

    serial_init(0, 3);
    irq_on();
    serial_puts("ready\n");                             // 键盘看见它才开始打字
    for (int round = 0; round < 40 && n < N; round++) {
        work();
        for (int c; n < N && (c = serial_read()) >= 0; )
            text[n++] = (char)c;
    }
    serial_write(text, n);                              // 比发送缓冲大：中途一定会满
    serial_flush();
    UART_IER = 0;
    printf("%u characters, lost %u\n", n, serial_lost);
    interrupted();
    return 0;
}
