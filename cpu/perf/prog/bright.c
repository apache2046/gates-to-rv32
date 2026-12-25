// 数一数有几个点比 127 亮，把它们的亮度加起来。点是随机的，一半亮、一半暗，分支没有办法猜。
//   MASK = 0   直接写：亮就加，不亮就跳过去
//   MASK = 1   不跳：比较的结果是 0 或 1，取负就是全 0 或全 1，拿它当掩码，每个点都加，暗的加 0
#include "rt.h"

int limit = 127;                                 // 运行时才知道，编译器不能拿最高位去猜
static uint8_t picture[4000];

static __attribute__((noinline)) uint32_t bright(const uint8_t *p, int n, uint32_t *count) {
    uint32_t sum = 0, k = 0;
    const int t = limit;
    for (int i = 0; i < n; i++) {
#if MASK
        const uint32_t v = p[i], yes = p[i] > t;
        sum += v & -yes;
        k += yes;
#else
        if (p[i] > t) {
            sum += p[i];
            k++;
        }
#endif
    }
    *count = k;
    return sum;
}

int main(void) {
    uint32_t r = 7, count;
    for (int i = 0; i < 4000; i++) r = r * 1664525u + 1013904223u, picture[i] = r >> 24;
    rt_start();
    const uint32_t sum = bright(picture, 4000, &count);
    rt_stop();
    rt_printf("%u 个亮点，亮度之和 %u\n", count, sum);
    return 0;
}
