// 练习 peek 的板子：它想好一个数，放在 CSR mscratch 里，然后一直看内存的 0x80010000。那里出现同一个数，锁就开了
#include "lib.h"

#define LOCK (*(volatile uint32_t *)0x80010000)

int main(void)
{
    uint32_t key = (cycles() | 1) * 2654435761u;
    LOCK = 0;
    csr_write(mscratch, key);
    while (LOCK != key)
        ;
    printf("unlocked\n");
    return 0;
}
