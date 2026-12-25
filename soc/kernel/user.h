// user.h —— U 态的程序能向内核要的几样东西。每个函数里只有一条 ecall，真正干活的在 user.c。
// 约定和 RISC-V 上的 Linux 一样：编号放 a7，参数从 a0 开始放，结果从 a0 拿回来。
#pragma once
#include "lib.h"

enum { SYS_EXIT, SYS_WRITE, SYS_SLEEP, SYS_TICKS, SYS_NUMBER };

static inline uint32_t ecall(uint32_t number, uint32_t arg0, uint32_t arg1)
{
    register uint32_t a7 __asm__("a7") = number;
    register uint32_t a0 __asm__("a0") = arg0;
    register uint32_t a1 __asm__("a1") = arg1;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1), "r"(a7) : "memory");
    return a0;
}

static inline void     u_exit(void)                          { ecall(SYS_EXIT, 0, 0); }
static inline uint32_t u_write(const char *p, uint32_t n)    { return ecall(SYS_WRITE, (uint32_t)p, n); }   // 返回写了几个字节，−1 = 不行
static inline void     u_sleep(uint32_t n)                   { ecall(SYS_SLEEP, n, 0); }
static inline uint32_t u_ticks(void)                         { return ecall(SYS_TICKS, 0, 0); }

static inline void u_puts(const char *s)
{
    uint32_t n = 0;
    while (s[n])
        n++;
    u_write(s, n);
}
