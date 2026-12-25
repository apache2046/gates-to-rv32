// 官方的 FreeRTOS 内核在这颗芯片上跑：先是和 ksched 一样的三个任务，再量和 kcost 一样的几个动作。
// FreeRTOS 的源代码要先下载：python3 tools/setup_freertos.py
#include "lib.h"
#include "FreeRTOS.h"
#include "task.h"
#include "semphr.h"

#define N 200

extern void freertos_risc_v_trap_handler(void);

static StaticTask_t tcb[4];                                     // TCB 和栈都由程序给
static StackType_t stacks[4][256];
static StaticSemaphore_t sem_memory[3];
static SemaphoreHandle_t ping, pong, lock;
volatile uint32_t mark;                                         // 从外面看得见的记号

static TaskHandle_t start(int i, TaskFunction_t fn, const char *name, UBaseType_t prio)
{
    return xTaskCreateStatic(fn, name, 256, 0, prio, stacks[i], &tcb[i]);
}

static void work(uint32_t n)
{
    for (volatile uint32_t i = 0; i < n; i++) { }
}

// ── 和 ksched 一样的三个任务 ──
static void low_task(void *arg)
{
    (void)arg;
    work(12000);
    vTaskDelete(0);
}

static void high_task(void *arg)
{
    (void)arg;
    for (int i = 0; i < 6; i++) {
        work(500);
        mark = i;
        vTaskDelay(3);
    }
    vTaskDelete(0);
}

// ── 和 kcost 一样的量法 ──
static volatile uint32_t first, average;
#define MEASURE(action) do {                                            \
        uint32_t t0_ = cycles();                                        \
        action;                                                         \
        first = cycles() - t0_;                                         \
        t0_ = cycles();                                                 \
        for (int i_ = 0; i_ < N; i_++)                                  \
            action;                                                     \
        average = (cycles() - t0_) / N;                                 \
    } while (0)

static void other_task(void *arg)                               // 陪练
{
    (void)arg;
    for (int i = 0; i <= N; i++)
        taskYIELD();
    for (int i = 0; i <= N; i++) {
        xSemaphoreTake(ping, portMAX_DELAY);
        xSemaphoreGive(pong);
    }
    vTaskDelete(0);
}

static void main_task(void *arg)
{
    (void)arg;
    start(1, low_task, "A", 1);
    start(2, low_task, "B", 1);
    start(3, high_task, "H", 3);
    while (uxTaskGetNumberOfTasks() > 2)                        // 剩下自己和空闲任务
        vTaskDelay(1);
    printf("three tasks done at tick %u\n", (unsigned)xTaskGetTickCount());

    start(1, other_task, "other", 2);
    MEASURE(taskYIELD());
    printf("yield, there and back   first %4u   then %3u   (%u per switch)\n", first, average, average / 2);
    MEASURE({ xSemaphoreGive(ping); xSemaphoreTake(pong, portMAX_DELAY); });
    printf("semaphore ping-pong     first %4u   then %3u   (%u per switch)\n", first, average, average / 2);
    MEASURE({ xSemaphoreGive(ping); xSemaphoreTake(ping, portMAX_DELAY); });
    printf("give + take, no switch  first %4u   then %3u\n", first, average);
    MEASURE({ xSemaphoreTake(lock, portMAX_DELAY); xSemaphoreGive(lock); });
    printf("lock + unlock           first %4u   then %3u\n", first, average);
    exit(0);
}

int main(void)
{
    csr_write(mtvec, freertos_risc_v_trap_handler);             // 换上 FreeRTOS 自己的 trap 入口
    ping = xSemaphoreCreateCountingStatic(10, 0, &sem_memory[0]);
    pong = xSemaphoreCreateCountingStatic(10, 0, &sem_memory[1]);
    lock = xSemaphoreCreateMutexStatic(&sem_memory[2]);
    start(0, main_task, "main", 2);
    vTaskStartScheduler();                                      // 不会回来
    return 1;
}

void assert_failed(const char *file, int line)
{
    irq_off();
    printf("FAIL  configASSERT, %s:%d\n", file, line);
    exit(1);
}

void vApplicationStackOverflowHook(TaskHandle_t task, char *name)
{
    (void)task;
    irq_off();
    printf("FAIL  stack overflow in task %s\n", name);
    exit(1);
}
