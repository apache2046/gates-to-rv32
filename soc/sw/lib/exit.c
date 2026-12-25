// 程序的结尾。没有操作系统可以回去，所以把结果写进关机口，然后原地打转。
#include "lib.h"

void _exit(int code)
{
    FINISHER = code ? (uint32_t)code << 16 | 0x3333 : 0x5555;
    for (;;) { }
}

#ifndef NEWLIB                                  // newlib 有自己的 exit：先把 printf 攒着的字发完，再调用上面的 _exit
void exit(int code)
{
    _exit(code);
}
#endif
