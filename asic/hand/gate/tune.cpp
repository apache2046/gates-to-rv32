// 给一份门级网表调大小号：在给定的几个目标延迟下，各找一个尽量小的版本。
//
// 做法是模拟退火。每一步随便挑一个小改动（core.hpp 的 tryMove）：某个单元换大一号或小一号，两只等价的输入脚对调，插一个缓冲器、拆一个缓冲器、
// 把一个负载换到另一个缓冲器后面。改完立刻重算受影响的那一片的时序，变好就留下，变坏就按温度给的机会留下，否则退回去。
// 逻辑功能从头到尾没有动过。输入输出都是文本，由 tune.py 写和读。
#include "core.hpp"

struct Point { double delay = 1e9, area = 1e9; vector<Cell> cells; vector<int> ports; };

int main() {
    double moves, t0, t1; int laps, bufs, ntar;
    readLibrary(); readNetlist();
    cin >> moves >> t0 >> t1 >> laps >> bufs >> ntar;
    vector<double> target(ntar); for (auto &t : target) cin >> t;         // 从松到紧
    settle(); measure(0);
    printf("start %.6f %.4f\n", worst, area);

    vector<Point> best(ntar);
    auto keepBest = [&]() { for (int i = 0; i < ntar; i++) if (over <= 1e-9 && worst <= target[i] && area < best[i].area - 1e-6) { best[i].delay = worst; best[i].area = area; best[i].cells = cells; best[i].ports = ports; } };
    keepBest();
    long long total = (long long)moves, taken = 0; double scale = area / 2000;
    vector<int> order; for (int l = 0; l < laps; l++) { if (l % 2 == 0) for (int i = 0; i < ntar; i++) order.push_back(i); else for (int i = ntar - 2; i > 0; i--) order.push_back(i); }
    for (size_t leg = 0; leg < order.size(); leg++) {
        double T = target[order[leg]], hot = leg == 0 ? 2 * t0 : t0;
        long long n = total / (long long)order.size();
        measure(T);
        for (long long m = 0; m < n; m++) {
            double f = double(m) / n;
            if (tryMove(T, scale * (700 + 6000 * f * f), hot * pow(t1 / hot, f), bufs) > 0) { taken++; keepBest(); }
            if ((m & 0xFFFFF) == 0xFFFFF) refresh(T);
        }
    }
    for (int i = 0; i < ntar; i++) {
        const Point &p = best[i];
        if (p.cells.empty()) { printf("point %.6f none\n", target[i]); continue; }
        int n = 0; for (auto &c : p.cells) n += c.alive;
        printf("point %.6f %.6f %.4f %d\n", target[i], p.delay, p.area, n);
        for (size_t c = 0; c < p.cells.size(); c++) if (p.cells[c].alive) {
            printf("%zu %d", c, p.cells[c].type);
            for (int k = 0; k < types[p.cells[c].type].nin; k++) printf(" %d", p.cells[c].in[k]);
            for (int k = 0; k < types[p.cells[c].type].nout; k++) printf(" %d", p.cells[c].out[k]);
            puts("");
        }
        printf("ports"); for (int q : p.ports) printf(" %d", q); puts("");
    }
    fprintf(stderr, "%lld 步，留下 %lld 步\n", total, taken);
}
