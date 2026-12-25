// 故意出错：访问一个后面什么也没有的地址。
#include "lib.h"

#ifndef WHERE
#define WHERE 0x10080000
#endif

static uint32_t peek(uint32_t addr)
{
    return REG32(addr);
}

int main(void)
{
    printf("peek 0x%08x\n", WHERE);
    printf("got 0x%08x\n", peek(WHERE));
    return 0;
}
