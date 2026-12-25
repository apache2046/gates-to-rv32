// 小程序共用的运行环境：打印、计时、给测试台看的记号。
#pragma once
#include <stdint.h>

int  rt_printf(const char *fmt, ...);           // 只认 %c %s %d %u %x（可带 l、宽度、前导 0）
void rt_putchar(char c);                        // 串口 0x1000_0000，16550

#define rt_csr(name) ({ uint32_t v_; __asm__ volatile("csrr %0, " #name : "=r"(v_)); v_; })
static inline uint32_t rt_cycles(void)       { return rt_csr(mcycle); }
static inline uint32_t rt_instructions(void) { return rt_csr(minstret); }

// 只量这两行之间的部分，不算开头的初始化和结尾的打印。它们是写 x0 的 slti：
// 对任何 RISC-V 处理器都是空操作（规范叫 HINT），测试台看见它们退休，就开始、停止计数。
static inline void rt_start(void) { __asm__ volatile("slti x0, x0, 1" ::: "memory"); }
static inline void rt_stop(void)  { __asm__ volatile("slti x0, x0, 2" ::: "memory"); }
