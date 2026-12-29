// 整颗处理器的局部搜索：从别人给的坐标出发（工具的全局摆放，或者自己算的），先摆合法，再一小步一小步把线缩短。
// 和 ../lib/place.cpp 是同一种办法（模拟退火，每一步都合法），为几千个单元改了两处：
//   · 动作有远近：挑一个单元，朝它那些线的“中间位置”走，窗口随温度从大缩到小
//   · 对调的两小串不必等宽：段里还有空格就行，空格也是可以挪的东西
//   · 除了线长还看引脚挤不挤：每一行每 BW 格算一小块，引脚多过 cap 个，超出几个就按平方罚。引脚都要从第 2 层金属往外走，
//     一格宽正好一条轨道；光看线长，单元会把引脚最密的那些挤在一起，线再短也接不出来
// 输入（文字）：行数 格数 单元数 线数 挡住的格数 步数 起始温度 结束温度 种子 窗口 引脚的罚款 每小块几个引脚不罚；挡住的格；单元；线。输出：每个单元的 行 格 翻不翻。
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <vector>
using namespace std;
const double S = 0.46, R = 2.72;
struct Pin { int net; double dx, dy; };
struct Cell { int w, row, site, mir, seg; vector<Pin> pins; double px, py; };
struct Net { double w; vector<pair<int, int>> at; double x0, x1, y0, y1; bool port; double cost; };
struct Seg { int row, from, to; vector<int> items; int used; };       // items 只放单元，空格摊在它们之间（gap）
int nr, ns, nc, nn, nb;
vector<Cell> c; vector<Net> n; vector<Seg> seg;
vector<vector<int>> rowsegs;                                           // 每一行有哪几段，从左到右

static inline double px(const Cell& a, const Pin& p) { return a.site * S + (a.mir ? a.w * S - p.dx : p.dx); }
static inline double py(const Cell& a, const Pin& p) { return a.row * R + (a.row & 1 ? R - p.dy : p.dy); }
double cost(const Net& q) {
    double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    if (q.port) { x0 = q.x0; x1 = q.x1; y0 = q.y0; y1 = q.y1; }
    for (auto [i, k] : q.at) { const Cell& a = c[i]; const Pin& p = a.pins[k]; double x = px(a, p), y = py(a, p); x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y); }
    return q.w * (x1 - x0 + y1 - y0);
}
// 一段里单元的次序定了，空格怎样分？每个单元尽量靠近自己想去的 x（want），从左到右一次扫过去，再从右往左推回来
vector<double> want;
void lay(Seg& s) {
    int m = s.items.size(); if (!m) return;
    static vector<int> x; x.resize(m);
    int at = s.from;
    for (int k = 0; k < m; k++) { Cell& a = c[s.items[k]]; int w = (int)lround(want[s.items[k]]); x[k] = max(at, w); at = x[k] + a.w; }
    int lim = s.to;
    for (int k = m - 1; k >= 0; k--) { Cell& a = c[s.items[k]]; if (x[k] + a.w > lim) x[k] = lim - a.w; lim = x[k]; }
    at = s.from;                                                       // 推回来以后左边可能越界：再压一遍（放得下是保证过的）
    for (int k = 0; k < m; k++) { Cell& a = c[s.items[k]]; if (x[k] < at) x[k] = at; at = x[k] + a.w; a.site = x[k]; a.row = s.row; }
}
int main() {
    long moves; double t0, t1; int seed; double win, lam, cap;
    if (scanf("%d %d %d %d %d %ld %lf %lf %d %lf %lf %lf", &nr, &ns, &nc, &nn, &nb, &moves, &t0, &t1, &seed, &win, &lam, &cap) != 12) return 1;
    vector<vector<char>> blocked(nr, vector<char>(ns + 1, 0));
    for (int i = 0; i < nb; i++) { int r, a, b; if (scanf("%d %d %d", &r, &a, &b) != 3) return 1; for (int s = a; s < b && s < ns; s++) blocked[r][s] = 1; }
    c.resize(nc); n.resize(nn); want.resize(nc);
    for (int i = 0; i < nc; i++) {
        int np; if (scanf("%d %lf %lf %d %d", &c[i].w, &c[i].py, &c[i].px, &c[i].mir, &np) != 5) return 1;      // 想去的行（小数）、格
        for (int k = 0; k < np; k++) { Pin p; if (scanf("%d %lf %lf", &p.net, &p.dx, &p.dy) != 3) return 1; n[p.net].at.push_back({i, k}); c[i].pins.push_back(p); }
        want[i] = c[i].px;
    }
    for (int i = 0; i < nn; i++) { int f; if (scanf("%lf %d", &n[i].w, &f) != 2) return 1; n[i].port = f; if (f && scanf("%lf %lf %lf %lf", &n[i].x0, &n[i].x1, &n[i].y0, &n[i].y1) != 4) return 1; }
    rowsegs.resize(nr);
    for (int r = 0; r < nr; r++) for (int s = 0; s < ns;) { if (blocked[r][s]) { s++; continue; } int e = s; while (e < ns && !blocked[r][e]) e++; rowsegs[r].push_back(seg.size()); seg.push_back({r, s, e, {}, 0}); s = e; }
    auto room = [&](int k) { return seg[k].to - seg[k].from - seg[k].used; };
    // 摆合法：宽的先放，每个放进离愿望最近、还放得下的一段
    vector<int> ord(nc); for (int i = 0; i < nc; i++) ord[i] = i;
    stable_sort(ord.begin(), ord.end(), [&](int a, int b) { return c[a].w > c[b].w; });
    double far = 0;
    for (int i : ord) {
        int best = -1; double bd = 1e18;
        for (int d = 0; d < nr; d++) {
            if ((d - 1) * R > bd) break;
            for (int sg = -1; sg <= 1; sg += 2) {
                int r = (int)floor(c[i].py + 0.5) + sg * d; if (r < 0 || r >= nr || (d == 0 && sg > 0)) continue;
                for (int k : rowsegs[r]) if (room(k) >= c[i].w) { double x = min(max(c[i].px, (double)seg[k].from), (double)seg[k].to - c[i].w), e = fabs(x - c[i].px) * S + fabs(r - c[i].py) * R + 0.02 * seg[k].used; if (e < bd) bd = e, best = k; }
            }
        }
        if (best < 0) { fprintf(stderr, "no room\n"); return 2; }
        far = max(far, bd); c[i].seg = best; seg[best].used += c[i].w; seg[best].items.push_back(i);
    }
    for (auto& s : seg) { stable_sort(s.items.begin(), s.items.end(), [&](int a, int b) { return want[a] + c[a].w / 2.0 < want[b] + c[b].w / 2.0; }); lay(s); }
    double sum = 0; for (auto& q : n) sum += q.cost = cost(q);
    double first = sum;
    mt19937_64 g(seed); auto U = [&] { return (g() >> 11) * 0x1.0p-53; };
    vector<int> mark(nn, 0), touched; int stamp = 0;
    vector<int> cells; vector<double> newc;
    auto delta = [&](double& d) { stamp++; touched.clear(); newc.clear(); d = 0; for (int i : cells) for (auto& p : c[i].pins) if (mark[p.net] != stamp && n[p.net].w > 0) { mark[p.net] = stamp; touched.push_back(p.net); double v = cost(n[p.net]); newc.push_back(v); d += v - n[p.net].cost; } };
    auto keep = [&](double d) { for (size_t k = 0; k < touched.size(); k++) n[touched[k]].cost = newc[k]; sum += d; };
    // 引脚的账：哪一小块有几个引脚
    const int BW = 10; int nw = (ns + BW - 1) / BW; vector<int> bin(nr * nw, 0), bm(nr * nw, 0), tb; vector<double> tc; int bs = 0;
    auto fine = [&](int b) { double e = bin[b] - cap; return e > 0 ? lam * e * e : 0.0; };
    auto pins = [&](int i, int row, int site, int mir, int sg) {
        const Cell& a = c[i];
        for (auto& p : a.pins) { double x = site * S + (mir ? a.w * S - p.dx : p.dx); int b = row * nw + min(nw - 1, max(0, (int)(x / S / BW))); if (bm[b] != bs) bm[b] = bs, tb.push_back(b), tc.push_back(fine(b)); bin[b] += sg; }
    };
    auto fresh = [&] { bs++; tb.clear(); tc.clear(); };
    auto fines = [&] { double d = 0; for (size_t k = 0; k < tb.size(); k++) d += fine(tb[k]) - tc[k]; return d; };
    fresh(); for (int i = 0; i < nc; i++) pins(i, c[i].row, c[i].site, c[i].mir, 1);
    auto segat = [&](int r, double x) { auto& v = rowsegs[r]; int lo = 0; while (lo + 1 < (int)v.size() && seg[v[lo + 1]].from <= x) lo++; return v.empty() ? -1 : v[lo]; };
    struct Old { int i, site, row, mir, seg; double want; }; vector<Old> old;
    long acc = 0;
    for (long m = 0; m < moves; m++) {
        double f = (double)m / moves, T = t0 * pow(t1 / t0, f), d, W = max(3.0, win * pow(0.04, f));                        // W：窗口，µm
        int i = g() % nc; Cell& a = c[i];
        if (U() < 0.12) { a.mir ^= 1; cells = {i}; delta(d); double e = 0; if (lam > 0) fresh(), pins(i, a.row, a.site, 1 - a.mir, -1), pins(i, a.row, a.site, a.mir, 1), e = fines();
            if (d + e <= 0 || U() < exp(-(d + e) / T)) keep(d), acc++; else { if (lam > 0) pins(i, a.row, a.site, a.mir, -1), pins(i, a.row, a.site, 1 - a.mir, 1); a.mir ^= 1; } continue; }
        // 目标：一半时候朝它的线的中间走，一半时候在附近随便挑
        double tx = a.site * S, ty = a.row * R;
        if (U() < 0.6 && !a.pins.empty()) {
            const Net& q = n[a.pins[g() % a.pins.size()].net];
            if (q.w > 0 && q.at.size() < 40) {
                double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; if (q.port) { x0 = q.x0; x1 = q.x1; y0 = q.y0; y1 = q.y1; }
                for (auto [j, k] : q.at) if (j != i) { x0 = min(x0, c[j].site * S); x1 = max(x1, c[j].site * S); y0 = min(y0, c[j].row * R); y1 = max(y1, c[j].row * R); }
                if (x1 >= x0) { double gx = min(max(tx, x0), x1), gy = min(max(ty, y0), y1); double L = fabs(gx - tx) + fabs(gy - ty); double s = L > W ? W / L : 1; tx += (gx - tx) * s; ty += (gy - ty) * s; }
            }
        }
        tx += (U() - 0.5) * W * 0.6; ty += (U() - 0.5) * W * 0.6;
        int r = min(nr - 1, max(0, (int)lround(ty / R))); double xs = min(max(tx / S, 0.0), ns - 1.0);
        int k2 = segat(r, xs); if (k2 < 0) continue; int k1 = a.seg; Seg &s1 = seg[k1], &s2 = seg[k2];
        old.clear(); cells.clear();
        auto save = [&](Seg& s) { for (int j : s.items) { old.push_back({j, c[j].site, c[j].row, c[j].mir, c[j].seg, want[j]}); } };
        static vector<int> o1, o2; o1 = s1.items; o2 = s2.items; int u1 = s1.used, u2 = s2.used;
        if (k1 == k2) {
            save(s1); want[i] = xs; auto& it = s1.items; it.erase(find(it.begin(), it.end(), i));
            size_t p = 0; while (p < it.size() && c[it[p]].site + c[it[p]].w / 2.0 < xs) p++; it.insert(it.begin() + p, i);
            for (int j : it) if (j != i) want[j] = c[j].site; lay(s1);
        } else {
            save(s1); save(s2);
            s1.items.erase(find(s1.items.begin(), s1.items.end(), i)); s1.used -= a.w;
            size_t p = 0; while (p < s2.items.size() && c[s2.items[p]].site + c[s2.items[p]].w / 2.0 < xs) p++;
            // 放不下就从落点附近请几个出去，换到原来那一段空出来的地方
            vector<int> out; int need = a.w - (s2.to - s2.from - s2.used);
            while (need > 0 && !s2.items.empty()) { size_t q = min(p, s2.items.size() - 1); if (q > 0 && U() < 0.5) q--; int j = s2.items[q]; s2.items.erase(s2.items.begin() + q); if (q < p) p--; s2.used -= c[j].w; need -= c[j].w; out.push_back(j); if (out.size() > 4) break; }
            int ow = 0; for (int j : out) ow += c[j].w;
            if (need > 0 || s1.used + ow > s1.to - s1.from) { s1.items = o1; s2.items = o2; s1.used = u1; s2.used = u2; continue; }
            double back = a.site;
            for (int j : s1.items) want[j] = c[j].site; for (int j : s2.items) want[j] = c[j].site;
            s2.items.insert(s2.items.begin() + p, i); s2.used += a.w; a.seg = k2; want[i] = xs;
            size_t p1 = 0; while (p1 < s1.items.size() && c[s1.items[p1]].site < back) p1++;
            for (int j : out) { s1.items.insert(s1.items.begin() + p1++, j); s1.used += c[j].w; c[j].seg = k1; want[j] = back; back += c[j].w; }
            lay(s1); lay(s2);
        }
        for (auto& q : old) if (c[q.i].site != q.site || c[q.i].row != q.row) cells.push_back(q.i);      // 只重算真的挪了的
        delta(d);
        auto book = [&](int sg) { for (auto& q : old) if (c[q.i].site != q.site || c[q.i].row != q.row) { pins(q.i, q.row, q.site, q.mir, -sg); pins(q.i, c[q.i].row, c[q.i].site, c[q.i].mir, sg); } };
        double e = 0; if (lam > 0) fresh(), book(1), e = fines();
        if (d + e <= 0 || U() < exp(-(d + e) / T)) keep(d), acc++;
        else {
            if (lam > 0) book(-1);
             s1.items = o1; s2.items = o2; s1.used = u1; s2.used = u2; for (auto& q : old) { Cell& z = c[q.i]; z.site = q.site; z.row = q.row; z.mir = q.mir; z.seg = q.seg; want[q.i] = q.want; } }
    }
    double check = 0; for (auto& q : n) check += cost(q);
    int over = 0, most = 0; for (int b : bin) over += max(0, (int)(b - cap)), most = max(most, b);
    fprintf(stderr, "%.1f %.1f %.1f %ld %.1f %d %d\n", first, sum, check, acc, far, over, most);
    for (auto& q : c) printf("%d %d %d\n", q.row, q.site, q.mir);
}
