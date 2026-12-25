// 小核用的运行环境：接口和 cpu/bench/runtime/rt.h 一样，只是周期数从定时器里读。
// 这几颗核没有 mcycle；测试台的定时器 mtime（0x0200_BFF8）每个周期加 1，读它得到的是同一个数。
#pragma once
#include <stdint.h>

int  rt_printf(const char *fmt, ...);
void rt_putchar(char c);

static inline uint32_t rt_cycles(void)       { return *(volatile uint32_t *)0x0200bff8; }
static inline uint32_t rt_instructions(void) { return 0; }                                  // 没有 minstret
#define rt_csr(name) rt_cycles()                                                            // Dhrystone 只问 mcycle

static inline void rt_start(void) { __asm__ volatile("slti x0, x0, 1" ::: "memory"); }
static inline void rt_stop(void)  { __asm__ volatile("slti x0, x0, 2" ::: "memory"); }
