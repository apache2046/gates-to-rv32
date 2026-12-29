// 带延迟的门级仿真：数每根线一共翻了几次，毛刺也算。由 power.py 调用。
//
// 每个单元从哪只脚到输出、升还是降，延迟各查一次表（负载是真的，转换时间用时序分析算出来的那个）。
// 输入一变，先按真值表算出新的输出，过了延迟才真的翻；还没翻就又变回去的，当作被门吃掉了（惯性延迟）。
#include "core.hpp"

struct Ev { double t; int net; long long id; bool operator<(const Ev &o) const { return t > o.t || (t == o.t && id > o.id); } };

int main() {
    readLibrary(); readNetlist(); settle(); measure(0);
    vector<vector<unsigned long long>> table(types.size());              // 每种单元每个输出一张真值表
    for (size_t t = 0; t < types.size(); t++) { table[t].resize(types[t].nout); for (auto &x : table[t]) cin >> x; }
    int nin, ncyc; double period; cin >> nin >> ncyc >> period;
    vector<int> pin(nin); vector<double> off(nin); for (int i = 0; i < nin; i++) cin >> pin[i] >> off[i];
    vector<string> vec(ncyc); for (auto &s : vec) cin >> s;
    if (!cin) { fprintf(stderr, "输入不完整\n"); return 1; }
    // 延迟：[单元][输入脚][输出][升/降]，ns
    vector<vector<double>> del(cells.size());
    for (size_t c = 0; c < cells.size(); c++) if (cells[c].alive) {
        const Type &t = types[cells[c].type]; del[c].assign(t.nin * t.nout * 2, 0.0);
        for (const Arc &a : t.arcs) { int s = cells[c].in[a.in]; if (s < 0) continue; for (int e = 0; e < 2; e++) if (a.d[e] >= 0) {
            double sl = 0; for (int q = 0; q < 2; q++) if (!((a.sense == 0 && q != e) || (a.sense == 1 && q == e))) sl = max(sl, nets[s].slew[q]);
            double &d = del[c][(a.in * t.nout + a.out) * 2 + e]; d = max(d, look(tabs[a.d[e]], sl, nets[cells[c].out[a.out]].cap)); } }
    }
    vector<char> val(nets.size(), 0), goal(nets.size(), 0); vector<long long> pend(nets.size(), 0), tog(nets.size(), 0); vector<double> since(nets.size(), 0), high(nets.size(), 0);
    auto out = [&](int c, int k) { unsigned v = 0; const Type &t = types[cells[c].type]; for (int i = 0; i < t.nin; i++) { int s = cells[c].in[i]; v |= unsigned(s >= 0 ? val[s] : 0) << i; } return char(table[cells[c].type][k] >> v & 1); };
    // 先让电路按第一组输入定下来，不计数
    for (int i = 0; i < nin; i++) val[pin[i]] = vec[0][i] == '1';
    for (bool again = true; again;) { again = false; for (size_t c = 0; c < cells.size(); c++) if (cells[c].alive) for (int k = 0; k < types[cells[c].type].nout; k++) { char v = out(int(c), k); if (val[cells[c].out[k]] != v) val[cells[c].out[k]] = v, again = true; } }
    goal = val;
    priority_queue<Ev> q; long long id = 0, eaten = 0; double t = 0;
    auto flip = [&](int n, double at) {
        if (val[n]) high[n] += at - since[n]; since[n] = at; val[n] ^= 1; tog[n]++;
        for (const Pin &p : nets[n].sinks) if (p.cell >= 0) { const Type &ty = types[cells[p.cell].type];
            for (int k = 0; k < ty.nout; k++) { int o = cells[p.cell].out[k]; char v = out(p.cell, k); if (v == goal[o]) continue;
                goal[o] = v; if (v == val[o]) { pend[o] = 0; eaten++; continue; }      // 还没翻就变回去了
                pend[o] = ++id; q.push({at + del[p.cell][(p.pin * ty.nout + k) * 2 + (v ? 0 : 1)], o, id}); } }
    };
    vector<pair<double, int>> order(nin); for (int i = 0; i < nin; i++) order[i] = {off[i], i}; sort(order.begin(), order.end());
    double settleMax = 0; long long wrong = 0; vector<char> last = val; vector<long long> still(nets.size(), 0);
    for (int c = 1; c < ncyc; c++) {
        double base = c * period; size_t k = 0;
        while (true) {
            while (k < order.size() && vec[c][order[k].second] == vec[c - 1][order[k].second]) k++;
            double next = k < order.size() ? base + order[k].first : 1e18;
            if (q.empty() && next > 1e17) break;
            if (!q.empty() && q.top().t <= next) { Ev e = q.top(); q.pop(); if (pend[e.net] != e.id) continue; pend[e.net] = 0; t = e.t; flip(e.net, t); }
            else { t = next; int n = pin[order[k].second]; goal[n] ^= 1; k++; flip(n, t); }
        }
        settleMax = max(settleMax, t - base);
        for (size_t n = 0; n < nets.size(); n++) still[n] += val[n] != last[n], last[n] = val[n];
        for (size_t x = 0; x < cells.size(); x++) if (cells[x].alive) for (int k2 = 0; k2 < types[cells[x].type].nout; k2++) wrong += out(int(x), k2) != val[cells[x].out[k2]];
    }
    double end = ncyc * period;
    for (size_t n = 0; n < nets.size(); n++) if (val[n]) high[n] += end - since[n];
    printf("sum %.3f %.3f %lld %lld\n", end, settleMax, eaten, wrong);
    for (int n = 0; n < nN; n++) printf("%d %lld %.4f %lld\n", n, tog[n], high[n], still[n]);
}
