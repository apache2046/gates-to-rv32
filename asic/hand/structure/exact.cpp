// 四个输入的函数一共 65536 个。每一个用库里的单元搭，最少要多少面积？
//
// 单元的面积都是 1.2512 µm² 的整数倍（一个布局格子乘行高），所以可以按“格子数”一层一层地数。
// 把总面积不超过 LIMIT 格的网表全部走一遍（一根线可以用好几次），每走到一个新函数，记下最小的面积。
// 走完了还没有出现的函数，一定更贵：这是证明，不是估计。
//
// “全部”要说清楚，漏一种就不是证明。这里走到的有：
//   一根线接到同一个单元的两只脚上（单元表里带 pins 的那些行就是，见 exact.py 的 cells()）；
//   六个输入的单元；两个输出都用上的半加器；要常数的地方，花 3 格放一个 conb_1。
// 没有的：触发器、三态门、库里标明不要用的单元、用反馈环搭的组合电路。
// 输出：每个走到的函数一行 “真值表 格子数 网表”
//
// 用法：exact 单元表 LIMIT 结果
// 单元表每行：名字 格子数 不同的输入几个 pins 输出几个 真值表…（十六进制，第一个输入是最低位）
//   pins 是单元的每只脚接第几个输入，例如 00123：头两只脚接同一根线
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
typedef uint16_t u16;
typedef uint64_t u64;

struct Cell { string name, pins; int w, k, outs; u64 tt[2]; int before[6]; };      // before[i]：和第 i 个输入可以对调的前一个输入，没有就是 −1
static vector<Cell> cells;
static const u16 IN[4] = {0xAAAA, 0xCCCC, 0xF0F0, 0xFF00};

static inline u16 eval1(u64 tt, int k, const u16 *x) {
    uint32_t t[64];
    int m = 1 << k;
    for (int i = 0; i < m; i++) t[i] = tt >> i & 1 ? 0xFFFF : 0;
    for (int i = 0, s = m; i < k; i++) { s >>= 1; for (int j = 0; j < s; j++) t[j] = (x[i] & t[2 * j + 1]) | (~x[i] & t[2 * j]); }
    return u16(t[0]);
}

struct Use { int cell; int in[6]; };
static vector<int> best(65536, 1 << 20);
static vector<string> how(65536);
static int LIMIT;
static u16 sig[24];                                       // 现在有哪些线：先是四个输入，再是每个单元的输出
static string label[24];
static Use gate[12];
static u64 visited = 0;

static string print(int n) {
    string s;
    for (int i = 0; i < n; i++) {
        const Cell &c = cells[gate[i].cell];
        s += (i ? "; " : "") + string("n") + to_string(i + 1) + "=" + c.name + "(";
        for (size_t p = 0; p < c.pins.size() && c.k; p++) s += (p ? "," : "") + label[gate[i].in[c.pins[p] - '0']];
        s += ")";
    }
    return s;
}

// 每个单元、每组互不相同的线都试；可以对调的输入只试递增的次序
template <class F> static void pick(const Cell &c, int id, int m, int i, int *p, F &f) {
    if (i == c.k) { f(id, p); return; }
    for (int q = c.before[i] < 0 ? 0 : p[c.before[i]] + 1; q < m; q++) {
        bool used = false;
        for (int j = 0; j < i; j++) used |= p[j] == q;
        if (used) continue;
        p[i] = q;
        pick(c, id, m, i + 1, p, f);
    }
}
template <class F> static void each(int m, int room, F f) {
    int p[6];
    for (int c = 0; c < int(cells.size()) && cells[c].w <= room; c++) if (cells[c].k <= m) pick(cells[c], c, m, 0, p, f);
}

// n 个单元、m 根线；最后一个单元的输出从第 from 根开始；key 是它的次序，见下
static void walk(int n, int m, int used, int from, int key) {
    visited++;
    u16 x[6];
    // 最后一个单元：只记录，不再往下走
    each(m, LIMIT - used, [&](int c, const int *p) {
        for (int i = 0; i < cells[c].k; i++) x[i] = sig[p[i]];
        for (int o = 0; o < cells[c].outs; o++) {
            u16 y = eval1(cells[c].tt[o], cells[c].k, x);
            int w = used + cells[c].w;
            if (w >= best[y]) continue;
            best[y] = w;
            gate[n].cell = c;
            for (int i = 0; i < cells[c].k; i++) gate[n].in[i] = p[i];
            how[y] = print(n + 1) + (cells[c].outs > 1 ? "$" + to_string(o) : "");
        }
    });
    if (used + 2 * cells[0].w > LIMIT) return;
    each(m, LIMIT - used - cells[0].w, [&](int c, const int *p) {
        const Cell &e = cells[c];
        bool last = n == 0;                               // 次序不要紧的两个单元，只走一种次序：后放的要么用到前一个，要么编号更大
        for (int i = 0; i < e.k; i++) { x[i] = sig[p[i]]; last |= p[i] >= from; }
        u16 y[2];
        bool fresh = false;
        for (int o = 0; o < e.outs; o++) {
            y[o] = eval1(e.tt[o], e.k, x);
            bool seen = e.k && (y[o] == 0 || y[o] == 0xFFFF);       // 常数由 conb_1 给；别的单元碰巧算出常数，没有用处
            for (int i = 0; i < m; i++) seen |= sig[i] == y[o];
            fresh |= !seen;
        }
        int now = e.k ? y[0] : -1;                        // conb_1 不用输入，总是排在最前面
        if (!fresh || (!last && now < key)) return;
        gate[n].cell = c;
        for (int i = 0; i < e.k; i++) gate[n].in[i] = p[i];
        Use keep = gate[n];
        for (int o = 0; o < e.outs; o++) { sig[m + o] = y[o]; label[m + o] = e.k ? "n" + to_string(n + 1) + (e.outs > 1 ? "#" + to_string(o) : "") : to_string(1 - o); }
        walk(n + 1, m + e.outs, used + e.w, m, now);
        gate[n] = keep;
    });
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "用法见文件开头\n"); return 1; }
    ifstream f(argv[1]);
    string line;
    while (getline(f, line)) {
        istringstream s(line);
        Cell c;
        if (!(s >> c.name >> c.w >> c.k >> c.pins >> c.outs)) continue;
        for (int o = 0; o < c.outs; o++) { string t; s >> t; c.tt[o] = stoull(t, nullptr, 16); }
        for (int i = 0; i < c.k; i++) {
            c.before[i] = -1;
            for (int j = 0; j < i; j++) {                 // 对调第 i、j 个输入，所有输出都不变吗
                bool same = true;
                for (int m = 0; m < 1 << c.k; m++) {
                    int a = m >> i & 1, b = m >> j & 1, q = (m & ~(1 << i | 1 << j)) | a << j | b << i;
                    for (int o = 0; o < c.outs; o++) same &= (c.tt[o] >> m & 1) == (c.tt[o] >> q & 1);
                }
                if (same) c.before[i] = j;
            }
        }
        cells.push_back(c);
    }
    stable_sort(cells.begin(), cells.end(), [](const Cell &a, const Cell &b) { return a.w < b.w; });
    LIMIT = atoi(argv[2]);
    for (int i = 0; i < 4; i++) { sig[i] = IN[i]; label[i] = string(1, char('a' + i)); best[IN[i]] = 0; how[IN[i]] = label[i]; }
    walk(0, 4, 0, 0, -1);
    int n = 0;
    ofstream g(argv[3]);
    for (int i = 0; i < 65536; i++) if (best[i] <= LIMIT) { n++; g << i << "\t" << best[i] << "\t" << how[i] << "\n"; }
    fprintf(stderr, "穷举到 %d 格：走过 %llu 个网表，得到 %d 个函数\n", LIMIT, (unsigned long long)visited, n);
    return 0;
}
