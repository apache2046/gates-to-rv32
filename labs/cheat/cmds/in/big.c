// 200 KB 的表，放不进 64 KB
char table[200000];

int main(void) {
    table[1] = 1;
    return table[2];
}
