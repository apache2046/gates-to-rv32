// 辗转相除求最大公约数，再把几个数转成十进制：除法和取余特别多。
// 没有 M 扩展时，每次除法都是一次 libgcc 的函数调用。
#include "rt.h"

static uint32_t __attribute__((noinline)) gcd(uint32_t a, uint32_t b) {
    while (b) {
        const uint32_t r = a % b;
        a = b, b = r;
    }
    return a;
}

int main(void) {
    uint32_t sum = 0, digits = 0;
    rt_start();
    for (uint32_t i = 1; i <= 60; i++) sum += gcd(i * 9240u, 360360u);
    for (uint32_t v = 1; v < 4000000000u / 13u; v *= 13u)
        for (uint32_t t = v; t; t /= 10u) digits += t % 10u;
    rt_stop();
    uint32_t want = 0;                           // gcd(9240 i, 360360) = 9240 × gcd(i, 39)
    for (uint32_t i = 1; i <= 60; i++) want += 9240u * ((i % 39 == 0) ? 39 : (i % 13 == 0) ? 13 : (i % 3 == 0) ? 3 : 1);
    rt_printf("digits %u\n", digits);
    return sum != want;
}
