// 检查练习 timeout：先逐条考规矩，再让“给”的时刻一点一点扫过期限，看账对不对得上。
#include "kernel.h"

bool sem_take_for(sem_t *s, uint32_t n);

#define NEVER 0xffffffffu

STACK(stack_a, 256);
STACK(stack_b, 256);
STACK(stack_c, 256);
static task_t a, b, c;
static sem_t s;
static volatile bool got_a, got_b;
static volatile uint32_t took_a, took_b, gives;
static uint32_t limit_a, limit_b;

static void expect(const char *what, uint32_t got, uint32_t want)
{
    if (got == want)
        return;
    irq_off();
    printf("FAIL  timeout: %s: got %u, want %u\n", what, got, want);
    exit(1);
}

static void taker_a(void *arg)
{
    (void)arg;
    const uint32_t t0 = ticks;
    got_a = sem_take_for(&s, limit_a);
    took_a = ticks - t0;
}

static void taker_b(void *arg)
{
    (void)arg;
    const uint32_t t0 = ticks;
    got_b = sem_take_for(&s, limit_b);
    took_b = ticks - t0;
}

static uint32_t give_at, hold;
static void giver(void *arg)                    // 到第 give_at 个节拍给一个，然后占着处理器 hold 个节拍
{
    (void)arg;
    task_sleep_until(give_at);
    sem_give(&s);
    gives++;
    while (ticks - give_at < hold) { }
}

static void late_giver(void *arg)               // 第 4 个节拍起，再过 arg 个周期才给
{
    task_sleep_until(4);
    const uint32_t t0 = cycles();
    while (cycles() - t0 < (uint32_t)arg) { }
    sem_give(&s);
    gives++;
}

static void guard(void *arg)                    // 没有期限的写法会永远等下去，得有人来说一声
{
    (void)arg;
    task_sleep_until(40);
    expect("nobody gives, 40 ticks later: is it still waiting", took_a == NEVER, false);
}

static void reset(void)
{
    sem_init(&s, 0);
    got_a = got_b = false;
    took_a = took_b = NEVER;
    gives = ticks = 0;
}

// a 最多等 la 个节拍，b 最多等 lb 个（0 = 没有 b）；第 at 个节拍给一个（0 = 不给）
static void run(uint32_t la, uint32_t lb, uint32_t at, uint32_t hog)
{
    reset();
    limit_a = la, limit_b = lb, give_at = at, hold = hog;
    task_create(&a, "a", 2, taker_a, 0, stack_a, 256);
    if (lb)
        task_create(&b, "b", 1, taker_b, 0, stack_b, 256);
    if (at)
        task_create(&c, "c", 3, giver, 0, stack_c, 256);
    kernel_run();
}

int main(void)
{
    tick_cycles = 3000;

    reset();
    limit_a = 5;
    task_create(&a, "a", 2, taker_a, 0, stack_a, 256);
    task_create(&c, "guard", 3, guard, 0, stack_c, 256);
    kernel_run();
    expect("nobody gives: the result", got_a, false);
    expect("nobody gives: ticks spent", took_a, 5);
    expect("nobody gives: the count afterwards", (uint32_t)s.count, 0);
    expect("nobody gives: tasks left in the waiting list", s.waiters != 0, 0);

    run(5, 0, 3, 0);
    expect("given at tick 3: the result", got_a, true);
    expect("given at tick 3: ticks spent", took_a, 3);
    expect("given at tick 3: the count afterwards", (uint32_t)s.count, 0);

    run(3, 0, 2, 4);                            // 第 2 个节拍就交到了手里，可是 c 占着处理器，a 到第 6 个节拍才能接着运行
    expect("given in time, but the taker runs late: the result", got_a, true);
    expect("given in time, but the taker runs late: the count", (uint32_t)s.count, 0);

    run(2, 6, 4, 0);                            // a 先到点；b 等到了
    expect("two takers, the first times out: its result", got_a, false);
    expect("two takers, the first times out: ticks spent", took_a, 2);
    expect("two takers, the second gets it: its result", got_b, true);
    expect("two takers, the second gets it: ticks spent", took_b, 4);

    run(5, 5, 3, 0);                            // 只给一个：更急的 a 拿到，b 到点
    expect("one for two: the more urgent task", got_a, true);
    expect("one for two: the other task", got_b, false);

    reset();
    s.count = 1;
    limit_a = 0;
    task_create(&a, "a", 1, taker_a, 0, stack_a, 256);
    kernel_run();
    expect("n = 0 and there is one: the result", got_a, true);
    task_create(&a, "a", 1, taker_a, 0, stack_a, 256);
    kernel_run();
    expect("n = 0 and there is none: the result", got_a, false);

    uint32_t in_time = 0, too_late = 0;
    limit_a = 5;
    for (uint32_t i = 0; i < 200; i++) {        // 期限是第 5 个节拍；给的时刻从第 4 个节拍起，每次晚 20 个周期
        reset();
        task_create(&a, "a", 2, taker_a, 0, stack_a, 256);
        task_create(&c, "c", 3, late_giver, (void *)(20 * i), stack_c, 256);
        kernel_run();
        expect("sweep: taken + left", (uint32_t)got_a + (uint32_t)s.count, gives);
        if (got_a)
            in_time++;
        else
            too_late++;
    }
    if (!in_time || !too_late) {
        printf("FAIL  timeout: the sweep never crossed the deadline (%u before, %u after)\n", in_time, too_late);
        return 1;
    }
    printf("sweep: given in time %u times, too late %u times, nothing lost\n", in_time, too_late);
    return 0;
}
