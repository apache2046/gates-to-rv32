// 同一个函数，编译两份：一份放在 RAM 里，一份放在 flash 里
#include <stdint.h>

SPIN_ATTR uint32_t SPIN(uint32_t n)
{
    uint32_t s = 0;
    for (uint32_t i = 0; i < n; i++)
        s = s * 3 + i;
    return s;
}
