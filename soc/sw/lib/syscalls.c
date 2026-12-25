// NEWLIB=1 时才编译：C 标准库（newlib）往下要的几个“系统调用”。在电脑上它们通向操作系统，在这里通向串口。
#include <errno.h>
#include <sys/stat.h>
#include "lib.h"

extern char __heap_start[], __heap_end[];       // 链接脚本给的

int _write(int fd, const char *buf, int n)      // printf、puts 最后都走到这里
{
    (void)fd;
    for (int i = 0; i < n; i++)
        uart_putc(buf[i]);
    return n;
}

int _read(int fd, char *buf, int n)             // getchar、scanf：读到一行为止，边读边回显
{
    (void)fd;
    int got = 0;
    while (got < n) {
        char c = uart_getc();
        if (c == '\r')
            c = '\n';
        uart_putc(c);
        buf[got++] = c;
        if (c == '\n')
            break;
    }
    return got;
}

void *_sbrk(int step)                           // malloc 要地方：从 .bss 的后面往上拿，拿到给栈留的地方为止
{
    static char *top = __heap_start;
    if (top + step > __heap_end) {
        errno = ENOMEM;
        return (void *)-1;
    }
    top += step;
    return top - step;
}

int _fstat(int fd, struct stat *st) { (void)fd; st->st_mode = S_IFCHR; return 0; }      // 所有的文件都是“终端”：printf 每一行发一次
int _isatty(int fd)                 { (void)fd; return 1; }
int _lseek(int fd, int off, int w)  { (void)fd, (void)off, (void)w; return 0; }
int _close(int fd)                  { (void)fd; return -1; }
int _getpid(void)                   { return 1; }
int _kill(int pid, int sig)         { (void)pid; _exit(sig); }
