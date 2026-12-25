// 练习 layout 的主程序：摆好 512 种商品，只量 total()。然后给一种商品改价，再把四个函数的结果都核对一遍。
#include "rt.h"

void        put(int i, int price, int stock, const char *name);
int         total(void);
int         stock_of(int i);
const char *name_of(int i);

int main(void) {
    char name[24];
    int want = 0;
    for (int i = 0; i < 512; i++) {
        for (int k = 0; k < 24; k++) name[k] = (char)('A' + (i + k) % 26);
        put(i, 3 * i + 5, 512 - i, name);
        want += 3 * i + 5;
    }
    __asm__ volatile("fence.i");                 // 从空的 cache 开始量
    rt_start();
    const int got = total();
    rt_stop();
    int bad = got != want;
    for (int k = 0; k < 24; k++) name[k] = (char)('A' + (7 + k) % 26);
    put(7, 1000000, 512 - 7, name);              // 7 号商品涨到一百万：价钱存得下吗？总价跟着变吗？
    const int more = want - (3 * 7 + 5) + 1000000, now = total();
    if (now != more) rt_printf("7 号商品改价以后，总价应当是 %d，得到 %d\n", more, now), bad++;
    for (int i = 0; i < 512; i++) bad += stock_of(i) != 512 - i || name_of(i)[3] != 'A' + (i + 3) % 26;
    rt_printf(bad ? "结果不对：总价 %d\n" : "总价 %d，库存和名字也都对\n", got);
    return bad != 0;
}
