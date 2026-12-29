// 一个功能，用给定的几十种单元拼出来，最省面积的拼法是什么。
//
//   cheapest 输入个数 目标真值表(十六进制) 最多几格 [共用]   < 单元表
//   cheapest 输入个数 all 最多几格                            < 单元表      全部功能各要几格，每行：真值表 格数
//
// 单元表每行：名字 格数 引脚数 真值表(十六进制，第一个引脚是最低位)
// 输出一行：格数 登记过多少种功能 拼法；拼不出来时第一项是 -
//
// 办法：按总面积从小到大，把“拼得出来的功能”一个个登记下来。总共 k 格的功能，最后一级是某个 a 格的单元，
// 它的几个输入各是一个早就登记过的功能，格数加起来等于 k - a。第一次登记到目标，就是最省的。
// 这样得到的是“树”：中间结果只用一次。给出“共用”时，再把每一个只用一个单元就能得到的功能轮流当成现成的输入
// （面积只付一次），重新来一遍，于是“有一个中间结果被用了几次”的拼法也找得到。
//
// 把几个引脚接在一起，常常只是把大单元当小单元用（三输入与非门接成两输入），这种拼法不算，见 wasteful()。
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

typedef uint64_t u64;
using std::string;
using std::vector;

struct Cell { string name; int sites, pins; u64 t; vector<int> same; };      // same[i]：和前一个引脚可以互换
struct How { int cost, cell; u64 in[6]; };

static int n;
static u64 full;
static vector<Cell> cells;
static std::unordered_set<u64> known[7];             // known[m]：库里 m 个输入的功能（和引脚次序无关的写法）

static u64 column(int i, int m) {
    u64 v = 0;
    for (int k = 0; k < (1 << m); k++) if (k >> i & 1) v |= 1ull << k;
    return v;
}

static u64 output(const Cell &c, const u64 *in, u64 mask) {      // 把单元的真值表按“最小项相或”展开，一次算完全部输入组合
    u64 out = 0;
    for (int k = 0; k < (1 << c.pins); k++) if (c.t >> k & 1) {
        u64 m = mask;
        for (int i = 0; i < c.pins && m; i++) m &= k >> i & 1 ? in[i] : ~in[i];
        out |= m;
    }
    return out & mask;
}

static u64 canon(u64 t, int m) {                     // 引脚怎样编号都一样：取所有排法里最小的真值表
    int p[6] = {0, 1, 2, 3, 4, 5};
    u64 best = ~0ull;
    do {
        u64 v = 0;
        for (int k = 0; k < (1 << m); k++) {
            int j = 0;
            for (int i = 0; i < m; i++) j |= (k >> i & 1) << p[i];
            v |= (t >> j & 1) << k;
        }
        best = std::min(best, v);
    } while (std::next_permutation(p, p + m));
    return best;
}

// 有引脚接在一起的单元，剩下的功能要是库里本来就有（或者有的输入根本不起作用），就是浪费
static bool wasteful(int c, const u64 *in) {
    static std::unordered_map<int, bool> seen;
    const Cell &x = cells[c];
    int rep[6], distinct = 0, key = c;
    for (int i = 0; i < x.pins; i++) {
        rep[i] = -1;
        for (int j = 0; j < i; j++) if (in[j] == in[i]) { rep[i] = rep[j]; break; }
        if (rep[i] < 0) rep[i] = distinct++;
        key = key * 7 + rep[i];
    }
    if (distinct == x.pins) return false;
    auto it = seen.find(key);
    if (it != seen.end()) return it->second;
    u64 v[6], mask = distinct == 6 ? ~0ull : (1ull << (1 << distinct)) - 1;
    for (int i = 0; i < x.pins; i++) v[i] = column(rep[i], distinct);
    u64 f = output(x, v, mask);
    bool bad = known[distinct].count(canon(f, distinct)) > 0;
    for (int i = 0; i < distinct; i++) {             // 不依赖第 i 个输入？
        u64 hi = f & column(i, distinct), lo = f & ~column(i, distinct);
        if (hi >> (1 << i) == lo) bad = true;
    }
    return seen[key] = bad;
}

struct Search {
    std::unordered_map<u64, How> how;
    vector<vector<u64>> level;                       // level[k]：最少要 k 格的功能
    u64 goal = 0;
    bool found = false;
    size_t need = 0;                                 // 不为 0 时：不找某一个，登记满这么多种才停

    void add(u64 f, const How &h) {
        if (how.emplace(f, h).second) {
            level[h.cost].push_back(f);
            if (need ? how.size() == need : f == goal) found = true;
        }
    }

    void fill(int c, int pin, int left, u64 *in, int lastLevel, size_t lastIndex, int cost) {
        const Cell &x = cells[c];
        if (found) return;
        if (pin == x.pins) {
            if (wasteful(c, in)) return;
            How h = {cost, c, {0, 0, 0, 0, 0, 0}};
            memcpy(h.in, in, sizeof h.in);
            add(output(x, in, full), h);
            return;
        }
        for (int k = pin == x.pins - 1 ? left : 0; k <= left; k++) {
            size_t from = 0;
            if (x.same[pin]) {                       // 可以互换的引脚只试一种次序
                if (k < lastLevel) continue;
                if (k == lastLevel) from = lastIndex;
            }
            for (size_t i = from; i < level[k].size(); i++) {
                in[pin] = level[k][i];
                fill(c, pin + 1, left - k, in, k, i, cost);
                if (found) return;
            }
        }
    }

    // free：不花面积就有的信号。返回最省的格数；most 格以内拼不出来返回 -1
    int run(u64 target, int most, const vector<u64> &free) {
        goal = target;
        level.assign(most + 1, {});
        for (u64 f : free) add(f, {0, -1, {0, 0, 0, 0, 0, 0}});
        for (int k = 1; k <= most && !found; k++)
            for (size_t c = 0; c < cells.size() && !found; c++)
                if (cells[c].sites <= k) {
                    u64 in[6] = {0, 0, 0, 0, 0, 0};
                    fill((int)c, 0, k - cells[c].sites, in, 0, 0, k);
                }
        return found ? how[goal].cost : -1;
    }

    string show(u64 f, const std::unordered_map<u64, string> &names) {
        auto it = names.find(f);
        if (it != names.end()) return it->second;
        const How &h = how[f];
        string s = cells[h.cell].name + "(";
        for (int i = 0; i < cells[h.cell].pins; i++) s += (i ? ", " : "") + show(h.in[i], names);
        return s + ")";
    }
};

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    n = atoi(argv[1]);
    u64 target = strtoull(argv[2], nullptr, 16);
    int most = atoi(argv[3]);
    full = n == 6 ? ~0ull : (1ull << (1 << n)) - 1;
    string name, t;
    int s, p;
    while (std::cin >> name >> s >> p >> t) {
        Cell c = {name, s, p, strtoull(t.c_str(), nullptr, 16), vector<int>(p, 0)};
        for (int i = 1; i < p; i++) {                // 引脚 i 和 i-1 换过来，真值表不变，就算可以互换
            bool ok = true;
            for (int k = 0; k < (1 << p); k++) {
                int j = (k & ~(3 << (i - 1))) | (k >> i & 1) << (i - 1) | (k >> (i - 1) & 1) << i;
                if ((c.t >> k & 1) != (c.t >> j & 1)) ok = false;
            }
            c.same[i] = ok;
        }
        cells.push_back(c);
        known[p].insert(canon(c.t, p));
    }
    known[n].insert(canon(target, n));
    vector<u64> vars;
    std::unordered_map<u64, string> names;
    for (int i = 0; i < n; i++) { vars.push_back(column(i, n)); names[vars[i]] = string(1, char('a' + i)); }

    if (!strcmp(argv[2], "all")) {
        Search every;
        every.need = size_t(full) + 1;               // 连两个常数也算在内；它们登记成不花面积
        vector<u64> free = vars;
        free.push_back(0);
        free.push_back(full);
        every.run(0, most, free);
        for (auto &e : every.how) printf("%llx %d\n", (unsigned long long)e.first, e.second.cost);
        return 0;
    }

    Search tree;
    int best = tree.run(target, most, vars);
    string text = best >= 0 ? "y = " + tree.show(target, names) : "";
    size_t seen = tree.how.size();
    if (argc > 4) {
        std::unordered_map<u64, How> firsts;         // 只用一个单元得到的功能，各取最小的那个单元
        for (size_t c = 0; c < cells.size(); c++) {
            const Cell &x = cells[c];
            int total = 1;
            for (int i = 0; i < x.pins; i++) total *= n;
            for (int q = 0; q < total; q++) {
                How h = {x.sites, (int)c, {0, 0, 0, 0, 0, 0}};
                for (int i = 0, r = q; i < x.pins; i++, r /= n) h.in[i] = vars[r % n];
                u64 f = output(x, h.in, full);
                if (f == 0 || f == full || names.count(f) || wasteful((int)c, h.in)) continue;
                auto it = firsts.find(f);
                if (it == firsts.end() || h.cost < it->second.cost) firsts[f] = h;
            }
        }
        int cap = (best >= 0 ? best : most + 1) - 1; // 比已经找到的更省才算
        for (auto &e : firsts) {
            if (e.second.cost > cap) continue;
            Search two;
            vector<u64> free = vars;
            free.push_back(e.first);
            int r = two.run(target, cap - e.second.cost, free);
            if (r < 0) continue;
            best = r + e.second.cost;
            cap = best - 1;
            const Cell &x = cells[e.second.cell];
            string def = "x = " + x.name + "(";
            for (int i = 0; i < x.pins; i++) def += (i ? ", " : "") + names[e.second.in[i]];
            std::unordered_map<u64, string> nm = names;
            nm[e.first] = "x";
            text = def + "); y = " + two.show(target, nm);
        }
    }
    if (best < 0) printf("- %zu\n", seen);
    else printf("%d %zu %s\n", best, seen, text.c_str());
    return 0;
}
