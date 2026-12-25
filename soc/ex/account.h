// 练习 deadlock 用的账户：每个账户有自己的锁，读写 money 之前要先拿到它。
#pragma once
#include "kernel.h"

typedef struct {
    mutex_t lock;
    int     money;
} account_t;

void transfer(account_t *from, account_t *to, int amount);      // 任何时候，两个账户的钱加起来不变
void count_money(void);                                         // 检查程序给的：点钞要花时间，拿着锁的时候调用它
