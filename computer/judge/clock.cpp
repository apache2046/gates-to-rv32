// clock.cpp —— 照剧本操作（和 make run 一样），另外记下串口上的每一行字是机器里的第几毫秒、第几条指令写出来的。page/record.py 用。
//   clock --flash 文件 --script 文件 [--sd 文件] [--shots 目录] [--log 文件] [--max-ms N] --times 文件
#include <cstdarg>

#include "player.h"

int main(int argc, char** argv) {
    Options o;
    std::string times, sd;
    for (int i = 1; i + 1 < argc; i += 2) {
        const std::string a = argv[i], v = argv[i + 1];
        if (a == "--flash") o.flash.push_back({v, 0});
        else if (a == "--script") o.script = v;
        else if (a == "--sd") o.sd = v;
        else if (a == "--shots") o.shots = v;
        else if (a == "--log") o.log = v;
        else if (a == "--max-ms") o.max_ms = std::atof(v.c_str());
        else if (a == "--times") times = v;
        else { std::fprintf(stderr, "clock：不认识 %s\n", a.c_str()); return 2; }
    }
    int code = 0;
    Player p(o);
    Machine& m = p.m;
    std::ofstream out(times);
    size_t seen = 0, begun = 0;
    double since = 0;
    uint64_t insns = 0;
    const auto close = [&](size_t end) {                       // 一行写完了：毫秒 · 指令数 · 文字
        std::string s = m.serial.got.substr(begun, end - begun);
        while (!s.empty() && (s.back() == '\r' || s.back() == '\n')) s.pop_back();
        out << say("%.3f\t%llu\t", since, (unsigned long long)insns) << s << "\n";
        begun = end;
    };
    try {
        while (!(m.script.done() && m.keyboard.idle())) {
            p.tick();
            if (m.serial.got.size() > seen) {
                if (seen == begun) since = p.now(), insns = m.retired;
                seen++;
                if (m.serial.got[seen - 1] == '\n') close(seen);
            }
            if (m.cycle % 512 == 0 && m.cycle >= m.wake) m.play();
            if (p.now() >= o.max_ms) { code = 3; break; }
        }
    } catch (const Fault& f) {
        std::fprintf(stderr, "FAIL  %.3f 毫秒：%s；剧本在：%s\n", p.now(), f.what.c_str(), m.script.why.c_str());
        code = 1;
    }
    if (seen > begun) close(seen);
    if (!o.log.empty()) std::ofstream(o.log, std::ios::binary) << m.serial.got;
    const double clocks = double(m.cycle) / (CHIP ? 1 : 2);
    std::printf("%s  变体 %c，%.1f 毫秒；处理器 %.0f 个周期，%llu 条指令，CPI %.2f；PSRAM 选中 %.1f%% 的时间\n", code == 0 ? "PASS" : code == 3 ? "停在" : "FAIL", CHIP ? 'C' : 'F',
                p.now(), clocks, (unsigned long long)m.retired, clocks / double(m.retired), 100.0 * double(m.qspi_psram) / double(m.cycle));
    return code;
}
