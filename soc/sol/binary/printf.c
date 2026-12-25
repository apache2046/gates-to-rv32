// 练习 binary 的参考答案。小号的 printf：把格式串从头走到尾，遇到 % 就取下一个参数，变成字符，一个一个交给 uart_putc。
#include <stdarg.h>
#include "lib.h"

int printf(const char *fmt, ...)
{
    va_list ap;                                             // 指向下一个还没有用过的参数
    va_start(ap, fmt);
    int total = 0;
    for (; *fmt; fmt++) {
        char buf[33];                                       // 二进制最多 32 位，原来的 12 个字符装不下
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
            } else if (*fmt == 'd' || *fmt == 'u' || *fmt == 'x' || *fmt == 'b') {
                uint32_t v = va_arg(ap, uint32_t);
                const uint32_t base = *fmt == 'x' ? 16 : *fmt == 'b' ? 2 : 10;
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
