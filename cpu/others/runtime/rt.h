// 顶替 cpu/bench/runtime/rt.h：只有取时间的办法不同。
// 有的核没有 mcycle 这个 CSR，所以时间从一个外设里读（CLINT 的 mtime，测试台让它每个周期加 1）。
#pragma once
#include <stdint.h>

int  rt_printf(const char *fmt, ...);
void rt_putchar(char c);

#define rt_csr(name) (*(volatile uint32_t *)0x0200BFF8)
static inline uint32_t rt_cycles(void)       { return rt_csr(mcycle); }
static inline uint32_t rt_instructions(void) { return rt_csr(minstret); }

// 测试台看见这两条指令退休，就开始、停止计数。它们写 x0，对任何 RISC-V 处理器都是空操作
static inline void rt_start(void) { __asm__ volatile("slti x0, x0, 1" ::: "memory"); }
static inline void rt_stop(void)  { __asm__ volatile("slti x0, x0, 2" ::: "memory"); }
