// 练习 deadlock 的参考答案
#include "account.h"

void transfer(account_t *from, account_t *to, int amount)
{
    if (from == to)                             // 自己转给自己：不用动，也不能把同一把锁拿两次
        return;
    account_t *first = from < to ? from : to;   // 不管谁转给谁，总是先拿地址小的那一把
    account_t *second = from < to ? to : from;
    mutex_lock(&first->lock);
    count_money();
    mutex_lock(&second->lock);
    from->money -= amount;
    count_money();
    to->money += amount;
    mutex_unlock(&second->lock);
    mutex_unlock(&first->lock);
}
