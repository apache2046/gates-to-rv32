// 练习 crash 的参考答案：链表走到头，n 是 0，不能再看它指着的东西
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
    while (n != 0 && strcmp(n->word, word) != 0)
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
