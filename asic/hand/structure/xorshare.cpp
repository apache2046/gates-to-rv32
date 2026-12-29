// 一组“若干个输入异或起来”的式子，最少要几个两输入异或门？找一个尽量好的答案。
//
// 每根线用一个 64 位的数表示：第 k 位是 1，说明第 k 个输入在里面。两根线异或，就是两个数异或。
//   第一步  贪心（Paar，1997）：哪两根线一起出现的次数最多，就先把它们异或起来，几处共用；打平时随机挑，多试几遍
//   第二步  局部搜索：加一根新线（已有的两根异或），再看能不能去掉别的：用到它的每一处，都要能改用另外两根现成的线拼出来。
//           加一根、去掉两根，就赚了一个门；加一根、去掉一根也收下，换个样子接着找
// 有级数上限时，每根线记着自己在第几级，超过上限的改动不要。
//
// 用法：xorshare 输入个数 级数上限(0 不限) 秒数 种子 式子（十六进制）…       输出：每行一个门 “结果 左 右”
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace std;
typedef uint64_t u64;

static u64 rs = 0x9E3779B97F4A7C15ull;
static inline u64 rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static int nin, cap;
static vector<u64> want;
static double now() { return chrono::duration<double>(chrono::steady_clock::now().time_since_epoch()).count(); }

struct Gate { u64 v; int a, b, lev; bool out, dead; };          // 前 nin 个是输入
typedef vector<Gate> Net;
static int size(const Net &g) { int n = 0; for (size_t i = nin; i < g.size(); i++) n += !g[i].dead; return n; }

// 从数找线：一张小散列表
static struct Table {
    u64 key[4096]; int val[4096];
    static unsigned slot(u64 v) { return unsigned((v * 0x9E3779B97F4A7C15ull) >> 52); }
    void put(u64 v, int i) { unsigned s = slot(v); while (val[s] >= 0 && key[s] != v) s = (s + 1) & 4095; key[s] = v; val[s] = i; }
    int find(u64 v) const { unsigned s = slot(v); while (val[s] >= 0) { if (key[s] == v) return val[s]; s = (s + 1) & 4095; } return -1; }
    void fill(const Net &g) { fill_n(val, 4096, -1); for (int i = 0; i < int(g.size()); i++) put(g[i].v, i); }
} table;

static Net greedy(double noise) {
    Net g;
    for (int i = 0; i < nin; i++) g.push_back({1ull << i, -1, -1, 0, false, false});
    vector<vector<int>> row;
    for (u64 w : want) { vector<int> r; for (int i = 0; i < nin; i++) if (w >> i & 1) r.push_back(i); row.push_back(r); }
    auto room = [&](const vector<int> &r, int a, int b) {                  // 先合 a、b，剩下的还来得及在上限之内合完吗
        if (!cap) return true;
        u64 s = 1ull << (max(g[a].lev, g[b].lev) + 1);
        for (int x : r) if (x != a && x != b) s += 1ull << g[x].lev;
        return s <= 1ull << cap;
    };
    for (;;) {
        int n = int(g.size());
        vector<int> cnt(size_t(n) * n, 0);
        for (auto &r : row) for (size_t i = 0; i < r.size(); i++) for (size_t j = i + 1; j < r.size(); j++) {
            int a = min(r[i], r[j]), b = max(r[i], r[j]);
            if (room(r, a, b)) cnt[size_t(a) * n + b]++;
        }
        int best = 0, seen = 0, pa = -1, pb = -1;
        bool wild = double(rnd() >> 11) / 9007199254740992.0 < noise;
        for (int a = 0; a < n; a++) for (int b = a + 1; b < n; b++) {
            int c = cnt[size_t(a) * n + b];
            if (!c) continue;
            c = c * 8 - max(g[a].lev, g[b].lev) + (wild ? int(rnd() % 12) : 0);
            if (c > best || pa < 0) { best = c; seen = 1; pa = a; pb = b; }
            else if (c == best && rnd() % ++seen == 0) { pa = a; pb = b; }
        }
        if (pa < 0) break;
        g.push_back({g[pa].v ^ g[pb].v, pa, pb, max(g[pa].lev, g[pb].lev) + 1, false, false});
        for (auto &r : row) {
            if (find(r.begin(), r.end(), pa) == r.end() || find(r.begin(), r.end(), pb) == r.end() || !room(r, pa, pb)) continue;
            r.erase(remove_if(r.begin(), r.end(), [&](int q) { return q == pa || q == pb; }), r.end());
            r.push_back(n);
        }
    }
    for (size_t i = nin; i < g.size(); i++) g[i].out = binary_search(want.begin(), want.end(), g[i].v);
    return g;
}

// 去掉没有人用的，排好次序，重新算级数。有环或者超过级数上限就返回 false
static bool tidy(Net &g) {
    size_t outs = 0;
    for (size_t i = nin; i < g.size(); i++) outs += g[i].out && !g[i].dead;
    if (outs != want.size()) return false;                                 // 级数上限太紧，有的式子没有合完
    int n = int(g.size());
    vector<int> st(n, 0), at(n, -1), stack;
    Net r(g.begin(), g.begin() + nin);
    for (int i = 0; i < nin; i++) { st[i] = 2; at[i] = i; }
    for (int o = nin; o < n; o++) if (g[o].out && !g[o].dead && !st[o]) {
        stack.assign(1, o);
        while (!stack.empty()) {
            int i = stack.back();
            if (st[i] == 2) { stack.pop_back(); continue; }
            if (st[i] == 1) {
                Gate x = g[i];
                x.a = at[g[i].a]; x.b = at[g[i].b];
                x.lev = max(r[x.a].lev, r[x.b].lev) + 1;
                if (cap && x.lev > cap) return false;
                at[i] = int(r.size());
                r.push_back(x);
                st[i] = 2; stack.pop_back();
                continue;
            }
            st[i] = 1;
            for (int c : {g[i].a, g[i].b}) { if (st[c] == 1) return false; if (!st[c]) stack.push_back(c); }
        }
    }
    g.swap(r);
    return true;
}

int main(int argc, char **argv) {
    if (argc < 6) { fprintf(stderr, "用法见文件开头\n"); return 1; }
    nin = atoi(argv[1]); cap = atoi(argv[2]);
    double limit = atof(argv[3]), t0 = now();
    rs ^= u64(atoll(argv[4])) * 0xBF58476D1CE4E5B9ull;
    for (int i = 0; i < 20; i++) rnd();
    for (int i = 5; i < argc; i++) { u64 w = strtoull(argv[i], nullptr, 16); if (w & (w - 1)) want.push_back(w); }
    sort(want.begin(), want.end());
    want.erase(unique(want.begin(), want.end()), want.end());
    Net best;
    int first = 0, runs = 0;
    while (now() - t0 < limit * 0.2 || best.empty()) {
        Net g = greedy(runs ? 0.15 : 0);
        if (!tidy(g)) { if (now() - t0 > limit) { printf("none\n"); return 0; } continue; }
        if (!runs++) first = size(g);
        if (best.empty() || size(g) < size(best)) best = g;
    }
    int greedyBest = size(best);
    Net cur = best;
    long tries = 0;
    int since = 0;
    vector<int> cand, users;
    while ((++tries & 255) || now() - t0 < limit) {
        Net g = cur;
        table.fill(g);
        // 加哪一根：随便看十几对，挑“能帮上最多门”的那一根。门 y 用得上 h，就是说 y ^ h 是现成的
        int n = int(g.size()), pa = -1, pb = -1, most = -1;
        for (int k = 0, look = 4 + int(rnd() % 24); k < look; k++) {
            int a = int(rnd() % n), b = int(rnd() % n);
            u64 h = g[a].v ^ g[b].v;
            if (!(h & (h - 1)) || table.find(h) >= 0) continue;
            int s = 0;
            for (int y = nin; y < n; y++) s += table.find(g[y].v ^ h) >= 0;
            if (s > most) { most = s; pa = a; pb = b; }
        }
        if (pa < 0) continue;
        u64 h = g[pa].v ^ g[pb].v;
        g.push_back({h, pa, pb, max(g[pa].lev, g[pb].lev) + 1, false, false});
        table.put(h, n);
        cand.clear();
        for (int y = nin; y < n; y++) if (table.find(g[y].v ^ h) >= 0) { cand.push_back(g[y].a); cand.push_back(g[y].b); }
        n++;
        int gone = 0;
        // 线 a 要不要用到线 y
        auto needs = [&](const Net &g, int a, int y) {
            static vector<int> st;
            static vector<char> seen;
            seen.assign(g.size(), 0);
            st.assign(1, a);
            while (!st.empty()) {
                int i = st.back(); st.pop_back();
                if (i == y) return true;
                if (i < nin || seen[i]) continue;
                seen[i] = 1;
                st.push_back(g[i].a); st.push_back(g[i].b);
            }
            return false;
        };
        while (!cand.empty()) {                                            // 用到 h 的那些门，它们原来的输入也许就不要了
            size_t c = rnd() % cand.size();
            int x = cand[c];
            cand[c] = cand.back(); cand.pop_back();
            if (x < nin || g[x].out || g[x].dead) continue;
            users.clear();
            for (int i = nin; i < n; i++) if (!g[i].dead && (g[i].a == x || g[i].b == x)) users.push_back(i);
            vector<pair<int, int>> fix;
            for (int y : users) {
                int s1 = int(rnd() % n), fa = -1, fb = -1;
                for (int k = 0; k < n; k++) {
                    int a = (s1 + k) % n;
                    if (g[a].dead || a == x || a == y) continue;
                    int o = table.find(g[a].v ^ g[y].v);
                    if (o < 0 || o == x || o == y || g[o].dead) continue;
                    if (needs(g, a, y) || needs(g, o, y)) continue;                           // 会绕成环的不行
                    fa = a; fb = o;
                    break;
                }
                if (fa < 0) break;
                fix.push_back({fa, fb});
            }
            if (fix.size() < users.size()) continue;
            for (size_t k = 0; k < users.size(); k++) { g[users[k]].a = fix[k].first; g[users[k]].b = fix[k].second; }
            g[x].dead = true;
            cand.push_back(g[x].a); cand.push_back(g[x].b);
            gone++;
        }
        if (!gone || !tidy(g)) continue;
        int n1 = size(g);
        if (n1 > size(cur) + (rnd() % 400 == 0)) continue;
        since = n1 < size(best) ? 0 : since + 1;
        cur = g;
        if (n1 < size(best)) best = g;
        if (since > 30000) { cur = best; since = 0; }
    }
    int deep = 0;
    for (auto &x : best) deep = max(deep, x.lev);
    printf("gates %d depth %d greedy1 %d greedy %d of %d runs, %ld tries\n", size(best), deep, first, greedyBest, runs, tries);
    for (size_t i = nin; i < best.size(); i++) printf("%llx %llx %llx\n", (unsigned long long)best[i].v, (unsigned long long)best[best[i].a].v, (unsigned long long)best[best[i].b].v);
    return 0;
}
