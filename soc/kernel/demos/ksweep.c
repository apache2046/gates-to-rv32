// 扫一遍：让中断依次落在 sem_take 的每一条指令上，看有没有哪个位置会出事。
// giver 先把下一个节拍约在 n 个周期以后，睡下；taker 接着去取信号量，走到一半，节拍来了，giver 醒来给一个。
// n 从 FIRST 起每次加 1，中断就往后挪一点。每个位置打印一个字符：. 正常；X 给过了，可是 taker 没有醒。
#include "kernel.h"

#ifndef FIRST
#define FIRST 1
#endif
#ifndef COUNT
#define COUNT 480                               // 试多少个位置
#endif

STACK(taker_stack, 256);
STACK(giver_stack, 256);
static task_t taker, giver;
static sem_t item;
static volatile bool taken;
static char result[COUNT];

static void taker_task(void *arg)
{
    (void)arg;
    sem_take(&item);
    taken = true;
}

static void giver_task(void *arg)
{
    const uint32_t i = (uint32_t)arg;
    timer_at(time_now() + FIRST + i);
    task_sleep(1);
    sem_give(&item);
    task_sleep(2);                              // 这么久，足够 taker 醒来做完它的事
    result[i] = taken ? '.' : 'X';
    if (!taken)
        sem_give(&item);                        // 再给一次，把它救出来，好接着试下一个位置
}

int main(void)
{
    int bad = 0;
    for (int i = 0; i < COUNT; i++) {
        taken = false;
        sem_init(&item, 0);
        task_create(&giver, "giver", 2, giver_task, (void *)i, giver_stack, 256);
        task_create(&taker, "taker", 1, taker_task, 0, taker_stack, 256);
        kernel_run();
        bad += result[i] == 'X';
    }
    for (int i = 0; i < COUNT; i++)
        printf("%c%s", result[i], i % 80 == 79 || i == COUNT - 1 ? "\n" : "");
    printf("%d positions, %d of them lose the wake-up\n", COUNT, bad);
    return bad != 0;
}
