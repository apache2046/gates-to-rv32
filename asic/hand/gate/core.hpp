// tune.cpp 和 trees.cpp 共用的部分：网表、延迟表、改一处只重算一片的时序，和“随便试一个小改动”的那一步。
// 延迟表和插值方法与 tools/netsta.py 相同，两边算出来的延迟逐位一致（tune.py 的 start 可以对账）。
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <queue>
#include <string>
#include <vector>
using namespace std;

struct Tab { int nx = 0, ny = 0; double x[8], y[8], v[64]; };
struct Arc { int in, out, sense; int d[2], t[2]; };                    // d、t：升、降两张表的编号，没有就是 -1
struct Type { string name; double area, drive; int family, nin, nout; vector<double> cap, maxcap; vector<Arc> arcs; };
struct Pin { int cell, pin; };                                          // cell < 0：第 -1-cell 个输出端口
struct Net { double cap = 0, fix = 0, at[2], slew[2]; int driver = -1; vector<Pin> sinks; int level = 0; };
struct Cell { int type = -1; int in[8], out[3]; bool keep = false, alive = false; };

vector<Tab> tabs; vector<Type> types; vector<vector<int>> family; vector<vector<pair<int, int>>> same;
vector<Net> nets; vector<Cell> cells; vector<int> ports; vector<double> portcap, portoff; int bufFamily = -1;
double wire0 = 0, wire1 = 0;                                             // 每根线、每个负载另加多少电容（pF）
const double NONE = -1e9;
double area = 0, over = 0;                                               // 总面积；超过 max_capacitance 的部分之和
int nN, nC, nP, spare;                                                   // 读进来的线、单元、输出端口各有几个；另外留了几个空位给新单元
vector<int> live, freeSlots;                                             // 可以动的单元；空着的位置

unsigned long long seed64 = 88172645463325252ULL;
inline unsigned rnd() { seed64 ^= seed64 << 13; seed64 ^= seed64 >> 7; seed64 ^= seed64 << 17; return unsigned(seed64 >> 32); }
inline double frand() { return rnd() / 4294967296.0; }
inline int pick(int n) { return int((unsigned long long)rnd() * n >> 32); }

inline double look(const Tab &t, double s, double l) {
    int i = 0, j = 0;
    while (i < t.nx - 2 && t.x[i + 1] <= s) i++;
    while (j < t.ny - 2 && t.y[j + 1] <= l) j++;
    const double *a = t.v + i * t.ny + j, *b = a + t.ny;
    double fy = (l - t.y[j]) / (t.y[j + 1] - t.y[j]), fx = (s - t.x[i]) / (t.x[i + 1] - t.x[i]);
    double p = a[0] + fy * (a[1] - a[0]), q = b[0] + fy * (b[1] - b[0]);
    return p + fx * (q - p);
}

// ───────────── 改动，和撤销用的流水账 ─────────────
struct Old { int net; double at[2], slew[2]; };
struct Act { int kind, a, b, old; };                                     // 0 换型号  1 单元的脚换线  2 端口换线  3 新增单元  4 去掉单元
vector<Old> olds; vector<Act> acts; vector<int> stamp; int now = 0;
priority_queue<pair<int, int>, vector<pair<int, int>>, greater<pair<int, int>>> todo; vector<char> inq;

void touch(int c) { if (c >= 0 && !inq[c]) { inq[c] = 1; int l = 0; for (int k = 0; k < types[cells[c].type].nout; k++) l = max(l, nets[cells[c].out[k]].level); todo.push({l, c}); } }
double loadOver(int n) { int d = nets[n].driver; if (d < 0) return 0; const Type &t = types[cells[d].type]; for (int k = 0; k < t.nout; k++) if (cells[d].out[k] == n) return max(0.0, nets[n].cap - t.maxcap[k]); return 0; }
void addCap(int n, double c) { over -= loadOver(n); nets[n].cap += c; over += loadOver(n); touch(nets[n].driver); }
double pinCap(const Pin &p) { return p.cell < 0 ? portcap[-1 - p.cell] : types[cells[p.cell].type].cap[p.pin]; }
void unlink(int n, Pin p) { auto &s = nets[n].sinks; for (size_t i = 0; i < s.size(); i++) if (s[i].cell == p.cell && s[i].pin == p.pin) { s[i] = s.back(); s.pop_back(); break; } addCap(n, -pinCap(p) - wire1); }
void link(int n, Pin p) { nets[n].sinks.push_back(p); addCap(n, pinCap(p) + wire1); }

void setType(int c, int t, bool log = true) {
    Cell &k = cells[c]; if (log) acts.push_back({0, c, 0, k.type});
    const Type &a = types[k.type], &b = types[t];
    for (int j = 0; j < a.nout; j++) over -= loadOver(k.out[j]);
    area += b.area - a.area; k.type = t;
    for (int j = 0; j < a.nout; j++) over += loadOver(k.out[j]);
    for (int i = 0; i < a.nin; i++) if (k.in[i] >= 0 && a.cap[i] != b.cap[i]) addCap(k.in[i], b.cap[i] - a.cap[i]);
    touch(c);
}
void setPin(Pin p, int n, bool log = true) {
    int &w = p.cell < 0 ? ports[-1 - p.cell] : cells[p.cell].in[p.pin];
    if (log) acts.push_back({p.cell < 0 ? 2 : 1, p.cell, p.pin, w});
    unlink(w, p); w = n; link(n, p); touch(p.cell);
}
void addCell(int c, int t, const vector<int> &in, bool log = true) {     // 只有一个输出的单元，输出线是这个空位自己的
    Cell &k = cells[c]; k.type = t; k.alive = true; area += types[t].area; int o = k.out[0], l = 0;
    nets[o].driver = c; over += loadOver(o);
    for (size_t i = 0; i < in.size(); i++) { k.in[i] = in[i]; l = max(l, nets[in[i]].level); link(in[i], {c, int(i)}); }
    nets[o].level = l + 1; touch(c);
    if (log) acts.push_back({3, c, t, in[0]});
}
void dropCell(int c, bool log = true) {
    Cell &k = cells[c]; for (int i = 0; i < types[k.type].nin; i++) unlink(k.in[i], {c, i});
    over -= loadOver(k.out[0]); area -= types[k.type].area; k.alive = false; nets[k.out[0]].driver = -1;
    if (log) acts.push_back({4, c, k.type, k.in[0]});
}

void evalCell(int c) {
    const Cell &k = cells[c]; const Type &t = types[k.type];
    double at[3][2], sl[3][2];
    for (int o = 0; o < t.nout; o++) at[o][0] = at[o][1] = NONE, sl[o][0] = sl[o][1] = 0;
    for (const Arc &a : t.arcs) {
        int s = k.in[a.in]; if (s < 0) continue;
        const Net &src = nets[s]; double load = nets[k.out[a.out]].cap;
        for (int e = 0; e < 2; e++) {
            if (a.d[e] < 0) continue;
            for (int q = 0; q < 2; q++) {
                if ((a.sense == 0 && q != e) || (a.sense == 1 && q == e) || src.at[q] < -1e8) continue;
                double late = src.at[q] + look(tabs[a.d[e]], src.slew[q], load);
                if (late > at[a.out][e]) at[a.out][e] = late;
                if (a.t[e] >= 0) { double w = look(tabs[a.t[e]], src.slew[q], load); if (w > sl[a.out][e]) sl[a.out][e] = w; }
            }
        }
    }
    for (int o = 0; o < t.nout; o++) {
        Net &n = nets[k.out[o]];
        if (n.at[0] == at[o][0] && n.at[1] == at[o][1] && n.slew[0] == sl[o][0] && n.slew[1] == sl[o][1]) continue;
        if (stamp[k.out[o]] != now) { stamp[k.out[o]] = now; olds.push_back({k.out[o], {n.at[0], n.at[1]}, {n.slew[0], n.slew[1]}}); }
        for (int e = 0; e < 2; e++) n.at[e] = at[o][e], n.slew[e] = sl[o][e];
        for (const Pin &p : n.sinks) if (p.cell >= 0) { if (nets[cells[p.cell].out[0]].level <= n.level) for (int j = 0; j < types[cells[p.cell].type].nout; j++) nets[cells[p.cell].out[j]].level = n.level + 1; touch(p.cell); }
    }
}
void settle() { while (!todo.empty()) { int c = todo.top().second; todo.pop(); if (!inq[c]) continue; inq[c] = 0; if (cells[c].alive) evalCell(c); } }

double worst, tail;                                                      // 最慢的输出；超过目标的部分之和
int slowest;
void measure(double target) {
    worst = NONE; tail = 0; slowest = 0;
    for (size_t i = 0; i < ports.size(); i++) {
        if (ports[i] < 0) continue;
        double a = max(nets[ports[i]].at[0], nets[ports[i]].at[1]) + portoff[i];
        if (a > worst) worst = a, slowest = int(i);
        if (a > target) tail += a - target;
    }
}
void undo() {
    while (!acts.empty()) {
        Act a = acts.back(); acts.pop_back();
        if (a.kind == 0) setType(a.a, a.old, false);
        else if (a.kind == 1 || a.kind == 2) setPin({a.a, a.b}, a.old, false);
        else if (a.kind == 3) dropCell(a.a, false);
        else addCell(a.a, a.b, {a.old}, false);
    }
    while (!todo.empty()) { inq[todo.top().second] = 0; todo.pop(); }
    for (auto &o : olds) for (int e = 0; e < 2; e++) nets[o.net].at[e] = o.at[e], nets[o.net].slew[e] = o.slew[e];
}
void refresh(double target) {                                            // 从头再算一遍：浮点的零头不让它攒起来
    for (size_t q = 0; q < nets.size(); q++) { double c = nets[q].fix + wire0; for (auto &p : nets[q].sinks) c += pinCap(p) + wire1; nets[q].cap = c; touch(nets[q].driver); }
    over = area = 0; for (size_t q = 0; q < nets.size(); q++) over += loadOver(int(q));
    for (auto &c : cells) if (c.alive) area += types[c.type].area;
    acts.clear(); olds.clear(); now++; settle(); measure(target);
}

int root(int n) { while (nets[n].driver >= 0 && types[cells[nets[n].driver].type].family == bufFamily) n = cells[nets[n].driver].in[0]; return n; }
bool below(int n, int c) { while (nets[n].driver >= 0 && types[cells[nets[n].driver].type].family == bufFamily) { if (nets[n].driver == c) return true; n = cells[nets[n].driver].in[0]; } return false; }

int onPath() {                                                           // 从最慢的输出往回走，随便停在一个单元上
    int n = ports[slowest], e = nets[n].at[0] > nets[n].at[1] ? 0 : 1, found = -1, seen = 0;
    while (nets[n].driver >= 0) {
        int c = nets[n].driver; seen++; if (pick(seen) == 0) found = c;
        const Type &t = types[cells[c].type]; double best = NONE; int bn = -1, be = 0;
        for (const Arc &a : t.arcs) {
            int s = cells[c].in[a.in]; if (cells[c].out[a.out] != n || s < 0 || a.d[e] < 0) continue;
            for (int q = 0; q < 2; q++) {
                if ((a.sense == 0 && q != e) || (a.sense == 1 && q == e) || nets[s].at[q] < -1e8) continue;
                double l = nets[s].at[q] + look(tabs[a.d[e]], nets[s].slew[q], nets[n].cap); if (l > best) best = l, bn = s, be = q;
            }
        }
        if (bn < 0) break;
        n = bn; e = be;
    }
    return found;
}

// 要付的代价：面积，加上超时的罚款。mu 是每 ns 罚多少 µm²
inline double cost(double T, double mu) { return area + mu * max(0.0, worst - T) + 0.15 * mu * tail + 3e3 * over; }

// 随便挑一个小改动，试一下，按温度决定留不留。返回 1 留下，0 退回，-1 这一步没有东西可改
int tryMove(double T, double mu, double temp, bool bufs) {
    acts.clear(); olds.clear(); now++;
    double was = cost(T, mu), w0 = worst, tl0 = tail; int s0 = slowest;
    unsigned r = pick(100);
    if (bufs && r < 12) {
        int what = pick(3);
        if (what == 0) {                                                 // 插一个缓冲器，带走一部分负载
            if (freeSlots.empty()) return -1;
            int net = pick(int(nets.size())); if (nets[net].sinks.size() < 2) return -1;
            if (nets[net].driver < 0 && nets[net].at[0] < -1e8) return -1;
            vector<Pin> s; for (auto &p : nets[net].sinks) if (rnd() & 1) s.push_back(p);
            if (s.empty() || s.size() == nets[net].sinks.size()) return -1;
            int c = freeSlots.back(); addCell(c, family[bufFamily][pick(min(4, int(family[bufFamily].size())))], {net}); for (auto &p : s) setPin(p, cells[c].out[0]);
        } else {
            int c = live[pick(int(live.size()))];
            if (what == 1) {                                             // 拆一个缓冲器
                int tries = 0; while (types[cells[c].type].family != bufFamily && ++tries < 40) c = live[pick(int(live.size()))];
                if (types[cells[c].type].family != bufFamily) return -1;
                vector<Pin> s = nets[cells[c].out[0]].sinks; for (auto &p : s) setPin(p, cells[c].in[0]);
                dropCell(c);
            } else {                                                     // 一个负载换到同一个信号的另一根线上
                const Type &t = types[cells[c].type]; int p = pick(t.nin), from = cells[c].in[p]; if (from < 0) return -1;
                vector<int> opt, st{root(from)};
                while (!st.empty()) { int x = st.back(); st.pop_back(); if (x != from) opt.push_back(x); for (auto &q : nets[x].sinks) if (q.cell >= 0 && types[cells[q.cell].type].family == bufFamily) st.push_back(cells[q.cell].out[0]); }
                if (opt.empty()) return -1;
                int to = opt[pick(int(opt.size()))]; if (t.family == bufFamily && below(to, c)) return -1;
                setPin({c, p}, to);
            }
        }
    } else {
        int c = r < 45 ? onPath() : live[pick(int(live.size()))]; if (c < 0 || cells[c].keep) return -1;
        int fam = types[cells[c].type].family; const auto &row = family[fam];
        if (!same[fam].empty() && r % 5 == 0) {                          // 两只等价的脚对调
            auto s = same[fam][pick(int(same[fam].size()))]; int x = cells[c].in[s.first], y = cells[c].in[s.second]; if (x == y || x < 0 || y < 0) return -1;
            setPin({c, s.first}, y); setPin({c, s.second}, x);
        } else {                                                         // 换大一号或小一号
            if (row.size() < 2) return -1;
            int i = int(find(row.begin(), row.end(), cells[c].type) - row.begin()), j = i + (r < 45 ? (pick(3) ? 1 : -1) : (pick(3) ? -1 : 1)) * (pick(4) ? 1 : 2);
            if (j < 0 || j >= int(row.size())) return -1;
            setType(c, row[j]);
        }
    }
    settle(); measure(T);
    double d = cost(T, mu) - was;
    if (d <= 0 || frand() < exp(-d / temp)) {
        for (auto &a : acts) { if (a.kind == 3) { live.push_back(a.a); freeSlots.erase(find(freeSlots.begin(), freeSlots.end(), a.a)); } if (a.kind == 4) { live.erase(find(live.begin(), live.end(), a.a)); if (a.a >= nC) freeSlots.push_back(a.a); } }
        return 1;
    }
    undo(); worst = w0; tail = tl0; slowest = s0;
    return 0;
}

// ───────────── 读入：格式见 tune.py 的 problem() ─────────────
void readLibrary() {
    int nT, nTab, nF; string word;
    cin >> word >> nT >> nTab; tabs.resize(nTab);
    for (auto &t : tabs) { cin >> t.nx >> t.ny; for (int i = 0; i < t.nx; i++) cin >> t.x[i]; for (int i = 0; i < t.ny; i++) cin >> t.y[i]; for (int i = 0; i < t.nx * t.ny; i++) cin >> t.v[i]; }
    types.resize(nT);
    for (auto &t : types) {
        int na; cin >> t.name >> t.area >> t.drive >> t.family >> t.nin >> t.nout >> na; t.cap.resize(t.nin); t.maxcap.resize(t.nout); t.arcs.resize(na);
        for (auto &c : t.cap) cin >> c; for (auto &c : t.maxcap) cin >> c;
        for (auto &a : t.arcs) cin >> a.in >> a.out >> a.sense >> a.d[0] >> a.t[0] >> a.d[1] >> a.t[1];
    }
    cin >> nF; family.resize(nF); same.resize(nF);
    for (int f = 0; f < nF; f++) { int n, m; cin >> n >> m; family[f].resize(n); same[f].resize(m); for (auto &x : family[f]) cin >> x; for (auto &x : same[f]) cin >> x.first >> x.second; }
}
void readNetlist() {
    cin >> bufFamily >> nN >> nC >> nP >> spare >> wire0 >> wire1 >> seed64; seed64 = seed64 * 0x9E3779B97F4A7C15ULL | 1;
    nets.resize(nN + spare); cells.resize(nC + spare); inq.assign(nC + spare, 0); stamp.assign(nN + spare, 0);
    for (int i = 0; i < nN; i++) { double at, sl; cin >> at >> sl >> nets[i].fix; nets[i].at[0] = nets[i].at[1] = at; nets[i].slew[0] = nets[i].slew[1] = sl; }
    for (int i = nN; i < nN + spare; i++) nets[i].at[0] = nets[i].at[1] = NONE, nets[i].slew[0] = nets[i].slew[1] = 0;
    for (auto &n : nets) n.cap = n.fix + wire0;
    for (int c = 0; c < nC; c++) {
        Cell &k = cells[c]; int keep; cin >> k.type >> keep; k.keep = keep; k.alive = true; area += types[k.type].area;
        for (int i = 0; i < types[k.type].nin; i++) cin >> k.in[i]; for (int i = 0; i < types[k.type].nout; i++) { cin >> k.out[i]; nets[k.out[i]].driver = c; }
    }
    for (int c = 0; c < spare; c++) cells[nC + c].out[0] = nN + c, cells[nC + c].type = 0;
    ports.resize(nP); portcap.resize(nP); portoff.resize(nP);
    for (int i = 0; i < nP; i++) cin >> ports[i] >> portcap[i] >> portoff[i];
    if (!cin) { fprintf(stderr, "输入不完整\n"); exit(1); }
    now = 1;
    for (int c = 0; c < nC; c++) for (int i = 0; i < types[cells[c].type].nin; i++) if (cells[c].in[i] >= 0) link(cells[c].in[i], {c, i});
    for (int i = 0; i < nP; i++) if (ports[i] >= 0) link(ports[i], {-1 - i, 0});
    for (int c = 0; c < nC; c++) { touch(c); if (!cells[c].keep) live.push_back(c); }
    for (int c = nC + spare - 1; c >= nC; c--) freeSlots.push_back(c);
}
