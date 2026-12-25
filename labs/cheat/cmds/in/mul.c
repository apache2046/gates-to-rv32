// RV32I 没有乘法指令
int area(int a, int b) { return a * b; }

int main(void) {
    volatile int x = 3;
    return area(x, x);
}
