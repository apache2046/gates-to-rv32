// 练习 binary：给 printf 加上 %b，按二进制打印。%b、%08b、%32b 都要对，原来的写法一样也不能坏。
// 这个文件现在和 sw/lib/printf.c 做的事完全一样；检查时用它代替库里的那一份。
#include <stdarg.h>
#include "lib.h"

int printf(const char *fmt, ...)
{
    va_list ap;                                             // 指向下一个还没有用过的参数
    va_start(ap, fmt);
    int total = 0;
    for (; *fmt; fmt++) {
        char buf[12];
        const char *s = buf;
        int n = 1, width = 0;
        char pad = ' ';
        buf[0] = *fmt;
        if (*fmt == '%') {
            if (*++fmt == '0')
                pad = '0';
            for (; *fmt >= '0' && *fmt <= '9'; fmt++)
                width = width * 10 + *fmt - '0';
            while (*fmt == 'l')                             // RV32 的 long 和 int 一样长
                fmt++;
            if (*fmt == 's') {
                for (s = va_arg(ap, const char *), n = 0; s[n]; n++) { }
            } else if (*fmt == 'c') {
                buf[0] = (char)va_arg(ap, int);
            } else if (*fmt == 'd' || *fmt == 'u' || *fmt == 'x') {
                uint32_t v = va_arg(ap, uint32_t);
                const uint32_t base = *fmt == 'x' ? 16 : 10;
                const int minus = *fmt == 'd' && (int32_t)v < 0;
                if (minus)
                    v = -v;
                char *p = buf + sizeof buf;                 // 从个位开始，倒着往前填
                do *--p = "0123456789abcdef"[v % base]; while (v /= base);
                if (minus)
                    *--p = '-';
                s = p;
                n = (int)(buf + sizeof buf - p);
            } else {
                buf[0] = *fmt;                              // %%，或者不认识的写法：原样打印
            }
        }
        for (; width > n; width--, total++)
            uart_putc(pad);
        for (total += n; n > 0; n--)
            uart_putc(*s++);
    }
    va_end(ap);
    return total;
}
