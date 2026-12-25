// 把前面的东西装到一起：键盘中断把字符放进队列，shell 一个一个取出来，凑成一行，照着做。
//   make run-kshell KEYS=      键盘就是串口（先按 Ctrl-A 再按 x 退出）
//   make run-kshell            照剧本 kernel/demos/kshell.keys 来
#include <string.h>
#include "kernel.h"
#include "user.h"

STACK(shell_stack, 256);
STACK(beat_stack, 256);
STACK(burn_stack, 256);
STACK(bad_stack, 256);
STACK(bad_user_stack, 128);
static task_t shell, beat, burn, bad;
static queue_t keys;
static uint32_t key_slots[16];
static volatile bool quit, burning;
static uint32_t beats;

static void on_key(void)                        // 串口中断：收下，放进队列，走人。认命令是任务的事
{
    while (UART_LSR & LSR_DR)
        queue_try_put(&keys, UART_RBR);         // 队列满了，这个字符就不要了：中断里不能等
}

static void beat_task(void *arg)                // 最急，但每次只干一点点：每 5 个节拍，把灯上的数加 1
{
    (void)arg;
    for (uint32_t when = ticks; !quit; task_sleep_until(when += 5))
        GPIO_OUT = ++beats;
}

static void burn_task(void *arg)                // 最不急，空着的处理器全归它
{
    (void)arg;
    while (burning) { }
}

static void bad_task(void *arg)                 // 在 U 态，去碰不该碰的
{
    (void)arg;
    u_puts("bad: reading mstatus\n");
    (void)csr_read(mstatus);
}

static void show_tasks(void)
{
    uint32_t total = 0;
    for (const task_t *t = all_tasks; t; t = t->all)
        total += t->run;
    const uint32_t part = total / 100;          // 百分之一的时间是多少个周期
    printf("name    prio  state      cpu   stack\n");
    for (const task_t *t = all_tasks; t; t = t->all) {
        uint32_t left = 0;
        while (left < t->words && t->stack[left] == PAINT)
            left++;
        printf("%s", t->name);
        for (uint32_t n = strlen(t->name); n < 8; n++)
            printf(" ");
        printf("%4d  %s  %3u%%", t->prio, t == current ? "running " : t->in == &ready ? "ready   " : t->in == &sleeping ? "sleeping" : "waiting ", t->run / part);
        if (t->words)
            printf("   %u / %u", 4 * (t->words - left), 4 * t->words);
        printf("\n");
    }
}

static void obey(const char *cmd)
{
    if (strcmp(cmd, "ps") == 0) {
        show_tasks();
    } else if (strcmp(cmd, "burn") == 0) {
        if (!burning) {
            burning = true;
            task_create(&burn, "burn", 1, burn_task, 0, burn_stack, 256);
        }
    } else if (strcmp(cmd, "bad") == 0) {
        user_create(&bad, "bad", 4, bad_task, 0, bad_user_stack, 128, bad_stack, 256);
    } else if (strcmp(cmd, "quit") == 0) {
        quit = true;
        burning = false;
    } else {
        printf("commands: ps burn bad quit\n");
    }
}

static void shell_task(void *arg)
{
    (void)arg;
    char line[32];
    while (!quit) {
        uint32_t n = 0;
        printf("$ ");
        for (;;) {
            const char c = (char)queue_get(&keys);      // 没有按键的时候，shell 一个周期也不占
            if (c == '\r' || c == '\n')
                break;
            uart_putc(c);
            if (n < sizeof line - 1)
                line[n++] = c;
        }
        line[n] = 0;
        printf("\n");
        obey(line);
    }
}

int main(void)
{
    queue_init(&keys, key_slots, 16);
    uart_init(0);
    irq_handler(IRQ_UART, 1, on_key);
    UART_IER = 1;                               // 收到字节就请求中断
    task_create(&shell, "shell", 2, shell_task, 0, shell_stack, 256);
    task_create(&beat, "beat", 3, beat_task, 0, beat_stack, 256);
    kernel_run();
    printf("bye\n");
    return 0;
}
