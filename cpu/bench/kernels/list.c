// 链表：每一步去哪里，要等上一步的 load 回来才知道。结点散在 16 KiB 里，次序打乱，
// cache 放不下、也猜不到下一个在哪；load 的结果马上就要用。
#include "rt.h"

#define N 1024
struct node { struct node *next; int value; int pad[2]; };         // 16 字节：正好一个 cache line
static struct node pool[N] __attribute__((aligned(16)));

int main(void) {
    static uint16_t order[N];
    uint32_t x = 2463534242u;
    for (int i = 0; i < N; i++) order[i] = (uint16_t)i;
    for (int i = N - 1; i > 0; i--) {
        x ^= x << 13, x ^= x >> 17, x ^= x << 5;
        const int j = (int)(x % (uint32_t)(i + 1));
        const uint16_t t = order[i];
        order[i] = order[j], order[j] = t;
    }
    for (int i = 0; i < N; i++) {
        pool[order[i]].next = &pool[order[(i + 1) % N]];
        pool[order[i]].value = i;
    }
    const struct node *p = &pool[order[0]];
    int sum = 0;
    rt_start();
    for (int i = 0; i < 6 * N; i++) sum += p->value, p = p->next;
    rt_stop();
    return sum != 6 * (N * (N - 1) / 2);
}
