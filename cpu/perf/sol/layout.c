// 练习 layout 的参考答案：一样东西一个数组。加价钱的时候，取来的每一行里全是价钱，没有顺带搬来的名字。
#include "rt.h"

#define ITEMS 512

static int32_t price_of_item[ITEMS];
static int32_t stock_of_item[ITEMS];
static char    name_of_item[ITEMS][24];

void put(int i, int price, int stock, const char *name) {
    price_of_item[i] = price;
    stock_of_item[i] = stock;
    for (int k = 0; k < 24; k++) name_of_item[i][k] = name[k];
}

int total(void) {
    int s = 0;
    for (int i = 0; i < ITEMS; i++) s += price_of_item[i];
    return s;
}

int         stock_of(int i) { return stock_of_item[i]; }
const char *name_of(int i)  { return name_of_item[i]; }
