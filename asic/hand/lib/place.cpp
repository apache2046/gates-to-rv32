// 一小块标准单元的局部搜索：从给定的摆法出发，反复试三种小动作，变好就留下，变坏按温度碰运气（模拟退火）：
//   左右翻一个单元；同一段行里，相邻的两小串对调；不同的行里，等宽的两小串对调。所以每一步都是合法的摆法，不会重叠。
// 代价：每根线的半周长乘上它的权重，引脚用 LEF 里的真实位置。输入输出都是文字，由 place.py 准备和读取。
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>
using namespace std;
const double S = 0.46, R = 2.72;
struct Pin { int net; double dx, dy; };
struct Cell { int w, row, site, mir; vector<Pin> pins; double pref; };
struct Net { double w; vector<pair<int, int>> at; vector<pair<double, double>> port; double cost; };
int nr, ns, nc, nn, nb;
vector<Cell> c; vector<Net> n;
struct Seg { int row, from, to; vector<int> items; };           // items：单元的编号；-1 是一个空格
vector<Seg> seg;
double vx = 1.0, vy = 1.0;

double cost(const Net& q) {
    double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (auto [i, k] : q.at) {
        const Cell& a = c[i]; const Pin& p = a.pins[k];
        double x = a.site * S + (a.mir ? a.w * S - p.dx : p.dx), y = a.row * R + (a.row & 1 ? R - p.dy : p.dy);
        x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y);
    }
    for (auto [x, y] : q.port) { x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y); }
    return q.w * (vx * (x1 - x0) + vy * (y1 - y0));
}
void lay(Seg& s) { int x = s.from; for (int i : s.items) { if (i >= 0) { c[i].site = x; c[i].row = s.row; x += c[i].w; } else x++; } }

int main() {
    long moves; double t0, t1; int seed;
    if (scanf("%d %d %d %d %d %ld %lf %lf %d %lf %lf", &nr, &ns, &nc, &nn, &nb, &moves, &t0, &t1, &seed, &vx, &vy) != 11) return 1;
    vector<vector<char>> blocked(nr, vector<char>(ns + 1, 0));
    for (int i = 0; i < nb; i++) { int r, s; if (scanf("%d %d", &r, &s) != 2) return 1; blocked[r][s] = 1; }
    c.resize(nc); n.resize(nn);
    for (int i = 0; i < nc; i++) {
        int np; if (scanf("%d %d %lf %d %d", &c[i].w, &c[i].row, &c[i].pref, &c[i].mir, &np) != 5) return 1;
        for (int k = 0; k < np; k++) { Pin p; if (scanf("%d %lf %lf", &p.net, &p.dx, &p.dy) != 3) return 1; n[p.net].at.push_back({i, k}); c[i].pins.push_back(p); }
    }
    for (int i = 0; i < nn; i++) { int np; if (scanf("%lf %d", &n[i].w, &np) != 2) return 1; for (int k = 0; k < np; k++) { double x, y; if (scanf("%lf %lf", &x, &y) != 2) return 1; n[i].port.push_back({x, y}); } }
    // 每一行被井抽头和钉住的单元切成几段
    for (int r = 0; r < nr; r++) for (int s = 0; s < ns;) { if (blocked[r][s]) { s++; continue; } int e = s; while (e < ns && !blocked[r][e]) e++; seg.push_back({r, s, e, {}}); s = e; }
    vector<int> room(seg.size()); for (size_t k = 0; k < seg.size(); k++) room[k] = seg[k].to - seg[k].from;
    // 先宽后窄，每个单元放进离愿望最近、还放得下的一段；段里照愿望的左右次序排
    vector<int> ord(nc); for (int i = 0; i < nc; i++) ord[i] = i;
    stable_sort(ord.begin(), ord.end(), [&](int a, int b) { return c[a].w > c[b].w; });
    bool tight = false;
    {   // 照“最近”放得下全部吗？放不下就改成先塞最挤的一段，次序留给后面的搜索去修
        vector<int> r2 = room;
        for (int i : ord) { int best = -1; double bd = 1e18; for (size_t k = 0; k < seg.size(); k++) if (r2[k] >= c[i].w) { double x = min(max(c[i].pref, (double)seg[k].from), (double)seg[k].to - c[i].w), d = fabs(x - c[i].pref) * S + fabs(seg[k].row - c[i].row) * R; if (d < bd) bd = d, best = k; } if (best < 0) { tight = true; break; } r2[best] -= c[i].w; }
    }
    for (int i : ord) {
        int best = -1; double bd = 1e18;
        for (size_t k = 0; k < seg.size(); k++) if (room[k] >= c[i].w) {
            double x = min(max(c[i].pref, (double)seg[k].from), (double)seg[k].to - c[i].w), d = fabs(x - c[i].pref) * S + fabs(seg[k].row - c[i].row) * R;
            if (d < bd) bd = d, best = k;
        }
        if (best < 0) { fprintf(stderr, "no room\n"); return 2; }
        if (tight) { best = -1; for (size_t k = 0; k < seg.size(); k++) if (room[k] >= c[i].w && (best < 0 || room[k] < room[best])) best = k; }
        room[best] -= c[i].w; seg[best].items.push_back(i);
    }
    for (size_t k = 0; k < seg.size(); k++) {
        auto& it = seg[k].items;
        stable_sort(it.begin(), it.end(), [&](int a, int b) { return c[a].pref + c[a].w / 2.0 < c[b].pref + c[b].w / 2.0; });
        vector<int> out; int x = seg[k].from, left = room[k];                // 愿望里空着的地方，留空格
        for (int i : it) { while (left > 0 && c[i].pref > x + 0.5) { out.push_back(-1); left--; x++; } out.push_back(i); x += c[i].w; }
        while (left-- > 0) out.push_back(-1);
        it = out; lay(seg[k]);
    }
    double sum = 0; for (auto& q : n) sum += q.cost = cost(q);
    double first = sum;
    mt19937_64 g(seed); auto U = [&] { return (g() >> 11) * 0x1.0p-53; };
    vector<int> mark(nn, 0), touched; int stamp = 0;
    auto wid = [&](int i) { return i < 0 ? 1 : c[i].w; };
    auto delta = [&](const vector<int>& cells, double& d) { stamp++; touched.clear(); d = 0;
        for (int i : cells) for (auto& p : c[i].pins) if (mark[p.net] != stamp) { mark[p.net] = stamp; touched.push_back(p.net); d += cost(n[p.net]) - n[p.net].cost; } };
    vector<int> cells;
    for (long m = 0; m < moves; m++) {
        double T = t0 * pow(t1 / t0, (double)m / moves), d, near = 0.15 + 0.85 * (1 - (double)m / moves);
        if (U() < 0.15) {                                                      // 左右翻
            int i = g() % nc; c[i].mir ^= 1; cells = {i}; delta(cells, d);
            if (d <= 0 || U() < exp(-d / T)) { for (int q : touched) n[q].cost = cost(n[q]); sum += d; } else c[i].mir ^= 1;
            continue;
        }
        Seg& a = seg[g() % seg.size()]; if (a.items.empty()) continue;
        Seg* b;
        for (;;) { b = &seg[g() % seg.size()]; if (abs(b->row - a.row) <= max(1.0, near * nr)) break; }
        int la = 1 + g() % 3, i = g() % a.items.size(); if (i + la > (int)a.items.size()) continue;
        int wa = 0; for (int k = 0; k < la; k++) wa += wid(a.items[i + k]);
        if (b == &a) {                                                         // 同一段：相邻两小串对调，宽窄随意
            int lb = 1 + g() % 3; if (i + la + lb > (int)a.items.size()) continue;
            vector<int> old = a.items; rotate(a.items.begin() + i, a.items.begin() + i + la, a.items.begin() + i + la + lb); lay(a);
            cells.clear(); for (int k = i; k < i + la + lb; k++) if (a.items[k] >= 0) cells.push_back(a.items[k]);
            if (cells.empty()) continue; delta(cells, d);
            if (d <= 0 || U() < exp(-d / T)) { for (int q : touched) n[q].cost = cost(n[q]); sum += d; } else { a.items = old; lay(a); }
            continue;
        }
        int j = g() % b->items.size(), wb = 0, lb = 0; while (j + lb < (int)b->items.size() && wb < wa) wb += wid(b->items[j + lb++]);
        if (wb != wa) continue;
        vector<int> oa = a.items, ob = b->items, ra(oa.begin() + i, oa.begin() + i + la), rb(ob.begin() + j, ob.begin() + j + lb);
        a.items.erase(a.items.begin() + i, a.items.begin() + i + la); a.items.insert(a.items.begin() + i, rb.begin(), rb.end());
        b->items.erase(b->items.begin() + j, b->items.begin() + j + lb); b->items.insert(b->items.begin() + j, ra.begin(), ra.end());
        lay(a); lay(*b); cells.clear(); for (int q : ra) if (q >= 0) cells.push_back(q); for (int q : rb) if (q >= 0) cells.push_back(q);
        if (cells.empty()) continue; delta(cells, d);
        if (d <= 0 || U() < exp(-d / T)) { for (int q : touched) n[q].cost = cost(n[q]); sum += d; } else { a.items = oa; b->items = ob; lay(a); lay(*b); }
    }
    fprintf(stderr, "%.1f %.1f\n", first, sum);
    for (auto& q : c) printf("%d %d %d\n", q.row, q.site, q.mir);
}
