// 练习 crash：数一数每个单词出现了几次。程序一运行就停在一个异常上：找出是哪一行，说清为什么，改对它。
#include <string.h>
#include "lib.h"

struct node {
    const char  *word;
    uint32_t     count;
    struct node *next;
};

static struct node  pool[8];                    // 没有 malloc，要用的节点先备好
static struct node *head;                       // 链表的头，一开始是空的

// 找到这个单词的节点；没有就返回 0
static struct node *find(const char *word)
{
    struct node *n = head;
    while (strcmp(n->word, word) != 0)
        n = n->next;
    return n;
}

static void add(const char *word)
{
    static uint32_t used;
    struct node *n = find(word);
    if (n == 0) {
        n = &pool[used++];
        n->word = word;
        n->next = head;
        head = n;
    }
    n->count++;
}

int main(void)
{
    static const char *const text[] = {"to", "be", "or", "not", "to", "be"};
    for (int i = 0; i < 6; i++)
        add(text[i]);
    for (struct node *n = head; n; n = n->next)
        printf("%s %u\n", n->word, n->count);
    return 0;
}
