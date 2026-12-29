// 打磨一份已经映射好的网表：反复挑一个单元，看它的输出能不能改由别的单元、用现成的信号算出来。
//
// 一次只看一小块（窗口）：最多 14 个输入，所以每根线在所有可能的输入下的值可以全部算出来，一位对一种输入。
// 于是两件事都是精确的，不靠猜：
//   · 这个单元的输出在哪些输入下根本没有人在乎：把它翻过来，看窗口的输出变不变；
//   · 某个库单元接上某几根线，在“有人在乎”的地方是不是恰好等于它。
// 能换的里面随机挑一个，按模拟退火决定留不留：成本 = 面积 + 系数 × 超出时间要求的部分（单元延迟查工艺库的表）。
// 小电路整个就是一个窗口。大电路一块一块轮流来，每块的输入到达时间、输出要求时间都从整个电路的时序算好带进来。
//
// 用法见 polish.py，它负责把网表和工艺库写成这里读的格式，并且在最后证明结果和原来等价。
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
using namespace std;
typedef uint64_t u64;

// ───────────────────────── 随机数 ─────────────────────────
static u64 rs = 88172645463325252ull;
static inline u64 rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs; }
static inline int ri(int n) { return int((rnd() >> 11) % u64(n)); }
static inline double rf() { return double(rnd() >> 11) / 9007199254740992.0; }

// ───────────────────────── 工艺库 ─────────────────────────
struct Tab { int nx = 0, ny = 0; float x[8], y[8], v[64]; };
struct Arc { int out, in; char sense, type; Tab t[4]; bool has[4]; };             // 四张表：上升延迟、上升转换、下降延迟、下降转换
struct Setup { int d, ck; bool fall; Tab t[2]; bool has[2]; };
struct Cell { string name; int base; float area; bool use; int nin, nout; vector<float> cap, maxcap; vector<Arc> arcs; vector<Setup> setup; };
struct Base { string name; int k; u64 tt; vector<int> size; int order[6]; u64 ott; };
static vector<Cell> cells;
static vector<Base> bases;
static map<string, int> cellId, baseId;

static float lerp2(const Tab &t, float x, float y) {
    int i = 0, j = 0;
    while (i < t.nx - 2 && t.x[i + 1] <= x) i++;
    while (j < t.ny - 2 && t.y[j + 1] <= y) j++;
    if (t.ny < 2) return t.nx < 2 ? t.v[0] : t.v[i] + (t.v[i + 1] - t.v[i]) * (x - t.x[i]) / (t.x[i + 1] - t.x[i]);
    float fy = (y - t.y[j]) / (t.y[j + 1] - t.y[j]);
    float a = t.v[i * t.ny + j] + fy * (t.v[i * t.ny + j + 1] - t.v[i * t.ny + j]);
    if (t.nx < 2) return a;
    float b = t.v[(i + 1) * t.ny + j] + fy * (t.v[(i + 1) * t.ny + j + 1] - t.v[(i + 1) * t.ny + j]);
    return a + (b - a) * (x - t.x[i]) / (t.x[i + 1] - t.x[i]);
}
static void readTab(istream &f, Tab &t, bool &has) {
    f >> t.nx;
    has = t.nx > 0;
    if (!has) return;
    f >> t.ny;
    for (int i = 0; i < t.nx; i++) f >> t.x[i];
    for (int i = 0; i < t.ny; i++) f >> t.y[i];
    for (int i = 0; i < t.nx * max(1, t.ny); i++) f >> t.v[i];
}
static void readLib(const char *path) {
    ifstream f(path);
    string w;
    while (f >> w) {
        if (w != "cell") continue;
        Cell c;
        string b, tt;
        f >> c.name >> b >> c.area >> c.use >> c.nin >> c.nout >> tt;
        c.cap.resize(c.nin);
        for (auto &x : c.cap) f >> x;
        c.maxcap.resize(c.nout);
        for (auto &x : c.maxcap) f >> x;
        int n;
        f >> n;
        for (int i = 0; i < n; i++) {
            Arc a;
            f >> a.out >> a.in >> a.type >> a.sense;
            for (int q = 0; q < 4; q++) readTab(f, a.t[q], a.has[q]);
            c.arcs.push_back(a);
        }
        f >> n;
        for (int i = 0; i < n; i++) {
            Setup s;
            f >> s.d >> s.ck >> s.fall;
            for (int q = 0; q < 2; q++) readTab(f, s.t[q], s.has[q]);
            c.setup.push_back(s);
        }
        int id = int(cells.size());
        c.base = -1;
        if (tt != "-") {
            if (!baseId.count(b)) {
                Base g;
                g.name = b; g.k = c.nin; g.tt = stoull(tt, nullptr, 16);
                // 先定那些“一个值就能说了算”的脚：能早点发现接不通
                vector<pair<int, int>> r;
                for (int p = 0; p < g.k; p++) {
                    int free = 2;
                    for (int v = 0; v < 2; v++) {
                        bool z = true, o = true;
                        for (int m = 0; m < 1 << g.k; m++) if ((m >> p & 1) == v) (g.tt >> m & 1 ? z : o) = false;
                        if (z || o) free = 0;
                    }
                    r.push_back({free, p});
                }
                stable_sort(r.begin(), r.end(), [](auto a, auto b) { return a.first < b.first; });
                g.ott = 0;
                for (int i = 0; i < g.k; i++) g.order[i] = r[i].second;
                for (int m = 0; m < 1 << g.k; m++) {                       // 重排真值表：第一个定的脚放在最高位
                    int o = 0;
                    for (int i = 0; i < g.k; i++) if (m >> (g.k - 1 - i) & 1) o |= 1 << g.order[i];
                    if (g.tt >> o & 1) g.ott |= 1ull << m;
                }
                baseId[b] = int(bases.size());
                bases.push_back(g);
            }
            c.base = baseId[b];
            if (c.use) bases[c.base].size.push_back(id);
        }
        cellId[c.name] = id;
        cells.push_back(c);
    }
    for (auto &g : bases) sort(g.size.begin(), g.size.end(), [](int a, int b) { return cells[a].area < cells[b].area || (cells[a].area == cells[b].area && a < b); });
}

// 一个单元：由输入的到达、转换时间和输出的负载，算出某个输出的到达和转换时间（两个方向各取最晚、最缓的）
static inline void through(const Cell &c, int out, const float (*at)[2], const float (*sl)[2], float load, float *oat, float *osl) {
    oat[0] = oat[1] = -1e9f; osl[0] = osl[1] = 0;
    for (const Arc &a : c.arcs) {
        if (a.out != out) continue;
        for (int o = 0; o < 2; o++) {
            if (!a.has[2 * o]) continue;
            int e0 = 0, e1 = 1;
            if (a.type == 'r') e1 = 0; else if (a.type == 'f') e0 = 1;
            else if (a.sense == 'p') e0 = e1 = o; else if (a.sense == 'n') e0 = e1 = 1 - o;
            for (int e = e0; e <= e1; e++) {
                if (at[a.in][e] < -1e8f) continue;
                float d = at[a.in][e] + lerp2(a.t[2 * o], sl[a.in][e], load);
                if (d > oat[o]) oat[o] = d;
                if (a.has[2 * o + 1]) { float s = lerp2(a.t[2 * o + 1], sl[a.in][e], load); if (s > osl[o]) osl[o] = s; }
            }
        }
    }
}

// ───────────────────────── 整个电路 ─────────────────────────
struct Inst { string name; int cell; vector<int> in, out; bool frozen, ghost, alive; };   // ghost：只用来说明“哪里有人在乎”，不占面积也不算时间
struct GNet { int drv = -1, pin = 0; vector<pair<int, int>> sink; float po = 0; bool timed = false, obs = false, src = false; float at[2], sl[2], req[2], cap = 0; int topo = 0; };
static vector<Inst> inst;
static vector<GNet> net;
static vector<int> piNets, leafOrder;
static vector<u64> legal;                                 // 整个电路当窗口时：哪些输入会出现
static float T = 1e9f, lam = 0, SLEW = 0.1f;              // 时间都用 ns，电容用 pF
static int clockNet = -1;
static int tieOf(int b) { int d = net[b].drv; return d < 0 ? -1 : inst[d].cell == cellId["TIE0"] ? 0 : inst[d].cell == cellId["TIE1"] ? 1 : -1; }

static void relink() {
    for (auto &n : net) { n.sink.clear(); n.drv = -1; }
    for (int i = 0; i < int(inst.size()); i++) if (inst[i].alive) {
        for (int p = 0; p < int(inst[i].out.size()); p++) if (inst[i].out[p] >= 0) { net[inst[i].out[p]].drv = i; net[inst[i].out[p]].pin = p; }
        for (int p = 0; p < int(inst[i].in.size()); p++) if (inst[i].in[p] >= 0) net[inst[i].in[p]].sink.push_back({i, p});
    }
}
static vector<int> gorder;
static void sta() {
    for (auto &n : net) {
        n.cap = n.po;
        for (auto &s : n.sink) if (!inst[s.first].ghost) n.cap += cells[inst[s.first].cell].cap[s.second];
        n.at[0] = n.at[1] = n.src && n.drv < 0 ? 0.f : -1e9f; n.sl[0] = n.sl[1] = SLEW; n.req[0] = n.req[1] = 1e9f;
    }
    // 拓扑次序：触发器只从时钟出发
    vector<int> wait(inst.size(), 0), todo;
    vector<char> isD;
    gorder.clear();
    auto comb = [&](int i, int p) { for (auto &a : cells[inst[i].cell].arcs) if (a.in == p) return true; return inst[i].ghost; };
    for (int i = 0; i < int(inst.size()); i++) if (inst[i].alive) {
        for (int p = 0; p < int(inst[i].in.size()); p++) { int b = inst[i].in[p]; if (b >= 0 && net[b].drv >= 0 && comb(i, p)) wait[i]++; }
        if (!wait[i]) todo.push_back(i);
    }
    while (!todo.empty()) {
        int i = todo.back(); todo.pop_back();
        gorder.push_back(i);
        const Cell &c = cells[inst[i].cell];
        float at[16][2], sl[16][2];
        for (int p = 0; p < c.nin; p++) { int b = inst[i].in[p]; for (int e = 0; e < 2; e++) { at[p][e] = b >= 0 ? net[b].at[e] : -1e9f; sl[p][e] = b >= 0 ? net[b].sl[e] : SLEW; } }
        for (int o = 0; o < int(inst[i].out.size()); o++) {
            int b = inst[i].out[o];
            if (b < 0) continue;
            net[b].topo = int(gorder.size());
            if (!inst[i].ghost && !net[b].src) through(c, o, at, sl, net[b].cap, net[b].at, net[b].sl);
            for (auto &s : net[b].sink) if (comb(s.first, s.second) && --wait[s.first] == 0) todo.push_back(s.first);
        }
    }
    int live = 0;
    for (auto &x : inst) live += x.alive;
    if (int(gorder.size()) != live) { fprintf(stderr, "组合环\n"); exit(2); }
}
static float setupOf(const Setup &s, int e, float ck, float d) { return s.has[e] ? lerp2(s.t[e], ck, d) : 0.f; }
static float worst() {
    float w = 0;
    for (auto &n : net) if (n.timed) w = max(w, max(n.at[0], n.at[1]));
    for (auto &x : inst) if (x.alive) for (auto &s : cells[x.cell].setup) {
        int d = x.in[s.d], ck = x.in[s.ck];
        if (d < 0 || ck < 0) continue;
        for (int e = 0; e < 2; e++) if (net[d].at[e] > -1e8f) w = max(w, net[d].at[e] + setupOf(s, e, net[ck].sl[0], net[d].sl[e]));
    }
    return w;
}
// 某根线经过某个接收者，最晚什么时候必须到
static void sinkReq(int i, int p, float *req) {
    const Cell &c = cells[inst[i].cell];
    int b = inst[i].in[p];
    for (auto &a : c.arcs) if (a.in == p && a.type == 'c' && inst[i].out[a.out] >= 0) {
        GNet &q = net[inst[i].out[a.out]];
        for (int o = 0; o < 2; o++) if (a.has[2 * o] && q.req[o] < 1e8f) {
            int e0 = 0, e1 = 1;
            if (a.sense == 'p') e0 = e1 = o; else if (a.sense == 'n') e0 = e1 = 1 - o;
            for (int e = e0; e <= e1; e++) req[e] = min(req[e], q.req[o] - lerp2(a.t[2 * o], net[b].sl[e], q.cap));
        }
    }
    for (auto &s : c.setup) if (s.d == p && inst[i].in[s.ck] >= 0) for (int e = 0; e < 2; e++) req[e] = min(req[e], T - setupOf(s, e, net[inst[i].in[s.ck]].sl[0], net[b].sl[e]));
}
static void required() {
    for (auto &n : net) if (n.timed) n.req[0] = n.req[1] = T;
    for (auto &x : inst) if (x.alive && !x.ghost) for (auto &s : cells[x.cell].setup) if (x.in[s.d] >= 0) { int i = int(&x - &inst[0]); sinkReq(i, s.d, net[x.in[s.d]].req); }
    for (int k = int(gorder.size()) - 1; k >= 0; k--) {
        int i = gorder[k];
        if (inst[i].ghost) continue;
        for (int p = 0; p < int(inst[i].in.size()); p++) if (inst[i].in[p] >= 0) sinkReq(i, p, net[inst[i].in[p]].req);
    }
}
static double areaAll() { double a = 0; for (auto &x : inst) if (x.alive && !x.ghost) a += cells[x.cell].area; return a; }

// ───────────────────────── 窗口 ─────────────────────────
const int MAXN = 900;
enum { EMPTY = 0, LEAF = 1, GATE = 2, GHOST = 3, ZERO = 4, ONE = 5 };
struct Nd { short cell, base; short in[6]; char kind; };
struct Out { short node; float load, req[2]; bool timed, obs; int gnet; bool ffd; };          // ffd：只接着一只普通触发器的 D 脚
struct LeafIn { int gnet; float ext; float req[2]; bool timed; };
struct Win {
    int W = 1, nl = 0, n = 0;                             // 几个字；几个输入；节点编号用到哪里
    u64 last = ~0ull;
    vector<Nd> nd;
    vector<Out> outs;
    vector<LeafIn> leaf;
    vector<u64> val, care;
    vector<short> ord;
    vector<pair<int, int>> ghosts;                        // 节点、它在整个电路里是哪一个
    u64 *v(int i) { return &val[size_t(i) * W]; }
};
static vector<u64> tmpv, fv, cv, cof;
static float wat[MAXN][2], wsl[MAXN][2], wcap[MAXN];

static void evalCell(Win &w, int base, const short *in, u64 *out, const u64 *(*get)(Win &, int)) {
    const Base &g = bases[base];
    int m = 1 << g.k;
    const u64 *x[6];
    for (int i = 0; i < g.k; i++) x[i] = get(w, in[i]);
    for (int q = 0; q < w.W; q++) {
        u64 t[64];
        for (int i = 0; i < m; i++) t[i] = g.tt >> i & 1 ? ~0ull : 0ull;
        for (int i = 0, s = m; i < g.k; i++) { s >>= 1; u64 a = x[i][q]; for (int j = 0; j < s; j++) t[j] = (a & t[2 * j + 1]) | (~a & t[2 * j]); }
        out[q] = t[0];
    }
}
static const u64 *getv(Win &w, int i) { return w.v(i); }

static bool order(Win &w) {                               // 从输出往回走，只留用得到的；顺便排好先后
    static vector<char> st;
    static vector<int> stack;
    st.assign(w.n, 0);
    w.ord.clear();
    for (int pass = 0; pass < 2; pass++) for (size_t oi = 0; oi < (pass ? size_t(w.n) : w.outs.size()); oi++) {
        int root = pass ? int(oi) : w.outs[oi].node;
        if (pass && w.nd[root].kind != GHOST) continue;
        if (st[root]) continue;
        stack.assign(1, root);
        while (!stack.empty()) {
            int i = stack.back();
            const Nd &x = w.nd[i];
            if (st[i] == 2) { stack.pop_back(); continue; }
            if (st[i] == 1 || x.kind == LEAF || x.kind == ZERO || x.kind == ONE) { st[i] = 2; stack.pop_back(); if (x.kind == GATE || x.kind == GHOST) w.ord.push_back(short(i)); continue; }
            st[i] = 1;
            for (int p = 0; p < bases[x.base].k; p++) { int c = x.in[p]; if (st[c] == 1) return false; if (!st[c]) stack.push_back(c); }
        }
    }
    for (int i = w.nl + 2; i < w.n; i++) if (!st[i] && w.nd[i].kind != EMPTY) { w.nd[i].kind = EMPTY; }
    while (w.n > w.nl + 2 && w.nd[w.n - 1].kind == EMPTY) w.n--;
    return true;
}
static double tieArea = 3.7536;
static double areaOf(Win &w) {
    double a = 0; bool tie = false;
    for (int i : w.ord) if (w.nd[i].kind == GATE) { a += cells[w.nd[i].cell].area; for (int p = 0; p < bases[w.nd[i].base].k; p++) tie |= w.nd[i].in[p] == w.nl || w.nd[i].in[p] == w.nl + 1; }
    for (auto &o : w.outs) tie |= o.node == w.nl || o.node == w.nl + 1;
    return a + (tie ? tieArea : 0);
}
static double late(Win &w) {                              // 超出要求的时间，ps，全部输出加起来；再加上负载超过库里上限的惩罚
    if (lam <= 0) return 0;
    for (int i = 0; i < w.n; i++) wcap[i] = 0;
    for (int i = 0; i < w.nl; i++) wcap[i] = w.leaf[i].ext;
    for (auto &o : w.outs) wcap[o.node] += o.load;
    for (int i : w.ord) if (w.nd[i].kind == GATE) for (int p = 0; p < bases[w.nd[i].base].k; p++) wcap[w.nd[i].in[p]] += cells[w.nd[i].cell].cap[p];
    double bad = 0;
    for (int i = 0; i < w.nl; i++) {
        GNet &g = net[w.leaf[i].gnet];
        if (g.drv < 0 || g.src) { wat[i][0] = g.at[0]; wat[i][1] = g.at[1]; wsl[i][0] = g.sl[0]; wsl[i][1] = g.sl[1]; }
        else {
            const Inst &x = inst[g.drv];
            float at[16][2], sl[16][2];
            for (int p = 0; p < int(x.in.size()); p++) for (int e = 0; e < 2; e++) { at[p][e] = x.in[p] >= 0 ? net[x.in[p]].at[e] : -1e9f; sl[p][e] = x.in[p] >= 0 ? net[x.in[p]].sl[e] : SLEW; }
            through(cells[x.cell], g.pin, at, sl, wcap[i], wat[i], wsl[i]);
            if (cells[x.cell].maxcap[g.pin] > 0) bad += max(0.f, wcap[i] - cells[x.cell].maxcap[g.pin]) * 1e4;
        }
        if (w.leaf[i].timed) bad += 1000 * max(0.f, max(wat[i][0] - w.leaf[i].req[0], wat[i][1] - w.leaf[i].req[1]));
    }
    for (int i = w.nl; i < w.nl + 2; i++) { wat[i][0] = wat[i][1] = -1e9f; wsl[i][0] = wsl[i][1] = SLEW; }
    for (int i : w.ord) if (w.nd[i].kind == GATE) {
        const Nd &x = w.nd[i];
        float at[6][2], sl[6][2];
        for (int p = 0; p < bases[x.base].k; p++) for (int e = 0; e < 2; e++) { at[p][e] = wat[x.in[p]][e]; sl[p][e] = wsl[x.in[p]][e]; }
        through(cells[x.cell], 0, at, sl, wcap[i], wat[i], wsl[i]);
        if (cells[x.cell].maxcap[0] > 0) bad += max(0.f, wcap[i] - cells[x.cell].maxcap[0]) * 1e4;
    }
    for (auto &o : w.outs) if (o.timed) bad += 1000 * max(0.f, max(wat[o.node][0] - o.req[0], wat[o.node][1] - o.req[1]));
    return bad;
}

// 找一种接法：库单元 g 的各个脚接 D 里的哪几根线，恰好在有人在乎的地方等于 f
struct Found { int base; short in[6]; };
static long budget;
static int D[MAXN * 2], nD;
static vector<Found> found;
static short pick[8];
static void dfs(Win &w, const Base &g, int gi, int lv, const u64 *f, const u64 *care, int want) {
    int W = w.W, half = 1 << (g.k - lv - 1);
    u64 *c = &cof[size_t(lv) * 64 * W];
    int s0 = ri(nD);
    if (lv == g.k - 1) {
        static vector<u64> m1, m0;
        m1.resize(W); m0.resize(W);
        for (int q = 0; q < W; q++) { u64 a = c[q], b = c[W + q], d = care[q] & (a ^ b); m1[q] = d & ~(b ^ f[q]); m0[q] = d & (b ^ f[q]); }
        for (int i = 0; i < nD; i++) {
            int d = D[(s0 + i) % nD];
            budget--;
            const u64 *x = w.v(d);
            int q = 0;
            for (; q < W; q++) if ((m1[q] & ~x[q]) | (m0[q] & x[q])) break;
            if (q < W) continue;
            bool dup = false;
            for (int j = 0; j < lv; j++) dup |= pick[j] == d;
            if (dup) continue;
            pick[lv] = short(d);
            Found r;
            r.base = gi;
            for (int j = 0; j < g.k; j++) r.in[g.order[j]] = pick[j];
            found.push_back(r);
            if (int(found.size()) >= want) return;
        }
        return;
    }
    u64 *nx = &cof[size_t(lv + 1) * 64 * W];
    for (int i = 0; i < nD && budget > 0; i++) {
        int d = D[(s0 + i) % nD];
        bool dup = false;
        for (int j = 0; j < lv; j++) dup |= pick[j] == d;
        if (dup) continue;
        budget--;
        const u64 *x = w.v(d);
        int q = 0;
        for (; q < W; q++) {
            u64 a = x[q], o = 0, n = ~0ull;
            for (int m = 0; m < half; m++) { u64 t = (a & c[size_t(m + half) * W + q]) | (~a & c[size_t(m) * W + q]); nx[size_t(m) * W + q] = t; o |= t; n &= t; }
            if (care[q] & ((f[q] & ~o) | (~f[q] & n))) break;
        }
        if (q < W) continue;
        pick[lv] = short(d);
        dfs(w, g, gi, lv + 1, f, care, want);
        if (int(found.size()) >= want) return;
    }
}
static void search(Win &w, int gi, const u64 *f, const u64 *care, int want) {
    const Base &g = bases[gi];
    if (nD < g.k) return;
    for (int m = 0; m < 1 << g.k; m++) { u64 t = g.ott >> m & 1 ? ~0ull : 0ull; for (int q = 0; q < w.W; q++) cof[size_t(m) * w.W + q] = t; }
    dfs(w, g, gi, 0, f, care, want);
}

static int newNode(Win &w) {
    for (int i = w.nl + 2; i < w.n; i++) if (w.nd[i].kind == EMPTY) return i;
    if (w.n >= MAXN - 1) return -1;
    if (int(w.nd.size()) <= w.n) { w.nd.resize(w.n + 1); }
    if (w.val.size() < size_t(w.n + 1) * w.W) w.val.resize(size_t(w.n + 1) * w.W);
    return w.n++;
}
static vector<int> usable;                                // 可以拿来用的单元种类
static vector<int> usable2, usable3;                      // 其中两个脚的、三个脚的
static int ffMux = -1;                                    // “触发器里自带的二选一”：只能放在 D 脚前面，换来的是扫描触发器

static void refresh(Win &w) { for (int i : w.ord) evalCell(w, w.nd[i].base, w.nd[i].in, w.v(i), getv); }

struct Save { vector<Nd> nd; vector<Out> outs; vector<short> ord; int n; };
static void save(Win &w, Save &s) { s.nd = w.nd; s.outs = w.outs; s.ord = w.ord; s.n = w.n; }
static void back(Win &w, const Save &s) { w.nd = s.nd; w.outs = s.outs; w.ord = s.ord; w.n = s.n; }

static double anneal(Win &w, long moves, double t0, double t1) {
    static vector<char> tfo;
    Save cur, best;
    order(w);
    refresh(w);
    double A = areaOf(w), L = late(w), C = A + lam * L;
    save(w, best);
    double bestC = C;
    tmpv.resize(size_t(MAXN) * w.W);
    fv.resize(w.W); cv.resize(w.W); cof.resize(size_t(7) * 64 * w.W);
    vector<int> gates;
    for (long mv = 0; mv < moves; mv++) {
        double temp = t0 * pow(t1 / t0, double(mv) / double(moves));
        gates.clear();
        for (int i : w.ord) if (w.nd[i].kind == GATE) gates.push_back(i);
        if (gates.empty()) break;
        int n = gates[ri(int(gates.size()))];
        double r = rf();
        save(w, cur);
        bool changed = false, func = false;
        if (lam > 0 && r < 0.18) {                        // 只换大小号
            auto &s = bases[w.nd[n].base].size;
            int at = int(find(s.begin(), s.end(), int(w.nd[n].cell)) - s.begin()), to = at + (rf() < 0.5 ? 1 : -1);
            if (to < 0 || to >= int(s.size())) continue;
            w.nd[n].cell = short(s[to]);
            changed = true;
        } else if (lam > 0 && r < 0.24) {                 // 分担：照抄一个一样的，或者加一个缓冲器，把一部分接收者移过去
            vector<pair<int, int>> users;
            for (int i : w.ord) for (int p = 0; p < bases[w.nd[i].base].k; p++) if (w.nd[i].in[p] == n && w.nd[i].kind == GATE) users.push_back({i, p});
            if (users.size() < 2 || w.nd[n].base == ffMux) continue;
            int m = newNode(w);
            if (m < 0) continue;
            w.nd[m] = w.nd[n];
            if (rf() < 0.5) { int b = baseId["buf"]; w.nd[m].base = short(b); w.nd[m].cell = short(bases[b].size[ri(min(3, int(bases[b].size.size())))]); w.nd[m].in[0] = short(n); }
            for (auto &u : users) if (rf() < 0.5) w.nd[u.first].in[u.second] = short(m);
            memcpy(w.v(m), w.v(n), w.W * 8);
            changed = true;
        } else {
            // 一、谁排在它后面；它在哪些输入下有人在乎
            tfo.assign(w.n, 0);
            tfo[n] = 1;
            for (int i : w.ord) if (!tfo[i]) for (int p = 0; p < bases[w.nd[i].base].k; p++) if (tfo[w.nd[i].in[p]]) { tfo[i] = 1; break; }
            bool full = false;
            for (auto &o : w.outs) if (o.obs && o.node == n) full = true;
            if (full) for (int q = 0; q < w.W; q++) cv[q] = w.care[q];
            else {
                for (int q = 0; q < w.W; q++) { tmpv[size_t(n) * w.W + q] = ~w.v(n)[q]; cv[q] = 0; }
                auto alt = [](Win &w, int i) -> const u64 * { return tfo[i] ? &tmpv[size_t(i) * w.W] : w.v(i); };
                for (int i : w.ord) if (tfo[i] && i != n) evalCell(w, w.nd[i].base, w.nd[i].in, &tmpv[size_t(i) * w.W], alt);
                for (auto &o : w.outs) if (o.obs && tfo[o.node]) for (int q = 0; q < w.W; q++) cv[q] |= tmpv[size_t(o.node) * w.W + q] ^ w.v(o.node)[q];
                for (int q = 0; q < w.W; q++) cv[q] &= w.care[q];
            }
            memcpy(&fv[0], w.v(n), w.W * 8);
            bool atD = false;                             // 它只供一只触发器的 D 脚用吗
            for (auto &o : w.outs) if (o.node == n && o.ffd) atD = true;
            for (auto &o : w.outs) if (o.node == n && !o.ffd) atD = false;
            for (int i : w.ord) for (int p = 0; p < bases[w.nd[i].base].k; p++) if (w.nd[i].in[p] == n) atD = false;
            // 二、已经有一根线就是它：直接并过去
            vector<int> same;
            nD = 0;
            for (int i = 0; i < w.n; i++) if ((i >= w.n ? 0 : w.nd[i].kind) != EMPTY && w.nd[i].kind != GHOST && !tfo[i] && !(w.nd[i].kind == GATE && w.nd[i].base == ffMux)) {
                const u64 *x = w.v(i);
                int q = 0;
                for (; q < w.W; q++) if (cv[q] & (x[q] ^ fv[q])) break;
                if (q == w.W) same.push_back(i);
                if (w.nd[i].kind != ZERO && w.nd[i].kind != ONE) D[nD++] = i;
            }
            bool isPort = false;                          // 输出端口不和别的端口、输入共用一根线
            for (auto &o : w.outs) if (o.node == n && o.load > 0 && net[o.gnet].po > 0) isPort = true;
            int to = -1;
            if (!same.empty()) {
                to = same[ri(int(same.size()))];
                if (isPort) { if (w.nd[to].kind != GATE) to = -1; for (auto &o : w.outs) if (o.node == to && net[o.gnet].po > 0) to = -1; }
            }
            if (to >= 0) {
                for (int i : w.ord) for (int p = 0; p < bases[w.nd[i].base].k; p++) if (w.nd[i].in[p] == n) w.nd[i].in[p] = short(to);
                for (auto &o : w.outs) if (o.node == n) o.node = short(to);
                changed = func = true;
            } else {
                // 三、换一个单元来算它
                budget = 2000;                            // 一步只看两千种接法：多走几步，比每一步看得仔细划算（在 S 盒上比过）
                found.clear();
                int all = nD;
                bool local = rf() < 0.6;
                static int S[64];
                int nS = 0;
                auto add = [&](int x) { if (x == w.nl || x == w.nl + 1) return; for (int i = 0; i < nS; i++) if (S[i] == x) return; if (nS < 11) S[nS++] = x; };
                if (local) {                              // 就近：它的输入，和其中几个输入自己的输入
                    const Nd &x = w.nd[n];
                    for (int p = 0; p < bases[x.base].k; p++) add(x.in[p]);
                    int more = 1 + ri(3);
                    for (int k = 0; k < more; k++) { int y = S[ri(nS)]; if (w.nd[y].kind == GATE) for (int p = 0; p < bases[w.nd[y].base].k; p++) add(w.nd[y].in[p]); }
                    if (rf() < 0.4 && all) add(D[ri(all)]);
                } else for (int k = 0; k < 8 && all; k++) add(D[ri(all)]);
                // 临时加几个还不存在的信号：某两根线的与非、或非、异或，某根线取反。用上了才算钱
                int extra = ri(local ? 14 : 24), made[32], nm = 0;
                for (int k = 0; k < extra && nm < 32 && nS >= 2; k++) {
                    int m = newNode(w);
                    if (m < 0) break;
                    int b = rf() < 0.3 ? baseId["inv"] : usable2[ri(int(usable2.size()))];
                    Nd y;
                    y.kind = GATE; y.base = short(b); y.cell = short(bases[b].size[0]);
                    int a = S[ri(nS)], c = !local && all && rf() < 0.5 ? D[ri(all)] : S[ri(nS)];
                    if (bases[b].k == 2 && a == c) { w.nd[m].kind = EMPTY; continue; }
                    y.in[0] = short(a); y.in[1] = short(c);
                    w.nd[m] = y;
                    evalCell(w, b, y.in, w.v(m), getv);
                    made[nm++] = m;
                }
                if (local) { nD = 0; for (int i = 0; i < nS; i++) D[nD++] = S[i]; }
                for (int k = 0; k < nm; k++) D[nD++] = made[k];
                if (local) {
                    int s0 = ri(int(usable.size())), st = 1 + 2 * ri(int(usable.size()) / 2);
                    if (atD && ffMux >= 0 && rf() < 0.3) search(w, ffMux, &fv[0], &cv[0], 1);
                    for (size_t k = 0; k < 15 && budget > 0 && found.size() < 3; k++) search(w, usable[(s0 + k * st) % usable.size()], &fv[0], &cv[0], int(found.size()) + 1);
                } else {
                    for (int k = 0; k < 3 && found.empty(); k++) {
                        int gi = rf() < 0.6 ? usable2[ri(int(usable2.size()))] : usable3[ri(int(usable3.size()))];
                        budget = 2000;
                        search(w, gi, &fv[0], &cv[0], 2);
                    }
                }
                if (!found.empty()) {
                    Found &y = found[ri(int(found.size()))];
                    Nd &x = w.nd[n];
                    bool eq = y.base == x.base;
                    if (eq) for (int p = 0; p < bases[y.base].k; p++) eq &= y.in[p] == x.in[p];
                    if (!eq) {
                        auto &s = bases[y.base].size;
                        x.base = short(y.base);
                        x.cell = short(s[lam > 0 && rf() < 0.35 ? ri(min(3, int(s.size()))) : 0]);
                        for (int p = 0; p < bases[y.base].k; p++) x.in[p] = y.in[p];
                        changed = func = true;
                    }
                }
            }
        }
        if (!changed) { back(w, cur); continue; }
        bool ok = order(w);
        double A2 = 0, L2 = 0;
        if (ok) {
            A2 = areaOf(w);
            double u = -temp * log(rf() + 1e-300);        // 这一步最多能容忍变差多少
            ok = A2 - C <= u;
            if (ok) { L2 = late(w); ok = A2 + lam * L2 - C <= u; }
        }
        if (!ok) { back(w, cur); continue; }
        A = A2; L = L2; C = A + lam * L;
        if (func) for (int i : w.ord) if (i == n || (i < int(tfo.size()) && tfo[i])) evalCell(w, w.nd[i].base, w.nd[i].in, w.v(i), getv);
        if (C < bestC - 1e-6) { bestC = C; save(w, best); }
    }
    back(w, best);
    refresh(w);
    return bestC;
}

// ───────────────────────── 从整个电路里取一块，再放回去 ─────────────────────────
static bool fits(int i) { return inst[i].alive && !inst[i].frozen && !inst[i].ghost && inst[i].out.size() == 1 && cells[inst[i].cell].base >= 0 && inst[i].out[0] >= 0; }
static int mark = 0;
static vector<int> seenI, seenN;

static bool grow(int seed, int maxLeaf, int maxNode, vector<int> &mem, vector<int> &leaves) {
    mark++;
    mem.assign(1, seed);
    seenI[seed] = mark;
    auto leafCount = [&](int add) {
        int c = 0;
        static int m2 = 0; static vector<int> s2;
        if (s2.size() < net.size()) s2.resize(net.size(), 0);
        m2++;
        auto one = [&](int i) { for (int b : inst[i].in) if (s2[b] != m2 && tieOf(b) < 0 && !(net[b].drv >= 0 && (seenI[net[b].drv] == mark || net[b].drv == add))) { s2[b] = m2; c++; } };
        for (int i : mem) one(i);
        if (add >= 0) one(add);
        return c;
    };
    while (int(mem.size()) < maxNode) {
        vector<int> cand;
        auto take = [&](int k) { if (k >= 0 && seenI[k] != mark && (fits(k) || inst[k].ghost)) cand.push_back(k); };
        auto users = [&](int b) {                         // 接收者很多的线，随便看几个
            auto &s = net[b].sink;
            if (s.size() < 12) for (auto &x : s) take(x.first);
            else for (int k = 0; k < 4; k++) take(s[ri(int(s.size()))].first);
        };
        for (int i : mem) { for (int b : inst[i].in) { take(net[b].drv); users(b); } users(inst[i].out[0]); }
        if (cand.empty()) break;
        int bi = -1; double bs = 1e9;
        for (int k = 0; k < 14; k++) { int c = cand[ri(int(cand.size()))]; int l = leafCount(c); if (l > maxLeaf) continue; double s = l + 1.5 * rf(); if (s < bs) { bs = s; bi = c; } }
        if (bi < 0) break;
        mem.push_back(bi);
        seenI[bi] = mark;
    }
    leaves.clear();
    static int m3 = 0; static vector<int> s3;
    if (s3.size() < net.size()) s3.resize(net.size(), 0);
    m3++;
    for (int i : mem) for (int b : inst[i].in) if (s3[b] != m3 && tieOf(b) < 0 && !(net[b].drv >= 0 && seenI[net[b].drv] == mark)) { s3[b] = m3; leaves.push_back(b); }
    if (int(leaves.size()) > maxLeaf) return false;
    // 不许有路从这一块出去，绕一圈再从输入回来
    int top = 0;
    for (int b : leaves) top = max(top, net[b].topo);
    vector<int> st;
    static vector<int> s4; static int m4 = 0;
    if (s4.size() < net.size()) s4.resize(net.size(), 0);
    m4++;
    for (int i : mem) st.push_back(inst[i].out[0]);
    while (!st.empty()) {
        int b = st.back(); st.pop_back();
        for (auto &s : net[b].sink) if (seenI[s.first] != mark && !cells[inst[s.first].cell].arcs.empty()) for (int o : inst[s.first].out) if (o >= 0 && s4[o] != m4 && net[o].topo <= top) {
            bool comb = false;
            for (auto &a : cells[inst[s.first].cell].arcs) if (a.in == s.second && a.type == 'c') comb = true;
            if (!comb) continue;
            s4[o] = m4;
            if (s3[o] == m3) return false;
            st.push_back(o);
        }
    }
    return true;
}

static void build(Win &w, const vector<int> &mem, const vector<int> &leaves) {
    int nl = int(leaves.size());
    w.nl = nl;
    int bits = max(6, nl);
    w.W = 1 << (bits - 6);
    w.nd.assign(nl + 2, Nd());
    w.val.assign(size_t(nl + 2 + mem.size() + 64) * w.W, 0);
    w.leaf.clear(); w.outs.clear(); w.ghosts.clear();
    static map<int, int> id;
    id.clear();
    for (int i = 0; i < nl; i++) {
        w.nd[i].kind = LEAF;
        id[leaves[i]] = i;
        for (int q = 0; q < w.W; q++) w.v(i)[q] = i < 6 ? (const u64[]){0xAAAAAAAAAAAAAAAAull, 0xCCCCCCCCCCCCCCCCull, 0xF0F0F0F0F0F0F0F0ull, 0xFF00FF00FF00FF00ull, 0xFFFF0000FFFF0000ull, 0xFFFFFFFF00000000ull}[i] : (q >> (i - 6) & 1 ? ~0ull : 0ull);
    }
    w.nd[nl].kind = ZERO; w.nd[nl + 1].kind = ONE;
    for (int q = 0; q < w.W; q++) w.v(nl + 1)[q] = ~0ull;
    w.care.assign(w.W, ~0ull);
    if (!legal.empty() && legal.size() == size_t(w.W)) w.care = legal;
    w.n = nl + 2;
    for (int i : mem) { id[inst[i].out[0]] = w.n++; }
    w.nd.resize(w.n);
    for (int i : mem) {
        Nd &x = w.nd[id[inst[i].out[0]]];
        x.kind = inst[i].ghost ? GHOST : GATE;
        x.cell = short(inst[i].cell); x.base = short(cells[inst[i].cell].base);
        for (size_t p = 0; p < inst[i].in.size(); p++) { int b = inst[i].in[p], c = tieOf(b); x.in[p] = short(c >= 0 ? nl + c : id[b]); }
        if (inst[i].ghost) w.ghosts.push_back({id[inst[i].out[0]], i});
    }
    auto outside = [&](int b, float &load, float *req, bool &timed, bool &obs) {
        load = net[b].po; timed = net[b].timed; obs = net[b].obs;
        req[0] = req[1] = net[b].timed ? T : 1e9f;
        bool any = net[b].timed || net[b].obs || net[b].po > 0;
        for (auto &s : net[b].sink) if (seenI[s.first] != mark) {
            any = obs = true;
            if (inst[s.first].ghost) continue;
            load += cells[inst[s.first].cell].cap[s.second];
            sinkReq(s.first, s.second, req);
        }
        if (req[0] < 1e8f || req[1] < 1e8f) timed = true;
        return any;
    };
    for (int i = 0; i < nl; i++) {
        LeafIn l;
        bool obs;
        l.gnet = leaves[i];
        outside(leaves[i], l.ext, l.req, l.timed, obs);
        w.leaf.push_back(l);
    }
    for (int i : mem) {
        Out o;
        int b = inst[i].out[0];
        if (!outside(b, o.load, o.req, o.timed, o.obs)) continue;
        o.node = short(id[b]); o.gnet = b;
        o.ffd = false;
        if (net[b].sink.size() == 1 && net[b].po == 0 && !net[b].obs) {
            const Cell &c = cells[inst[net[b].sink[0].first].cell];
            o.ffd = c.name.find("__dfxtp_") != string::npos && !c.setup.empty() && c.setup[0].d == net[b].sink[0].second;
        }
        w.outs.push_back(o);
    }
}

static long serial = 0;
static void put(Win &w, const vector<int> &mem) {
    vector<int> slot;                                     // 旧的编号先让出来，再用上
    for (int i : mem) if (!inst[i].ghost) { inst[i].alive = false; slot.push_back(i); }
    vector<int> gn(w.n, -1), spare;
    for (int i = 0; i < w.nl; i++) gn[i] = w.leaf[i].gnet;
    vector<char> kept(net.size(), 0);
    for (int pass = 0; pass < 2; pass++) for (auto &o : w.outs) if ((net[o.gnet].po > 0) == !pass)         // 端口的线优先留住
        if ((w.nd[o.node].kind == GATE || w.nd[o.node].kind == GHOST) && gn[o.node] < 0) { gn[o.node] = o.gnet; kept[o.gnet] = 1; }
    for (int i : mem) if (!inst[i].ghost && !kept[inst[i].out[0]]) spare.push_back(inst[i].out[0]);
    for (auto &g : w.ghosts) gn[g.first] = inst[g.second].out[0];
    auto fresh = [&]() {
        if (!spare.empty()) { int b = spare.back(); spare.pop_back(); if (!kept[b]) return b; }
        net.push_back(GNet()); if (seenN.size() < net.size()) seenN.resize(net.size() + 64, 0);
        return int(net.size()) - 1;
    };
    // 两个输出并成了一根线：外面原来接旧线的，都改接到新线上
    vector<pair<int, int>> moved;
    for (auto &o : w.outs) {
        int k = o.node;
        if (k == w.nl || k == w.nl + 1) { moved.push_back({o.gnet, k == w.nl ? -2 : -3}); continue; }
        if (gn[k] != o.gnet) moved.push_back({o.gnet, gn[k]});
    }
    for (int i : w.ord) if (gn[i] < 0) { int b = fresh(); bool used = false; for (auto &o : w.outs) used |= o.gnet == b; if (used) { net.push_back(GNet()); b = int(net.size()) - 1; } gn[i] = b; }
    static int tieNet[2] = {-1, -1};
    auto tie = [&](int one) {
        for (auto &x : inst) if (tieNet[one] < 0 && x.alive && x.cell == cellId[one ? "TIE1" : "TIE0"]) tieNet[one] = x.out[0];
        if (tieNet[one] < 0) {
            net.push_back(GNet());
            int b = int(net.size()) - 1;
            Inst t;
            t.name = one ? "polish_tie1" : "polish_tie0"; t.cell = cellId[one ? "TIE1" : "TIE0"]; t.out = {b}; t.frozen = true; t.ghost = false; t.alive = true;
            inst.push_back(t);
            seenI.resize(inst.size() + 64, 0);
            net[b].src = true;
            tieNet[one] = b;
        }
        return tieNet[one];
    };
    auto at = [&](int k) { return k == w.nl ? tie(0) : k == w.nl + 1 ? tie(1) : gn[k]; };
    for (auto &g : w.ghosts) for (size_t p = 0; p < inst[g.second].in.size(); p++) { int b = at(w.nd[g.first].in[p]); inst[g.second].in[p] = b; }
    for (int i : w.ord) {
        const Nd &x = w.nd[i];
        if (x.kind != GATE) continue;
        Inst y;
        y.name = "p" + to_string(serial++); y.cell = x.cell; y.frozen = y.ghost = false; y.alive = true;
        for (int p = 0; p < bases[x.base].k; p++) y.in.push_back(at(x.in[p]));
        y.out = {gn[i]};
        if (!slot.empty()) { inst[slot.back()] = y; slot.pop_back(); } else { inst.push_back(y); if (seenI.size() < inst.size()) seenI.resize(inst.size() + 64, 0); }
    }
    for (auto &m : moved) {
        int to = m.second == -2 ? tie(0) : m.second == -3 ? tie(1) : m.second;
        for (auto &x : inst) if (x.alive) for (auto &b : x.in) if (b == m.first) b = to;      // 窗口里的接法不会用到旧线，只有外面的会
    }
    relink();
}

// 一只触发器里存的是 0 还是 1，外面看不见。改存反码：D 前面、Q 后面各添一个反相器，再让两头的小块把它们化掉。
// 化完要是小了就留下，名字后面加 _n 做记号；没有小就原样退回去。
static long flips(Win &win, long moves, double t0, double t1, int maxLeaf, int maxNode) {
    vector<int> ffs;
    for (int i = 0; i < int(inst.size()); i++) if (inst[i].alive && cells[inst[i].cell].name.find("__dfxtp_") != string::npos) ffs.push_back(i);
    for (size_t i = ffs.size(); i > 1; i--) swap(ffs[i - 1], ffs[ri(int(i))]);
    long kept = 0;
    int invc = bases[baseId["inv"]].size[0];
    vector<int> mem, leaves;
    double shown = 0;
    for (size_t k = 0; k < ffs.size(); k++) {
        int i = ffs[k];
        const Cell &c = cells[inst[i].cell];
        int pd = c.setup[0].d;
        int d = inst[i].in[pd], q = inst[i].out[0];
        if (d < 0 || q < 0 || net[q].po > 0 || net[q].obs || tieOf(d) >= 0) continue;
        vector<Inst> keepI = inst;
        vector<GNet> keepN = net;
        sta();
        double a0 = areaAll(), w0 = worst();
        auto add = [&](int from, int to) {
            Inst x;
            x.name = "p" + to_string(serial++); x.cell = invc; x.in = {from}; x.out = {to}; x.frozen = x.ghost = false; x.alive = true;
            inst.push_back(x);
            if (seenI.size() < inst.size()) seenI.resize(inst.size() + 64, 0);
            return int(inst.size()) - 1;
        };
        net.push_back(GNet()); net.push_back(GNet());
        int nd = int(net.size()) - 2, nq = nd + 1;
        inst[i].in[pd] = nd; inst[i].out[0] = nq;
        int s1 = add(d, nd), s2 = add(nq, q);
        relink();
        for (int side = 0; side < 2; side++) for (int turn = 0; turn < 2; turn++) {
            int b = side ? nq : nd, seed = side ? (net[b].sink.empty() ? -1 : net[b].sink[ri(int(net[b].sink.size()))].first) : net[b].drv;
            if (turn == 0) seed = side ? s2 : s1;
            if (seed < 0 || !fits(seed)) continue;
            sta();
            if (lam > 0) required();
            if (!grow(seed, maxLeaf, maxNode, mem, leaves)) continue;
            build(win, mem, leaves);
            order(win); refresh(win);
            double before = areaOf(win) + lam * late(win);
            if (anneal(win, moves, t0, t1) <= before + 1e-6) put(win, mem);
        }
        sta();
        if (areaAll() < a0 - 0.01 && worst() <= max(double(T), w0) + 1e-4) { kept++; string &s = inst[i].name; if (s.size() > 2 && s.substr(s.size() - 2) == "_n") s.resize(s.size() - 2); else s += "_n"; }
        else { inst = keepI; net = keepN; }
        if (double(k) / ffs.size() > shown + 0.1) { shown = double(k) / ffs.size(); fprintf(stderr, "  触发器 %3.0f%%  改存反码的 %ld 只，面积 %.0f\n", 100 * shown, kept, areaAll()); }
    }
    return kept;
}

int main(int argc, char **argv) {
    // polish 库 网表 结果 目标ps 系数 步数 种子 whole|块数 最多几个输入 最多几个单元 t0 t1
    if (argc < 13) { fprintf(stderr, "参数不够，见 polish.py\n"); return 1; }
    readLib(argv[1]);
    ifstream f(argv[2]);
    string w;
    int nn = 0;
    while (f >> w) {
        if (w == "nets") { f >> nn; net.resize(nn); }
        else if (w == "pi") { int b; f >> b; net[b].src = true; piNets.push_back(b); }
        else if (w == "po") { int b, t, o; float l; f >> b >> l >> t >> o; net[b].po += l; net[b].timed |= t; net[b].obs |= o; }
        else if (w == "clock") f >> clockNet;
        else if (w == "leaf") { int b; f >> b; leafOrder.push_back(b); }
        else if (w == "legal") { int n; f >> n; legal.resize(n); for (auto &x : legal) { string h; f >> h; x = stoull(h, nullptr, 16); } }
        else if (w == "inst") {
            Inst x; string c; int flag, ni, no;
            f >> x.name >> c >> flag >> ni >> no;
            if (!cellId.count(c)) { fprintf(stderr, "库里没有 %s\n", c.c_str()); return 1; }
            x.cell = cellId[c]; x.frozen = flag & 1; x.ghost = flag & 2; x.alive = true;
            x.in.resize(ni); x.out.resize(no);
            for (auto &b : x.in) f >> b;
            for (auto &b : x.out) f >> b;
            inst.push_back(x);
        }
    }
    double tps = atof(argv[4]);
    lam = float(atof(argv[5]));
    T = tps > 0 ? float(tps / 1000) : 1e8f;
    long moves = atol(argv[6]);
    rs ^= u64(atol(argv[7])) * 0x9E3779B97F4A7C15ull;
    for (int i = 0; i < 20; i++) rnd();
    bool whole = string(argv[8]) == "whole";
    int maxLeaf = atoi(argv[9]), maxNode = atoi(argv[10]);
    double t0 = atof(argv[11]), t1 = atof(argv[12]);
    for (int i = 0; i < int(bases.size()); i++) if (!bases[i].size.empty()) {
        if (bases[i].name == "ffmux") { ffMux = i; continue; }
        usable.push_back(i);
        if (bases[i].k == 2) usable2.push_back(i);
        if (bases[i].k == 3) usable3.push_back(i);
    }
    seenI.resize(inst.size() + 1024, 0); seenN.resize(net.size() + 1024, 0);
    relink();
    sta();
    double a0 = areaAll(), d0 = worst();
    vector<int> mem, leaves;
    Win win;
    if (whole) {
        mark++;
        for (int i = 0; i < int(inst.size()); i++) if (fits(i) || inst[i].ghost) { mem.push_back(i); seenI[i] = mark; }
        vector<char> s(net.size(), 0);
        for (int b : leafOrder.empty() ? piNets : leafOrder) if (b != clockNet) { s[b] = 1; leaves.push_back(b); }
        for (int i : mem) for (int b : inst[i].in) if (!s[b] && tieOf(b) < 0 && !(net[b].drv >= 0 && seenI[net[b].drv] == mark)) { s[b] = 1; leaves.push_back(b); }
        if (leaves.size() > 14) { fprintf(stderr, "输入有 %zu 个，超过 14 个，要一块一块来\n", leaves.size()); return 1; }
        if (lam > 0) required();
        build(win, mem, leaves);
        anneal(win, moves, t0, t1);
        put(win, mem);
    } else {
        long n = atol(argv[8]), good = 0, tried = 0;
        double shown = 0;
        for (long k = 0; k < n; k++) {
            if (lam > 0) { sta(); required(); } else if (k % 1 == 0) sta();
            vector<int> pool;
            int seed = -1;
            for (int t = 0; t < 200 && seed < 0; t++) { int i = ri(int(inst.size())); if (fits(i)) seed = i; }
            if (seed < 0) break;
            if (!grow(seed, maxLeaf, maxNode, mem, leaves)) continue;
            tried++;
            build(win, mem, leaves);
            order(win); refresh(win);
            double before = areaOf(win) + lam * late(win);
            double after = anneal(win, moves, t0, t1);
            if (after > before + 1e-6) continue;
            good += after < before - 1e-6;
            put(win, mem);
            if (double(k) / n > shown + 0.1) { shown = double(k) / n; fprintf(stderr, "  %3.0f%%  面积 %.0f\n", 100 * shown, areaAll()); }
        }
        fprintf(stderr, "看了 %ld 块，%ld 块变好\n", tried, good);
        if (argc > 13 && string(argv[13]) == "flip") fprintf(stderr, "%ld 只触发器改存反码\n", flips(win, moves, t0, t1, maxLeaf, maxNode));
    }
    // 没有人用的删掉
    for (bool again = true; again;) {
        again = false;
        relink();
        for (auto &x : inst) if (x.alive && !x.ghost && (!x.frozen || x.name.rfind("polish_tie", 0) == 0)) {
            bool used = false;
            for (int b : x.out) used |= b >= 0 && (!net[b].sink.empty() || net[b].po > 0 || net[b].obs || net[b].timed);
            if (!used) { x.alive = false; again = true; }
        }
    }
    relink();
    sta();
    ofstream g(argv[3]);
    g << "result " << a0 << " " << 1000 * d0 << " " << areaAll() << " " << 1000 * worst() << "\n";
    for (auto &x : inst) if (x.alive && !x.ghost) {
        g << "inst " << x.name << " " << cells[x.cell].name << " " << x.in.size() << " " << x.out.size();
        for (int b : x.in) g << " " << b;
        for (int b : x.out) g << " " << b;
        g << "\n";
    }
    return 0;
}
