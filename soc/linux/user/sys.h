// sys.h —— 不用 C 标准库，直接向内核提要求。
// 系统调用的约定：编号放进 a7，参数从 a0 起依次放，执行 ecall。回来时结果在 a0 里，−4095 到 −1 之间的是错误编号。
#pragma once
#include <stdarg.h>

enum { SYS_read = 63, SYS_write = 64, SYS_exit = 93, SYS_uname = 160, SYS_getpid = 172 };

static inline long syscall3(long number, long a, long b, long c)
{
    register long a0 __asm__("a0") = a;         // 指定变量住在哪个寄存器里
    register long a1 __asm__("a1") = b;
    register long a2 __asm__("a2") = c;
    register long a7 __asm__("a7") = number;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1), "r"(a2), "r"(a7) : "memory");
    return a0;
}

// 小号的 printf：%s %d %x %c。写到标准输出，也就是 1 号文件
static __attribute__((unused)) void print(const char *fmt, ...)
{
    char out[256];
    int n = 0;
    va_list args;
    va_start(args, fmt);
    for (; *fmt && n < 240; fmt++) {
        if (*fmt != '%') {
            out[n++] = *fmt;
            continue;
        }
        char kind = *++fmt;
        if (kind == 's') {
            for (const char *s = va_arg(args, const char *); *s && n < 240; ) out[n++] = *s++;
        } else if (kind == 'c') {
            out[n++] = (char)va_arg(args, int);
        } else {
            unsigned v = va_arg(args, unsigned), base = kind == 'x' ? 16 : 10;
            char digit[12];
            int k = 0;
            if (kind == 'd' && (int)v < 0) out[n++] = '-', v = -v;
            do digit[k++] = "0123456789abcdef"[v % base]; while (v /= base);
            while (k) out[n++] = digit[--k];
        }
    }
    va_end(args);
    syscall3(SYS_write, 1, (long)out, n);
}
