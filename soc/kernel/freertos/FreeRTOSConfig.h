// FreeRTOSConfig.h —— 告诉 FreeRTOS 这颗芯片是什么样、要它的哪些功能。每个用 FreeRTOS 的工程都要自己写这个文件。
#pragma once

// ── 这颗芯片 ──
#define configCPU_CLOCK_HZ          50000000
#define configTICK_RATE_HZ          5000            // 每 10000 个周期一个节拍，和小内核一样
#define configMTIME_BASE_ADDRESS    0x0200bff8UL    // CLINT 的 mtime
#define configMTIMECMP_BASE_ADDRESS 0x02004000UL    // CLINT 的 mtimecmp
#define configISR_STACK_SIZE_WORDS  256             // 中断处理函数有自己的栈，不占任务的

// ── 要哪些功能 ──
#define configUSE_PREEMPTION                1
#define configUSE_TIME_SLICING              1
#define configMAX_PRIORITIES                8
#define configMINIMAL_STACK_SIZE            128
#define configTICK_TYPE_WIDTH_IN_BITS       TICK_TYPE_WIDTH_32_BITS
#define configSUPPORT_STATIC_ALLOCATION     1                   // 任务和队列的内存由程序自己给
#define configSUPPORT_DYNAMIC_ALLOCATION    0
#define configKERNEL_PROVIDED_STATIC_MEMORY 1                   // 空闲任务的由内核给
#define configUSE_MUTEXES                   1
#define configUSE_COUNTING_SEMAPHORES       1
#define configUSE_IDLE_HOOK                 0
#define configUSE_TICK_HOOK                 0
#define configCHECK_FOR_STACK_OVERFLOW      2                   // 每次换人时看一眼栈底的记号，和小内核里的做法相同

#define INCLUDE_vTaskDelay                  1
#define INCLUDE_vTaskDelete                 1

#ifndef __ASSEMBLER__
void assert_failed(const char *file, int line);
#define configASSERT(x)                     do { if (!(x)) assert_failed(__FILE__, __LINE__); } while (0)
#endif
