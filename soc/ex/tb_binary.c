// 练习 binary 的检查程序，不用改。要改的是 ex/binary/printf.c。
#include "lib.h"

int main(void)
{
    printf("%b\n", 10);
    printf("[%08b] [%8b]\n", 0x2a, 0x2a);
    printf("%b\n", 0xf000000f);
    printf("%d %u %x %5d|%s|%c%%\n", -1, 4000000000u, 255, -42, "ok", 'z');
    printf("%b %d %s\n", 0x87654321, -7, "end");         // 打印完 32 位，后面的参数还取得到吗
    return 0;
}
