// t_addunless.c —— 两个线程抢同一批座位，看有没有多发、少发。换人的时机取随机数，一共抢六轮。
#include "../two/threads.h"

int add_unless(volatile int *p, int limit);

static volatile int taken, seats;
static volatile int got[2];

static void grab(int me)
{
    while (add_unless(&taken, seats)) got[me]++;
}

int main(void)
{
    static const int SEATS[] = {0, 1, 7, 1000, 9999, 30000};
    int bad = 0;
    volatile int one = 5;
    if (add_unless(&one, 5) != 0 || one != 5) bad++, printf("FAIL  已经到了上限还在加：得到 %d\n", one);
    if (add_unless(&one, 6) != 1 || one != 6) bad++, printf("FAIL  5 加 1，上限 6：得到 %d\n", one);
    if (add_unless(&one, -3) != 0 || one != 6) bad++, printf("FAIL  上限是 −3，当前是 6：应当不加，得到 %d（比较大小要按有符号数）\n", one);
    for (unsigned i = 0; i < sizeof SEATS / sizeof SEATS[0]; i++) {
        seats = SEATS[i], taken = got[0] = got[1] = 0;
        both(grab);
        const int sold = got[0] + got[1];
        const int right = taken == seats && sold == seats;
        printf("%s  %5d 个座位：两个线程拿到 %5d + %5d = %5d 个，计数器停在 %5d，换人 %d 次\n",
               right ? "ok  " : "FAIL", seats, got[0], got[1], sold, taken, (int)switches);
        bad += !right;
    }
    if (bad) return printf("FAIL  addunless：%d 项不对\n", bad), 1;
    printf("PASS  addunless\n");
    return 0;
}
