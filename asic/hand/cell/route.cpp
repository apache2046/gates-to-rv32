// 单元里面的布线：晶体管已经摆好，把同名的栅极、源漏、引脚用多晶硅、li1、met1 三层接起来，不违反间距规则。
//
// 做法叫“协商”：先让每根线都走自己最短的路，撞了也不管；然后撞过的地方涨价，每根线轮流拆掉重走，
// 一轮一轮下去，能让的就让开了，直到谁也不撞谁。1995 年给 FPGA 布线用的 PathFinder 就是这个办法。
//
// 每根线走在 20 nm 的格子上。一个格点上能放的东西有十一种：三层各一种线，四种多晶硅接触，四种 li1 到 met1 的孔（后两种大一点，给引脚用）。
// 对每一种东西记一张图：“如果把它放在这个格点，会离别人的图形太近几次”。查图就知道撞不撞，不用逐个图形去量。
//
// 从标准输入读（长度都是 nm）：
//     size 宽 高 / nets 个数 / seed 数 / iters 轮数
//     fix 层 网 端 x0 y0 x1 y1        已有的图形；网 -1 是障碍；同一个端号的已经连在一起
//     diff x0 y0 x1 y1 n|p            扩散区：多晶硅线离它 75，多晶硅接触的孔离它 190（N）或 235（P）
//     free 网 x0 y0 x1 y1             这根网的多晶硅可以贴着扩散区走的地方（栅极自己的延长线）
//     pin 网 y0 y1                    这根网要有一个 met1 的落脚点，落在 0.46 的竖直走线格子上，y 在给定范围里
//     cost 层 每步的价钱              dont 网 层：这根网不许用这一层
// 写到标准输出：  rect 层名 网 x0 y0 x1 y1        最后一行  done 还撞几处 用了几轮 线长
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <queue>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <vector>
using namespace std;

const int G = 20, OFF = 0;                                   // 格子 20 nm；栅极的中心都落在格子上
const int SPACE[3] = {210, 170, 140}, WIDE[3] = {150, 170, 140};
enum { POLY, LI, M1, LICON, MCON };
const char* NAME[5] = {"poly", "li1", "met1", "licon1", "mcon"};

struct Rect { int x0, y0, x1, y1; };
struct Part { int layer, w, h; };                            // 以格点为中心的一块
struct Kind { vector<Part> parts; int lo, hi; double cost; };
vector<Kind> kinds = {
    {{{POLY, 150, 150}}, POLY, POLY, 0}, {{{LI, 170, 170}}, LI, LI, 0}, {{{M1, 140, 140}}, M1, M1, 0},
    {{{POLY, 270, 330}, {LI, 170, 330}}, POLY, LI, 26}, {{{POLY, 330, 270}, {LI, 170, 330}}, POLY, LI, 26},
    {{{POLY, 270, 330}, {LI, 330, 170}}, POLY, LI, 26}, {{{POLY, 330, 270}, {LI, 330, 170}}, POLY, LI, 26},
    {{{LI, 170, 170}, {M1, 230, 290}}, LI, M1, 26}, {{{LI, 170, 170}, {M1, 290, 230}}, LI, M1, 26},
    {{{LI, 170, 170}, {M1, 280, 320}}, LI, M1, 26}, {{{LI, 170, 170}, {M1, 340, 260}}, LI, M1, 26}};
const int NK = 11;

int W, H, NX, NY, N, nnets, iters = 60, seed = 1;
double step_cost[3] = {1.4, 1.0, 1.0};
vector<vector<unsigned short>> hard_, soft_;                 // [种类][格点]
vector<vector<float>> hist_;

struct Fix { int layer, net, term; Rect r; };
vector<Fix> fixes;
struct Diff { Rect r; char t; };
vector<Diff> diffs;
struct Free { int net; Rect r; };
vector<Free> frees;
struct Pin { int y0, y1; bool on = false; };
vector<Pin> pins;
vector<set<int>> dont;

inline int px(int i) { return OFF + G * i; }
inline int id(int x, int y) { return y * NX + x; }

// 一块图形 r 会挡住每一种东西的哪些格点：离得比间距近就算
void add(vector<vector<unsigned short>>& m, const Rect& r, int layer, int d) {
    for (int k = 0; k < NK; k++)
        for (auto& p : kinds[k].parts)
            if (p.layer == layer) {
                int s = SPACE[layer], ax = p.w / 2 + s, ay = p.h / 2 + s;
                int x0 = max(0, (int)floor((r.x0 - ax - OFF) / (double)G) + 1), x1 = min(NX - 1, (int)ceil((r.x1 + ax - OFF) / (double)G) - 1);
                int y0 = max(0, (int)floor((r.y0 - ay - OFF) / (double)G) + 1), y1 = min(NY - 1, (int)ceil((r.y1 + ay - OFF) / (double)G) - 1);
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++) m[k][id(x, y)] += d;
            }
}

Rect at(const Part& p, int n) {
    int x = px(n % NX), y = px(n / NX);
    return {x - p.w / 2, y - p.h / 2, x + p.w / 2, y + p.h / 2};
}

struct Use { int kind, node; };                              // 这根网在哪个格点放了哪一种东西
vector<vector<Use>> route;

double pres = 0.6, press = 1.25, memory = 1.0;               // 撞一次多贵；每一轮贵多少倍；历史记多重
mt19937 rng;

// 只看扩散区和边界：这个格点能不能放这一种东西
vector<vector<char>> banned;

void geometry() {
    banned.assign(NK, vector<char>(N, 0));
    for (int k = 0; k < NK; k++)
        for (int n = 0; n < N; n++) {
            for (auto& p : kinds[k].parts) {
                Rect r = at(p, n);
                int mx = SPACE[p.layer] / 2 + (p.layer == POLY ? 0 : 0);
                if (r.x0 < mx || r.x1 > W - mx) banned[k][n] = 1;                         // 离左右边界半个间距，两个单元挨着放也不会太近
                if (r.y0 < 0 || r.y1 > H) banned[k][n] = 1;
                if (p.layer == POLY)
                    for (auto& d : diffs)
                        if (r.x0 < d.r.x1 + 75 && r.x1 > d.r.x0 - 75 && r.y0 < d.r.y1 + 75 && r.y1 > d.r.y0 - 75) banned[k][n] = 1;
            }
            if (kinds[k].lo == POLY && kinds[k].hi == LI) {
                int x = px(n % NX), y = px(n / NX);
                for (auto& d : diffs) {
                    int s = 85 + (d.t == 'n' ? 190 : 235);
                    if (x > d.r.x0 - s && x < d.r.x1 + s && y > d.r.y0 - s && y < d.r.y1 + s) banned[k][n] = 1;
                }
            }
        }
}

struct Item { float f, g; int s; bool operator<(const Item& o) const { return f > o.f; } };
vector<float> best;
vector<int> from;
vector<char> via;
vector<int> touched;

// 每根网的几个端各盖住哪些状态（层 × 格点），和多晶硅可以贴着扩散区走的格点：只跟图形有关，算一次就够
vector<vector<vector<int>>> ends_;
vector<vector<char>> loose_;

void prepare() {
    ends_.assign(nnets, {}), loose_.assign(nnets, vector<char>(N, 0));
    auto range = [](int lo, int hi, int n) { return make_pair(max(0, (lo - OFF) / G - 1), min(n - 1, (hi - OFF) / G + 1)); };
    for (int n = 0; n < nnets; n++) {
        set<int> seen;
        for (auto& f : fixes)
            if (f.net == n) seen.insert(f.term);
        for (int t : seen) {
            vector<int> st;
            for (auto& f : fixes)
                if (f.net == n && f.term == t) {
                    int h = WIDE[f.layer] / 2, tol = 5;
                    auto [xa, xb] = range(f.r.x0, f.r.x1, NX);
                    auto [ya, yb] = range(f.r.y0, f.r.y1, NY);
                    for (int y = ya; y <= yb; y++)
                        for (int x = xa; x <= xb; x++)
                            if (px(x) - h >= f.r.x0 - tol && px(x) + h <= f.r.x1 + tol && px(y) - h >= f.r.y0 - tol && px(y) + h <= f.r.y1 + tol) st.push_back(f.layer * N + id(x, y));
                }
            if (st.empty()) { fprintf(stderr, "net %d term %d has no node\n", n, t); exit(2); }
            ends_[n].push_back(st);
        }
    }
    for (auto& f : frees) {
        auto [xa, xb] = range(f.r.x0, f.r.x1, NX);
        auto [ya, yb] = range(f.r.y0, f.r.y1, NY);
        for (int y = ya; y <= yb; y++)
            for (int x = xa; x <= xb; x++)
                if (px(x) - 75 >= f.r.x0 && px(x) + 75 <= f.r.x1 && px(y) - 75 >= f.r.y0 && px(y) + 75 <= f.r.y1) loose_[f.net][id(x, y)] = 1;
    }
}

vector<int> goal;
vector<int> pin_at;                                          // 每个引脚落在第几条竖直走线上；两只脚落在同一条上，外面的线就没法一直线走过去
vector<double> track_price;                                  // 抢过的走线涨价
inline int track(int x) { return (px(x) - 230 + 460 * 100 + 230) / 460 - 100; }

// 把网 n 从头走一遍
bool walk(int n) {
    const vector<vector<int>>& ends = ends_[n];
    const vector<char>& loose = loose_[n];
    if (goal.empty()) goal.assign(3 * N, -1);
    int left = 0;
    for (size_t k = 1; k < ends.size(); k++) {
        left++;
        for (int s : ends[k]) goal[s] = k;
    }
    vector<char> done(ends.size(), 0);
    vector<int> tree = ends[0];
    vector<Use>& out = route[n];
    out.clear();
    auto price = [&](int k, int nd) -> double {
        double c = kinds[k].cost;
        if (hard_[k][nd]) c += 3000;
        return c + (1 + hist_[k][nd]) * (soft_[k][nd] ? pres * (4 + 2.0 * soft_[k][nd]) : 0) + 0.25 * hist_[k][nd];
    };
    bool pin_left = pins[n].on;
    while (left || pin_left) {
        bool pinning = !left;
        // 终点们的外框，给 A* 估剩下的路
        int bx0 = 1 << 30, by0 = 1 << 30, bx1 = -1, by1 = -1;
        if (!pinning)
            for (size_t k = 1; k < ends.size(); k++)
                for (int s : ends[k])
                    if (!done[k]) { int x = s % N % NX, y = s % N / NX; bx0 = min(bx0, x), bx1 = max(bx1, x), by0 = min(by0, y), by1 = max(by1, y); }
        auto guess = [&](int s) -> float {
            if (pinning) return 0;
            int x = s % N % NX, y = s % N / NX;
            return (max({bx0 - x, x - bx1, 0}) + max({by0 - y, y - by1, 0})) * 0.999f;
        };
        for (int s : touched) best[s] = 1e30f;
        touched.clear();
        priority_queue<Item> q;
        for (int s : tree)
            if (!pinning || s / N != M1) { best[s] = 0; from[s] = -1; touched.push_back(s); q.push({guess(s), 0, s}); }
        int hit = -1, hit_kind = -1;
        while (!q.empty()) {
            Item it = q.top();
            q.pop();
            if (it.g > best[it.s]) continue;
            int s = it.s, l = s / N, nd = s % N, x = nd % NX, y = nd / NX;
            if (s >= 0 && !pinning && goal[s] >= 0) { hit = s; break; }
            if (pinning && l == M1 && via[s] >= 9 && from[s] >= 0) { hit = s; break; }
            auto go = [&](int t, double c, int k) {
                float g = it.g + c;
                if (g < best[t]) {
                    if (best[t] > 1e29f) touched.push_back(t);
                    best[t] = g, from[t] = s, via[t] = k;
                    q.push({g + guess(t), g, t});
                }
            };
            if (!dont[n].count(l) && !(pinning && l == M1)) {
                const int dx[4] = {1, -1, 0, 0}, dy[4] = {0, 0, 1, -1};
                for (int d = 0; d < 4; d++) {
                    int a = x + dx[d], b = y + dy[d];
                    if (a < 0 || b < 0 || a >= NX || b >= NY) continue;
                    int m = id(a, b);
                    if (banned[l][m] && !(l == POLY && loose[m])) continue;
                    double c = step_cost[l];
                    if (l == POLY && loose[m] && dx[d] == 0) c = 1.0;
                    go(l * N + m, c + price(l, m), l);
                }
            }
            for (int k = 3; k < NK; k++) {
                if (kinds[k].lo != l && kinds[k].hi != l) continue;
                if (banned[k][nd]) continue;
                int o = kinds[k].lo == l ? kinds[k].hi : kinds[k].lo;
                if (dont[n].count(o)) continue;
                if (pinning && (k == 7 || k == 8)) continue;          // 找落脚点时只许用大的那两种孔
                if (k >= 9) {
                    int off = (px(x) + 230) % 460;                    // 离竖直走线格子多远
                    if (!pinning || l != LI || (off > 30 && off < 430) || px(y) < pins[n].y0 || px(y) > pins[n].y1) continue;
                }
                double c = price(k, nd);
                if (k >= 9) {
                    int tr = track(x), same = 0;
                    for (int m = 0; m < nnets; m++) same += m != n && pins[m].on && pin_at[m] == tr;
                    c += track_price[tr] + same * pres * 12 * (1 + track_price[tr]);
                }
                go(o * N + nd, c, k);
            }
        }
        if (hit < 0) { fprintf(stderr, "net %d: no way, pin %d, looked at %zu\n", n, pinning, touched.size()); return false; }
        if (pinning) pin_left = false, pin_at[n] = track(hit % N % NX);
        else {
            int g = goal[hit];
            left--;
            done[g] = 1;
            for (int s : ends[g]) { goal[s] = -1; tree.push_back(s); }
        }
        for (int s = hit; from[s] >= 0; s = from[s]) {
            out.push_back({via[s], s % N});
            tree.push_back(s);
            if (via[s] >= 3) out.push_back({s / N, s % N}), out.push_back({from[s] / N, s % N});
            else out.push_back({s / N, from[s] % N});
        }
    }
    sort(out.begin(), out.end(), [](const Use& a, const Use& b) { return make_pair(a.kind, a.node) < make_pair(b.kind, b.node); });
    out.erase(unique(out.begin(), out.end(), [](const Use& a, const Use& b) { return a.kind == b.kind && a.node == b.node; }), out.end());
    return true;
}

void lay(int n, int d) {
    for (auto& u : route[n])
        for (auto& p : kinds[u.kind].parts) add(soft_, at(p, u.node), p.layer, d);
}
void own(int n, int d) {
    for (auto& f : fixes)
        if (f.net == n) add(hard_, f.r, f.layer, d);
}

int main() {
    string line, w;
    while (getline(cin, line)) {
        istringstream s(line);
        if (!(s >> w)) continue;
        if (w == "size") { s >> W >> H; NX = (W - OFF) / G + 1, NY = (H - OFF) / G + 1, N = NX * NY; }
        else if (w == "nets") { s >> nnets; pins.resize(nnets), dont.resize(nnets), route.resize(nnets); }
        else if (w == "seed") s >> seed;
        else if (w == "iters") s >> iters;
        else if (w == "press") s >> press >> memory;
        else if (w == "fix") { Fix f; s >> f.layer >> f.net >> f.term >> f.r.x0 >> f.r.y0 >> f.r.x1 >> f.r.y1; fixes.push_back(f); }
        else if (w == "diff") { Diff d; s >> d.r.x0 >> d.r.y0 >> d.r.x1 >> d.r.y1 >> d.t; diffs.push_back(d); }
        else if (w == "free") { Free f; s >> f.net >> f.r.x0 >> f.r.y0 >> f.r.x1 >> f.r.y1; frees.push_back(f); }
        else if (w == "pin") { int n; Pin p; s >> n >> p.y0 >> p.y1; p.on = true; pins[n] = p; }
        else if (w == "cost") { int l; double c; s >> l >> c; step_cost[l] = c; }
        else if (w == "dont") { int n, l; s >> n >> l; dont[n].insert(l); }
    }
    rng.seed(seed);
    hard_.assign(NK, vector<unsigned short>(N, 0)), soft_ = hard_;
    hist_.assign(NK, vector<float>(N, 0));
    best.assign(3 * N, 1e30f), from.assign(3 * N, -1), via.assign(3 * N, 0);
    geometry();
    prepare();
    for (auto& f : fixes) add(hard_, f.r, f.layer, 1);
    vector<int> order;
    for (int n = 0; n < nnets; n++) order.push_back(n);
    pin_at.assign(nnets, -1), track_price.assign(NX * G / 460 + 3, 0);
    int bad = 1 << 30, it = 0, least = 1 << 30;
    vector<vector<Use>> keep;
    for (it = 1; it <= iters && bad; it++) {
        shuffle(order.begin(), order.end(), rng);
        for (int n : order) {
            if (it > 1) lay(n, -1);
            own(n, -1);
            if (!walk(n)) { printf("done -1 %d 0\n", n); return 1; }
            own(n, 1);
            lay(n, 1);
        }
        bad = 0;
        for (int n = 0; n < nnets; n++) {
            lay(n, -1), own(n, -1);
            for (auto& u : route[n])
                if (soft_[u.kind][u.node] || hard_[u.kind][u.node]) bad++, hist_[u.kind][u.node] += memory;
            own(n, 1), lay(n, 1);
        }
        for (int n = 0; n < nnets; n++)
            for (int m = 0; m < n; m++)
                if (pins[n].on && pins[m].on && pin_at[n] == pin_at[m]) bad++, track_price[pin_at[n]] += 2;
        if (bad < least) least = bad, keep = route;
        pres = min(pres * press, 60.0);
    }
    route = keep;
    for (int n = 0; n < nnets; n++) {                        // 还撞着的地方，报出来给人看
        own(n, -1);
        for (auto& u : route[n])
            if (hard_[u.kind][u.node]) printf("clash %d %d %d %d\n", u.kind, n, px(u.node % NX), px(u.node / NX));
        own(n, 1);
    }
    soft_.assign(NK, vector<unsigned short>(N, 0));
    for (int n = 0; n < nnets; n++) lay(n, 1);
    for (int n = 0; n < nnets; n++) {
        lay(n, -1);
        for (auto& u : route[n])
            if (soft_[u.kind][u.node]) printf("clash %d %d %d %d\n", u.kind, n, px(u.node % NX), px(u.node / NX));
        lay(n, 1);
    }
    double len = 0;
    for (int n = 0; n < nnets; n++)
        for (auto& u : route[n]) {
            len += u.kind < 3;
            for (auto& p : kinds[u.kind].parts) {
                Rect r = at(p, u.node);
                printf("rect %s %d %d %d %d %d\n", NAME[p.layer], n, r.x0, r.y0, r.x1, r.y1);
            }
            if (u.kind >= 3) {
                Rect r = at({0, 170, 170}, u.node);
                printf("rect %s %d %d %d %d %d\n", u.kind < 7 ? "licon1" : "mcon", n, r.x0, r.y0, r.x1, r.y1);
            }
        }
    printf("done %d %d %.2f\n", least, it - 1, len * G / 1000);
}
