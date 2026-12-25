// 记分牌：三位选手，各有名字和分数。Margaret 明明得了 1234 分，打印出来却不是这个数。
#include "lib.h"

struct player {
    char name[8];
    int  score;
};

struct player board[3];

// 把名字抄进去，连同结尾的那个 0
void set_name(struct player *p, const char *name)
{
    int i = 0;
    do {
        p->name[i] = name[i];
    } while (name[i++] != 0);
}

int total(const struct player *p, int n)
{
    int sum = 0;
    for (int i = 0; i < n; i++)
        sum += p[i].score;
    return sum;
}

int main(void)
{
    board[0].score = 870;
    board[1].score = 1234;
    board[2].score = 655;
    set_name(&board[0], "Ada");
    set_name(&board[1], "Margaret");
    set_name(&board[2], "Grace");
    for (int i = 0; i < 3; i++)
        printf("%s %d\n", board[i].name, board[i].score);
    printf("total %d\n", total(board, 3));
    return 0;
}
