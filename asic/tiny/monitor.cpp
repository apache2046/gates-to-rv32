// 一台假的显示器：接在仿真里的芯片上，只看引脚（Tiny VGA Pmod 的接法），靠同步信号找到每一行、每一幅的开头。
// tools/gds_vga.py 编译并运行它：monitor 输入脚 跳过几幅 收几幅 每隔几幅收一幅 输出文件
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include "Vtop.h"
#include "verilated.h"

static const int W = 640, H = 480;
static const long LIMIT = 4L * 800 * 525;               // 等同步信号最多等四幅画的时间

int main(int argc, char **argv) {
    if (argc < 6) return 2;
    const int ui = strtol(argv[1], nullptr, 16), skip = atoi(argv[2]), want = atoi(argv[3]), every = atoi(argv[4]);
    FILE *out = fopen(argv[5], "wb");
    if (!out) return 2;

    auto ctx = std::make_unique<VerilatedContext>();
    auto t = std::make_unique<Vtop>(ctx.get());
    auto tick = [&] { t->clk = 0; t->eval(); t->clk = 1; t->eval(); };
    t->ena = 1, t->uio_in = 0, t->ui_in = ui, t->rst_n = 0;
    for (int i = 0; i < 5; i++) tick();
    t->rst_n = 1;

    static uint8_t screen[H][W];
    bool hs = true, vs = true;                          // 上一个周期的同步信号，低有效
    long col = -100000, line = -100000;                 // 现在在画面的第几点、第几行；负数是画面外面
    long now = 0, h_at = 0, v_at = 0, quiet = 0;        // 时刻，用来量同步信号的间隔
    long h_len = 0, h_low = 0, v_len = 0, v_low = 0;    // 一行、行同步、一幅、场同步各多少个周期
    int seen = -1, saved = 0;                           // 第几幅；第一个场同步以前的不算

    while (saved < want) {
        tick();
        now++, col++;
        const int p = t->uo_out;
        const bool h = p >> 7 & 1, v = p >> 3 & 1;
        if (hs && !h) {                                 // 行同步开始：再过 96 + 48 个周期就是下一行的第 0 点
            h_len = now - h_at, h_at = now, col = -144, line++, quiet = 0;
        }
        if (!hs && h) h_low = now - h_at;
        if (vs && !v) {                                 // 场同步开始：再过 35 次行同步就是第 0 行
            if (seen >= 0) v_len = now - v_at;
            if (seen >= skip && (seen - skip) % every == 0) {
                fwrite(screen, 1, sizeof screen, out);
                saved++;
            }
            v_at = now, line = -36, seen++;
        }
        if (!vs && v) v_low = now - v_at;
        if (col >= 0 && col < W && line >= 0 && line < H)
            screen[line][col] = (p & 1) << 5 | (p >> 4 & 1) << 4 | (p >> 1 & 1) << 3 | (p >> 5 & 1) << 2 | (p >> 2 & 1) << 1 | (p >> 6 & 1);
        hs = h, vs = v;
        if (++quiet > LIMIT || (seen < 0 && now > LIMIT)) {
            printf("没有信号：%ld 个周期里没有等到%s同步\n", now, quiet > LIMIT ? "行" : "场");
            return 1;
        }
    }
    fclose(out);
    printf("%ld %ld %ld %ld\n", h_len, h_low, v_len, v_low);
    return 0;
}
