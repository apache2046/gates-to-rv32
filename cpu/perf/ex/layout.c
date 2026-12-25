// 练习 layout：一家小店的货架，512 种商品。total() 把全部价钱加起来，它太慢了。
// 先看账本（make shelf）：周期丢在哪一类？再换一种存法。四个函数的名字、参数和结果不许变，里面随便改。
// 商品会改价：put() 随时可能再来一次，价钱是任何一个 int。
#include "rt.h"

#define ITEMS 512

struct item {
    int32_t price;
    int32_t stock;
    char    name[24];
};
static struct item shelf[ITEMS];

void put(int i, int price, int stock, const char *name) {
    shelf[i].price = price;
    shelf[i].stock = stock;
    for (int k = 0; k < 24; k++) shelf[i].name[k] = name[k];
}

int total(void) {
    int s = 0;
    for (int i = 0; i < ITEMS; i++) s += shelf[i].price;
    return s;
}

int         stock_of(int i) { return shelf[i].stock; }
const char *name_of(int i)  { return shelf[i].name; }
