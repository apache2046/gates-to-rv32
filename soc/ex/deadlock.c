// 练习 deadlock：转账要同时拿着两个账户的锁。多数时候好好的，偶尔两个任务谁也动不了。
// 改对它。不许把所有账户合用一把锁：互不相干的两笔转账，不该互相等。
#include "account.h"

void transfer(account_t *from, account_t *to, int amount)
{
    mutex_lock(&from->lock);
    count_money();
    mutex_lock(&to->lock);
    from->money -= amount;
    count_money();
    to->money += amount;
    mutex_unlock(&to->lock);
    mutex_unlock(&from->lock);
}
