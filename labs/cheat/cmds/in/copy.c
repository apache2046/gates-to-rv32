// 复制一个 1600 字节的结构体
struct s { int a[400]; } x, y;

int main(void) {
    x = y;
    return x.a[3];
}
