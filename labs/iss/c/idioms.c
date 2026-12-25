// C 的几种写法各编译成什么：每个函数只含一种
int if_else(int a, int b)
{
    if (a > b)
        return a - b;
    else
        return b;
}

int for_loop(int n)
{
    int s = 0;
    for (int i = 0; i < n; i++)
        s += i ^ n;
    return s;
}

int array(const int *v, int i)
{
    return v[i];
}

struct item { char kind; short count; int price; };

int field(const struct item *p)
{
    return p->price + p->count;
}

int twice(int x);

int call(int x, int y)
{
    return twice(x) + y;
}

int logic(int a, int b)
{
    return a == 0 || b != 3;
}
