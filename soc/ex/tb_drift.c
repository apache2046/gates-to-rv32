// 检查练习 drift：记下每一次 sample() 是在第几个节拍开始的，和理想的时刻比。
#include "kernel.h"

void sampler(void *arg);

enum { N = 16, LATE = 9 };                      // 第 9 次故意花 13 个节拍
STACK(stack, 256);
static task_t t;
static uint32_t at[N], calls;

void sample(void)
{
    static const uint8_t takes[N] = {2, 5, 0, 7, 3, 1, 6, 4, 2, 13, 5, 0, 7, 3, 8, 1};
    at[calls] = ticks;
    const uint32_t until = ticks + takes[calls];
    if (++calls == N)
        task_exit();
    while ((int32_t)(ticks - until) < 0) { }    // 忙着，不是睡着
}

static void watchdog(void)                      // 每个节拍来看一眼，别让它睡过头
{
    if (ticks < 2 * 10 * N)
        return;
    printf("FAIL  drift: only %u samples in %u ticks\n", calls, ticks);
    exit(1);
}

int main(void)
{
    tick_cycles = 2000;
    tick_hook = watchdog;
    task_create(&t, "sampler", 1, sampler, 0, stack, 256);
    kernel_run();
    int bad = 0;
    printf(" k  want  got\n");
    for (uint32_t k = 0; k < N; k++) {
        const uint32_t want = at[0] + 10 * k;
        const bool ok = k == LATE + 1 ? at[k] >= want + 3 && at[k] <= want + 5 : at[k] == want;     // 误了的那一次，晚一点点
        printf("%2u  %4u %4u%s\n", k, want, at[k], ok ? (k == LATE + 1 ? "  late, but it caught up" : "") : "  <-- wrong");
        bad += !ok;
    }
    if (bad)
        printf("FAIL  drift: %d of %d samples at the wrong time\n", bad, N);
    return bad != 0;
}
