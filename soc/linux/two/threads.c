// threads.c —— 两个线程轮流跑。调用 both 的是第一个线程，worker 是第二个；换人在 switch.S 和这里的 schedule 里。
#include "threads.h"

volatile uint32_t switches;
static void (*volatile job)(int);
static volatile int done;                       // worker 做完了
static uint32_t *other;                         // 没有在跑的那个线程的 sp
static uint32_t stack[512] __attribute__((aligned(16)));

__attribute__((weak)) void switched_from(uint32_t pc) { (void)pc; }

static void worker(void)
{
    job(1);
    done = 1;
    for (;;) { }
}

// switch.S 存好寄存器以后调用：收下旧线程的 sp，交回新线程的 sp。sp[0] 是旧线程的 mepc
uint32_t *schedule(uint32_t *sp, uint32_t cause, uint32_t tval)
{
    static uint32_t dice = 1;
    if (cause != 0x80000007) {                  // 不是定时器：程序自己出错了
        printf("\n[异常] mcause = %d，mepc = 0x%08x，mtval = 0x%08x\n", (int)cause, sp[0], tval);
        _exit(100 + (int)(cause & 31));
    }
    switches++;
    switched_from(sp[0]);
    dice = dice * 1103515245u + 12345u;
    timer_at(time_now() + 300 + (dice >> 16 & 511));
    uint32_t *next = other;
    other = sp;
    return next;
}

void both(void (*work)(int me))
{
    job = work, done = 0, switches = 0;
    other = stack + 512 - 32;                   // 给 worker 造一个“刚被换下来”的样子，
    other[0] = (uint32_t)worker;                // 第一次换到它时，就从 worker 的第一条指令开始
    csr_set(mie, 1 << 7);
    timer_at(time_now() + 300);
    irq_on();
    work(0);
    while (!done) { }                           // 自己这份做完了，等另一个
    irq_off();
    timer_at(~0ull);
}
