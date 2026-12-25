// lib.h —— 这个目录里的 C 文件提供的全部函数。没有用到的，链接时会丢掉，不占地方。
#pragma once
#include "soc.h"

// ── uart.c：一次一个字节，发不出去就等 ──
void uart_putc(char c);
void uart_puts(const char *s);
int  uart_poll(void);                   // 有收到的字节就返回它，没有就返回 −1，不等
char uart_getc(void);                   // 等到有一个字节
void uart_init(uint32_t divisor);       // 8N1，打开 FIFO；divisor = 时钟 ÷ (16 × 波特率)，0 = 不改

// ── printf.c：小号的 printf，认识 %c %s %d %u %x %%，可以带宽度和前导 0（%08x）。要完整的：make … NEWLIB=1 ──
int  printf(const char *fmt, ...) __attribute__((format(printf, 1, 2)));

// ── exit.c ──
void exit(int code) __attribute__((noreturn));      // 0 = 正常；通过关机口告诉仿真程序
void _exit(int code) __attribute__((noreturn));     // 同上，但是不等 newlib 把攒着的字发完

// ── irq.c + trap.S：中断。处理函数就是普通的 C 函数，没有参数，没有返回值 ──
typedef void (*handler_t)(void);
void irq_handler(int source, int priority, handler_t fn);   // 外部中断：登记并打开，source 是 IRQ_…，priority 1 – 7
void timer_handler(handler_t fn);                           // 定时器中断
void software_handler(handler_t fn);                        // 软件中断
static inline void     irq_on(void)               { csr_set(mstatus, 8); }          // 总开关
static inline uint32_t irq_off(void)              { uint32_t s; __asm__ volatile("csrrci %0, mstatus, 8" : "=r"(s) : : "memory"); return s; }
static inline void     irq_restore(uint32_t s)    { __asm__ volatile("" : : : "memory"); csr_set(mstatus, s & 8); }     // 和 irq_off 配成一对
static inline void     wait_for_interrupt(void)   { __asm__ volatile("wfi"); }

// ── timer.c ──
uint64_t time_now(void);                            // mtime
void     timer_at(uint64_t when);                   // 到这一刻请求定时器中断；~0ull = 不要了
void     delay(uint32_t ticks);                     // 原地等
static inline uint32_t cycles(void)       { return csr_read(mcycle); }
static inline uint32_t instructions(void) { return csr_read(minstret); }
