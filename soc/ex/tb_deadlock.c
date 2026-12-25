// 检查练习 deadlock：三个任务围着三个账户转圈转账，节拍的长短每一轮都换，让换人落在各种地方。
#include "account.h"

enum { N = 3, ROUNDS = 40, TIMES = 8, START = 1000 };
STACK(stacks, N * 256);
static task_t t[N];
static account_t acc[N + 2];                    // 多出来的两个用来考“互不相干”
static uint32_t busy, quiet_ticks, seen;
static bool slow, both_held;                    // 最后一关：t[0] 点钞点得很慢；它手里有没有同时拿着两把锁

void count_money(void)
{
    for (volatile uint32_t i = 0; i < 20; i++) { }
    busy++;
    if (slow && current == &t[0]) {
        both_held |= acc[0].lock.owner == current && acc[1].lock.owner == current;
        task_sleep(5);
    }
}

static int who(const account_t *a) { return a ? (int)(a - acc) : -1; }

static void watchdog(void)                      // 很久没有人干活了：死锁。说清楚谁拿着谁
{
    if (busy != seen) {
        seen = busy;
        quiet_ticks = 0;
    } else if (++quiet_ticks == 50) {
        printf("FAIL  deadlock: nobody has moved for 50 ticks\n");
        for (int i = 0; i < N; i++)
            if (t[i].wants)
                printf("      task %s holds the lock of account %d and waits for account %d\n", t[i].name,
                       who((const account_t *)t[i].held), who((const account_t *)t[i].wants));
        exit(1);
    }
}

static void clerk(void *arg)                    // 0 号从账户 0 转到 1，1 号从 1 转到 2，2 号从 2 转到 0
{
    const int i = (int)arg;
    for (int k = 0; k < TIMES; k++) {
        transfer(&acc[i], &acc[(i + 1) % N], 10 * (i + 1));
        task_yield();
    }
}

static bool passed;
static void slow_clerk(void *arg)               // 从账户 0 转到 1，每次点钞都睡 5 个节拍
{
    (void)arg;
    slow = true;
    transfer(&acc[0], &acc[1], 1);
    slow = false;
}

static void neighbour(void *arg)                // 也要用账户 1，该等就等
{
    (void)arg;
    transfer(&acc[1], &acc[2], 1);
}

static void stranger(void *arg)                 // 这时账户 3、4 之间的转账不该受影响；自己转给自己也不该卡住
{
    (void)arg;
    const uint32_t t0 = ticks;
    transfer(&acc[N], &acc[N + 1], 1);
    transfer(&acc[N], &acc[N], 7);
    passed = ticks - t0 < 4;
}

int main(void)
{
    static const char *const name[N] = {"A", "B", "C"};
    tick_hook = watchdog;
    for (int i = 0; i < N + 2; i++)
        acc[i].money = START;
    for (int r = 0; r < ROUNDS; r++) {
        tick_cycles = 1500 + 37 * r;
        for (int i = 0; i < N; i++)
            task_create(&t[i], name[i], 1, clerk, (void *)i, stacks + i * 256, 256);
        kernel_run();
    }
    int total = 0;
    for (int i = 0; i < N; i++)
        total += acc[i].money;
    if (total != N * START || acc[0].money != START + ROUNDS * TIMES * (30 - 10)) {
        printf("FAIL  deadlock: the money is wrong: %d %d %d\n", acc[0].money, acc[1].money, acc[2].money);
        return 1;
    }
    task_create(&t[0], "slow", 2, slow_clerk, 0, stacks, 256);
    task_create(&t[1], "neighbour", 1, neighbour, 0, stacks + 256, 256);
    task_create(&t[2], "stranger", 1, stranger, 0, stacks + 512, 256);
    kernel_run();
    if (!both_held) {
        printf("FAIL  deadlock: count_money was never called with both accounts locked\n");
        return 1;
    }
    if (!passed) {
        printf("FAIL  deadlock: a transfer between two other accounts had to wait\n");
        return 1;
    }
    printf("%d transfers in %d rounds, no deadlock, the money is right\n", N * TIMES * ROUNDS, ROUNDS);
    return 0;
}
