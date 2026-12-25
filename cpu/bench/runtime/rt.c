// 最小的打印函数。不用 C 库的 printf：它要几十 KB，还要一套系统调用。
#include "rt.h"

#include <stdarg.h>

#define UART ((volatile uint8_t *)0x10000000)

void rt_putchar(char c) {
    while (!(UART[5] & 0x20)) { }                // LSR 第 5 位：发送寄存器空了
    UART[0] = (uint8_t)c;
}

static int put_number(uint32_t v, uint32_t base, int negative, int width, char pad) {
    char text[12];
    int n = 0, total = 0;
    do {
        text[n++] = "0123456789abcdef"[v % base];
        v /= base;
    } while (v);
    if (negative) text[n++] = '-';
    for (int i = n; i < width; i++, total++) rt_putchar(pad);
    total += n;
    while (n) rt_putchar(text[--n]);
    return total;
}

int rt_printf(const char *fmt, ...) {
    va_list ap;
    int total = 0;
    va_start(ap, fmt);
    for (; *fmt; fmt++) {
        if (*fmt != '%') {
            rt_putchar(*fmt);
            total++;
            continue;
        }
        char pad = ' ';
        int width = 0;
        fmt++;
        if (*fmt == '0') pad = '0';
        while (*fmt >= '0' && *fmt <= '9') width = width * 10 + (*fmt++ - '0');
        while (*fmt == 'l') fmt++;               // RV32 上 long 和 int 一样长
        if (*fmt == 'd') {
            const int v = va_arg(ap, int);
            total += put_number(v < 0 ? 0u - (uint32_t)v : (uint32_t)v, 10, v < 0, width, pad);
        } else if (*fmt == 'u') {
            total += put_number(va_arg(ap, uint32_t), 10, 0, width, pad);
        } else if (*fmt == 'x' || *fmt == 'X') {
            total += put_number(va_arg(ap, uint32_t), 16, 0, width, pad);
        } else if (*fmt == 'c') {
            rt_putchar((char)va_arg(ap, int));
            total++;
        } else if (*fmt == 's') {
            for (const char *s = va_arg(ap, const char *); *s; s++, total++) rt_putchar(*s);
        } else {
            rt_putchar(*fmt);                    // %% ，或者不认识的写法：原样打印
            total++;
        }
    }
    va_end(ap);
    return total;
}
