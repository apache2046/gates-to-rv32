// 一趟车有三站。程序算到一半就没了声音：屏幕上什么也没有，也不结束。等它停在那里以后，再连上去看。
#include "lib.h"

struct stop {
    const char  *name;
    int          minutes;               // 从这一站到下一站要几分钟
    struct stop *next;
};

struct stop harbour = {"Harbour", 0, 0};
struct stop museum  = {"Museum", 7, &harbour};
struct stop station = {"Station", 12, &museum};

int travel_time(const struct stop *s, int hops)
{
    int sum = 0;
    for (int i = 0; i < hops; i++) {
        sum += s->minutes;
        s = s->next;
    }
    return sum;
}

// 出了没有人处理的异常：产品里的程序多半就是这样，停在原地，什么也不说
void unexpected_trap(uint32_t cause, uint32_t epc, uint32_t tval)
{
    (void)cause, (void)epc, (void)tval;
    for (;;)
        wait_for_interrupt();
}

int main(void)
{
    int one = travel_time(&station, 1);
    int all = travel_time(&station, 4);
    printf("%d minutes, %d minutes\n", one, all);
    return 0;
}
