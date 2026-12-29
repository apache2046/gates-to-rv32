// 在前缀网络里找：同一个加法器，进位网络随便改一处，立刻重搭、重调、比较。由 search.py 调用。
//
// 网络的写法和 prefix.py 一样：row[i] 里有哪些 j，就有哪些节点 (i, j)；每个节点另记它吃高有效还是低有效的输入。
// 每一轮：改一处（加、减、挪一个节点，换一个节点的极性，换一位半和的做法，让一个不着急的负载改接缓冲器）→ 拆掉旧的进位网络，搭上新的，大小号照旧 → 只调几百步大小号 → 看代价。
// 变小就留下；变大一点的按温度给机会；不留就整个退回去。
#include "core.hpp"
#include <cstdint>
#include <cstring>

int n;                                                                   // 位数
struct Leaf { int g, gpol, p, ppol; };                                   // 每一位的产生、传播：哪根线，低有效写 0
struct Sum { vector<Pin> pins; vector<int> flex; int net = -1; };        // 第 i 位的进位送给谁；flex：接的是异或门，极性反了换成同或就行
struct Half { int cell, x, g, p; bool useP; };                           // 半和：o21ai(a, b, g_n) 或 a21oi(a, b, p_n)
vector<Leaf> leaf; vector<Sum> out; vector<int> hole; vector<Half> halves;
enum { AOI, OAI, AO, OA, NAND, NOR, AND, OR, INV, XOR, XNOR, BUF, KINDS };
int fam[KINDS];

// rank、turn：上一次用的驱动强度，前两只脚有没有对调。角色 0 – 5：G，P，G 的反相，P 的反相，G 的缓冲，P 的缓冲
// via：这个节点的哪几个输入（1 高段，2 低段的 g，4 低段的 p）从缓冲器后面取；viaSum：第 i 位的进位送到和那里时经不经过缓冲器
struct Topo { uint64_t row[64]; char pol[64][64], rank[6][64][64], turn[6][64][64], via[64][64], viaSum[64]; } T0;
Topo &t = T0;
struct Role { char kind; char i, j; int first; };                         // first：没有对调时接在第一只脚上的线
vector<pair<int, Role>> mine;                                            // 现在这个网络用了哪些单元，各是什么角色

int sizeOf(int f, int drive) { const auto &r = family[f]; int best = 0; for (size_t k = 0; k < r.size(); k++) if (fabs(types[r[k]].drive - drive) < fabs(types[r[best]].drive - drive)) best = int(k); return r[best]; }
int upper(int i, int j) { uint64_t m = t.row[i] >> (j + 1); return j + 1 + __builtin_ctzll(m); }            // (i, j) 的高段是 (i, k)
int native(int kind, int i, int j) { return i == j ? (kind ? leaf[i].ppol : leaf[i].gpol) : 1 - t.pol[i][j]; }

void demolish() {
    for (int i = 0; i < n; i++) for (auto &p : out[i].pins) {              // 调大小号时可能对调过异或门的两只脚，先看看进位现在接在哪一只
        if (p.cell >= 0 && out[i].net >= 0) for (int k = 0; k < types[cells[p.cell].type].nin; k++) if (cells[p.cell].in[k] == out[i].net) p.pin = k;
        setPin(p, hole[i], false);
    }
    for (auto &[c, r] : mine) { t.rank[int(r.kind)][int(r.i)][int(r.j)] = char(types[cells[c].type].drive); t.turn[int(r.kind)][int(r.i)][int(r.j)] = cells[c].in[0] != r.first; }
    for (auto &[c, r] : mine) { dropCell(c, false); live.erase(find(live.begin(), live.end(), c)); freeSlots.push_back(c); }
    mine.clear();
}
int place(int f, Role r, vector<int> in) {
    r.first = in[0]; if (in.size() > 1 && t.turn[int(r.kind)][int(r.i)][int(r.j)]) swap(in[0], in[1]);
    if (freeSlots.empty()) { fprintf(stderr, "空位不够\n"); exit(1); }
    int c = freeSlots.back(); freeSlots.pop_back(); live.push_back(c);
    addCell(c, sizeOf(fam[f], t.rank[int(r.kind)][int(r.i)][int(r.j)]), in, false); mine.push_back({c, r});
    return cells[c].out[0];
}
void build() {
    static bool need[2][64][64][2]; static int wire[2][64][64][2], soft[2][64][64][2]; memset(need, 0, sizeof need); memset(wire, -1, sizeof wire); memset(soft, -1, sizeof soft);
    auto take = [&](int kind, int i, int j, int q, bool via) {           // 取一个信号；via：从它的缓冲器后面取，还没有就放一个
        int &w = soft[kind][i][j][q]; if (!via) return wire[kind][i][j][q];
        if (w < 0) w = place(BUF, {char(4 + kind), char(i), char(j), 0}, {wire[kind][i][j][q]});
        return w;
    };
    auto black = [&](int j) { return j > 0; };
    for (int i = 0; i < n; i++) for (int j = 0; j < i; j++) if (t.row[i] >> j & 1) {
        int k = upper(i, j), q = t.pol[i][j];
        need[0][i][k][q] = need[1][i][k][q] = need[0][k - 1][j][q] = true; if (black(j)) need[1][k - 1][j][q] = true;
    }
    vector<int> give(n, 1);                                              // 每一位的进位以哪种极性送出去
    for (int i = 0; i < n; i++) {
        bool any = !out[i].pins.empty(), stiff = false; for (int f : out[i].flex) stiff |= !f;
        int q = native(0, i, 0); if (!stiff && any) { if (!need[0][i][0][q] && need[0][i][0][1 - q]) q = 1 - q; } else q = 1;
        give[i] = q; if (any) need[0][i][0][q] = true;
    }
    // 从窄到宽搭；一个信号只有反过来的那种极性有人要，就直接用同相的单元，两种都要才补反相器
    auto finish = [&](int kind, int i, int j, int fInv, int fSame, const vector<int> &in) {
        int q = native(kind, i, j); bool a = need[kind][i][j][q], b = need[kind][i][j][1 - q];
        if (!a && !b) return;
        if (b && !a) { wire[kind][i][j][1 - q] = place(fSame, {char(kind), char(i), char(j), 0}, in); return; }
        wire[kind][i][j][q] = place(fInv, {char(kind), char(i), char(j), 0}, in);
        if (b) wire[kind][i][j][1 - q] = place(INV, {char(2 + kind), char(i), char(j), 0}, {wire[kind][i][j][q]});
    };
    for (int i = 0; i < n; i++) for (int kind = 0; kind < 2; kind++) {
        int w = kind ? leaf[i].p : leaf[i].g, q = native(kind, i, i); if (w < 0) continue;
        wire[kind][i][i][q] = w; if (need[kind][i][i][1 - q]) wire[kind][i][i][1 - q] = place(INV, {char(2 + kind), char(i), char(i), 0}, {w});
    }
    for (int d = 1; d < n; d++) for (int i = d; i < n; i++) { int j = i - d; if (!(t.row[i] >> j & 1)) continue;
        int k = upper(i, j), q = t.pol[i][j], v = t.via[i][j], gh = take(0, i, k, q, v & 1), ph = take(1, i, k, q, v & 1), gl = take(0, k - 1, j, q, v & 2);
        finish(0, i, j, q ? AOI : OAI, q ? AO : OA, {ph, gl, gh});
        if (black(j)) finish(1, i, j, q ? NAND : NOR, q ? AND : OR, {ph, take(1, k - 1, j, q, v & 4)});
    }
    for (int i = 0; i < n; i++) for (size_t s = 0; s < out[i].pins.size(); s++) {
        Pin p = out[i].pins[s]; out[i].net = take(0, i, 0, give[i], t.viaSum[i]); setPin(p, out[i].net, false);
        if (!out[i].flex[s]) continue;
        // 异或门记着“进位高有效时该用哪一种”：flex = 1 是 xor2，2 是 xnor2
        bool wantX = (out[i].flex[s] == 1) == (give[i] == 1); int ty = cells[p.cell].type; bool isX = types[ty].family == fam[XOR];
        if (wantX != isX) setType(p.cell, sizeOf(fam[wantX ? XOR : XNOR], int(types[ty].drive)), false);
    }
}

void add(int i, int j) {                                                 // 加一个节点，缺的低段一路补上
    while (i != j && !(t.row[i] >> j & 1)) { t.row[i] |= 1ULL << j; int k = upper(i, j); t.pol[i][j] = char(native(0, i, k)); i = k - 1; }
}
void legalize() { for (int i = n - 1; i > 0; i--) for (int j = i - 1; j >= 0; j--) if (t.row[i] >> j & 1) add(upper(i, j) - 1, j); }
bool isLow(int a, int j) { for (int i = a + 1; i < n; i++) if (t.row[i] >> j & 1 && upper(i, j) == a + 1) return true; return false; }

bool change() {
    int r = pick(120);
    if (r >= 112) { t.viaSum[pick(n)] ^= 1; return true; }
    if (r >= 100) { int i = 1 + pick(n - 1); vector<int> v; for (int j = 0; j < i; j++) if (t.row[i] >> j & 1) v.push_back(j); int j = v[pick(int(v.size()))]; t.via[i][j] ^= char(1 << pick(j ? 3 : 2)); return true; }
    auto extra = [&]() { vector<pair<int, int>> v; for (int i = 2; i < n; i++) for (int j = 1; j < i; j++) if (t.row[i] >> j & 1 && !isLow(i, j)) v.push_back({i, j}); return v.empty() ? make_pair(-1, -1) : v[pick(int(v.size()))]; };
    if (r < 25) { int i = 2 + pick(n - 2), j = 1 + pick(i - 1); if (t.row[i] >> j & 1) return false; add(i, j); legalize(); return true; }
    if (r < 50) { auto [i, j] = extra(); if (i < 0) return false; t.row[i] &= ~(1ULL << j); legalize(); return true; }
    if (r < 70) { auto [i, j] = extra(); if (i < 0) return false; int k = j + (pick(2) ? 1 : -1) * (1 + pick(2)); if (k < 1 || k >= i || t.row[i] >> k & 1) return false; t.row[i] &= ~(1ULL << j); add(i, k); legalize(); return true; }
    if (r < 90) { int i = 1 + pick(n - 1); vector<int> v; for (int j = 0; j < i; j++) if (t.row[i] >> j & 1) v.push_back(j); int j = v[pick(int(v.size()))]; t.pol[i][j] ^= 1; return true; }
    if (halves.empty()) return false;
    Half &h = halves[pick(int(halves.size()))]; h.useP = !h.useP;
    setType(h.cell, sizeOf(fam[h.useP ? AOI : OAI], int(types[cells[h.cell].type].drive)), false); setPin({h.cell, 2}, h.useP ? h.p : h.g, false);
    for (int i = 0; i < n; i++) for (size_t s = 0; s < out[i].pins.size(); s++) if (out[i].pins[s].cell == h.x) out[i].flex[s] = 3 - out[i].flex[s];      // 半和的极性反了，后面的异或也跟着反
    if (true) { int ty = cells[h.x].type; setType(h.x, sizeOf(fam[types[ty].family == fam[XOR] ? XNOR : XOR], int(types[ty].drive)), false); }
    return true;
}

struct Saved { vector<Net> nets; vector<Cell> cells; vector<int> live, slots, ports; vector<pair<int, Role>> mine; Topo t; vector<Half> halves; vector<Sum> out; double area, over; };
void save(Saved &s) { s.nets = nets; s.cells = cells; s.live = live; s.slots = freeSlots; s.ports = ports; s.mine = mine; s.t = t; s.halves = halves; s.out = out; s.area = area; s.over = over; }
void load(const Saved &s) { nets = s.nets; cells = s.cells; live = s.live; freeSlots = s.slots; ports = s.ports; mine = s.mine; t = s.t; halves = s.halves; out = s.out; area = s.area; over = s.over; while (!todo.empty()) { inq[todo.top().second] = 0; todo.pop(); } }

int main() {
    readLibrary(); readNetlist();
    int nh, m; long long rounds; int steps; double T, hot, cold;
    cin >> n; for (int &f : fam) cin >> f;
    leaf.resize(n); for (auto &l : leaf) cin >> l.g >> l.gpol >> l.p >> l.ppol;
    hole.resize(n); out.resize(n); for (int &h : hole) cin >> h;
    cin >> nh; halves.resize(nh); for (auto &h : halves) { cin >> h.cell >> h.x >> h.g >> h.p; h.useP = types[cells[h.cell].type].family == fam[AOI]; }
    memset(&t, 0, sizeof t); memset(t.rank, 1, sizeof t.rank); for (int i = 0; i < n; i++) t.row[i] = 1ULL << i | 1;
    cin >> m; vector<int> given; for (int k = 0; k < m; k++) { int i, j, q; cin >> i >> j >> q; t.row[i] |= 1ULL << j; t.pol[i][j] = char(q); given.push_back(q); }
    legalize();
    if (m && given[0] < 0) for (int d = 1; d < n; d++) for (int i = d; i < n; i++) if (t.row[i] >> (i - d) & 1) t.pol[i][i - d] = char(native(0, i, upper(i, i - d)));
    cin >> T >> rounds >> steps >> hot >> cold;
    if (!cin) { fprintf(stderr, "输入不完整\n"); return 1; }
    for (int i = 0; i < n; i++) if (hole[i] >= 0) for (auto &p : nets[hole[i]].sinks) {
        int f = p.cell < 0 ? -1 : types[cells[p.cell].type].family;
        out[i].pins.push_back(p); out[i].flex.push_back(f == fam[XOR] ? 1 : f == fam[XNOR] ? 2 : 0);
    }
    // 网络和大小号一起慢慢冷下来：大小号的温度 hs，网络的温度 ht，超时的罚款 mu 越来越重
    const double scale = area / 2000; double mu = 3000 * scale;
    auto polish = [&](long long k, double a, double b) { for (long long q = 0; q < k; q++) tryMove(T, mu, a * pow(b / a, double(q) / double(k)), false); };
    build(); settle(); refresh(T); polish(60000, 10, 4);
    double best = 1e9; Saved here, top; save(here); top = here; long long kept = 0;
    for (long long r = 0; r < rounds; r++) {
        double f = double(r) / double(rounds), ht = hot * pow(cold / hot, f), hs = 4 * pow(0.15 / 4, f); mu = scale * (3000 + 6000 * f);
        double cur = cost(T, mu);
        acts.clear(); olds.clear(); now++;
        if (pick(8)) {                                                   // 八次里有一次只调大小号，网络不动
            demolish();                                                  // 先拆再改：拆的时候要按旧的样子记下大小号
            if (!change()) { load(here); measure(T); continue; }
            build(); settle(); measure(T);
        }
        polish(steps, hs, hs);
        if ((r & 255) == 255) refresh(T);
        double c = cost(T, mu);
        if (c <= cur || frand() < exp((cur - c) / ht)) {
            save(here); kept++;
            double z = area + 9000 * scale * (max(0.0, worst - T) + 0.15 * tail);
            if (z < best && over <= 1e-9) { best = z; top = here; }
        } else { load(here); measure(T); }
        if (r % max(1LL, rounds / 10) == 0) fprintf(stderr, "%lld  %.0f  %.0f\n", r, cur, best);
    }
    load(top); refresh(T); polish(100000, 2, 0.05);
    printf("best %.6f %.4f %.4f %lld\n", worst, area, best, kept);
    for (int i = 1; i < n; i++) for (int j = 0; j < i; j++) if (t.row[i] >> j & 1) printf("%d %d %d\n", i, j, int(t.pol[i][j]));
    printf("half "); for (auto &h : halves) putchar(h.useP ? 'p' : 'g'); puts("");
    int k = 0; for (auto &c : cells) k += c.alive;
    printf("net %d\n", k);
    for (size_t c = 0; c < cells.size(); c++) if (cells[c].alive) { printf("%zu %d", c, cells[c].type); for (int q = 0; q < types[cells[c].type].nin; q++) printf(" %d", cells[c].in[q]); for (int q = 0; q < types[cells[c].type].nout; q++) printf(" %d", cells[c].out[q]); puts(""); }
    printf("ports"); for (int q : ports) printf(" %d", q); puts("");
}
