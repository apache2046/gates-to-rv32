// 内核的每个动作花多少个周期。每一项重复 N 次取平均；第一次另外列出来，那时 cache 里还没有这段代码。
#include "kernel.h"
#include "user.h"

#define N 200

STACK(stack_a, 256);
STACK(stack_b, 256);
STACK(user_stack, 256);
static task_t a, b;
static sem_t ping, pong;
static mutex_t lock;
static volatile uint32_t first, total;

// 量一段代码：做一次记进 first，再做 N 次，平均值记进 total
#define MEASURE(action) do {                                            \
        uint32_t t0_ = cycles();                                        \
        action;                                                         \
        first = cycles() - t0_;                                         \
        t0_ = cycles();                                                 \
        for (int i_ = 0; i_ < N; i_++)                                  \
            action;                                                     \
        total = (cycles() - t0_) / N;                                   \
    } while (0)

static void yield_a(void *arg) { (void)arg; MEASURE(task_yield()); }
static void yield_b(void *arg) { (void)arg; for (int i = 0; i <= N; i++) task_yield(); }

static void ping_a(void *arg)  { (void)arg; MEASURE({ sem_give(&ping); sem_take(&pong); }); }
static void ping_b(void *arg)  { (void)arg; for (int i = 0; i <= N; i++) { sem_take(&ping); sem_give(&pong); } }

static void mutex_a(void *arg) { (void)arg; MEASURE({ mutex_lock(&lock); mutex_unlock(&lock); }); }
static void sem_a(void *arg)   { (void)arg; MEASURE({ sem_give(&ping); sem_take(&ping); }); }

static void empty_a(void *arg) { (void)arg; MEASURE(__asm__ volatile("")); }

static void syscall_a(void *arg)                // U 态不许读 mcycle，用计数器的只读影子 cycle；main 已经放行
{
    (void)arg;
    uint32_t t0 = csr_read(cycle);
    u_ticks();
    first = csr_read(cycle) - t0;
    t0 = csr_read(cycle);
    for (int i = 0; i < N; i++)
        u_ticks();
    total = (csr_read(cycle) - t0) / N;
}

static void report(const char *what, uint32_t switches)
{
    printf("%s  first %4u   then %3u", what, first, total);
    if (switches)
        printf("   (%u per switch)", total / switches);
    printf("\n");
}

int main(void)
{
    csr_write(mcounteren, 1);                   // 允许 U 态读 cycle
    tick_cycles = 10000000;                     // 量的时候不要节拍来打扰

    task_create(&a, "A", 1, empty_a, 0, stack_a, 256);
    kernel_run();
    report("empty loop            ", 0);

    task_create(&a, "A", 1, yield_a, 0, stack_a, 256);
    task_create(&b, "B", 1, yield_b, 0, stack_b, 256);
    kernel_run();
    report("yield, there and back ", 2);

    sem_init(&ping, 0);
    sem_init(&pong, 0);
    task_create(&a, "A", 1, ping_a, 0, stack_a, 256);
    task_create(&b, "B", 1, ping_b, 0, stack_b, 256);
    kernel_run();
    report("semaphore ping-pong   ", 2);

    sem_init(&ping, 0);
    task_create(&a, "A", 1, sem_a, 0, stack_a, 256);
    kernel_run();
    report("give + take, no switch", 0);

    task_create(&a, "A", 1, mutex_a, 0, stack_a, 256);
    kernel_run();
    report("lock + unlock         ", 0);

    user_create(&a, "A", 1, syscall_a, 0, user_stack, 256, stack_a, 256);
    kernel_run();
    report("system call           ", 0);
    return 0;
}
