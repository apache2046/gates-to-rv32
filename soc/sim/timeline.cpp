// timeline.cpp —— 串口上每出现一行文字，就记一笔账：这时是第几个周期、做完了几条指令、周期都花在了哪里。
// 两行之差就是这一段的账。Linux 的启动时间线（linux/）就是这样量出来的，被量的程序不用改。
//
// 文件的每一行：周期、指令、异常、中断、8 种原因、I-cache 访问和 miss、D-cache 访问和 miss、写回，都是从复位起的累计数，
// 用空格分开；一个制表符；然后是这一行文字。记的是它的第一个字符写进串口的时刻。
#include <cstdio>
#include <cstring>

#include "model.h"

namespace {
struct Timeline : SimModel {
    const char* help() const override {
        return "时间线\n"
               "  --timeline 文件  串口输出的每一行：第一个字符是第几个周期、第几条指令写的，周期都花在哪\n"
               "  --until 文字     输出里出现这段文字就停，退出码 3（程序自己没有停机）；没有等到就停了，退出码 1\n";
    }

    bool option(const std::string& name, Args& a) override {
        if (name == "--timeline") {
            const std::string path = a.next();
            out = std::fopen(path.c_str(), "w");
            if (!out) die("写不了 " + path);
        } else if (name == "--until") {
            until = a.next();
        } else {
            return false;
        }
        return active = true;
    }

    void before(Vsoc_top& top, uint64_t cycle) override {
        const uint32_t perf = top.perf;
        now.cycle = cycle;
        if (perf >> 14 & 1) now.why[perf >> 11 & 7]++;
        now.event[0] += perf >> 4 & 1, now.event[1] += perf >> 3 & 1;    // I-cache：访问、miss
        now.event[2] += perf >> 2 & 1, now.event[3] += perf >> 1 & 1;    // D-cache：访问、miss
        now.event[4] += perf & 1;                                        // 写回了一行

        // 退休记录里只取用得着的几个字段，位置见 rv_pkg::retire_t（从最低位往上数）
        const uint32_t* const w = top.ret.data();
        if (!(w[10] >> 25 & 1)) return;
        now.insns++;
        now.irqs += w[1] & 1;
        if (w[1] >> 1 & 1) { now.traps++; return; }
        const uint32_t addr = w[3] >> 10 | w[4] << 22;
        if (!(w[3] >> 2 & 15) || addr >> 3 != 0x10000000 >> 3) return;   // 不是写串口的寄存器
        const uint8_t value = uint8_t(w[1] >> 2);
        if ((addr & 7) == 3) dlab = value >> 7;
        if ((addr & 7) == 0 && !dlab) letter(char(value));
    }

    void after(Vsoc_top&, uint64_t cycle) override {                     // 提示符后面没有换行：半天没有下文，就算一行
        if (!line.empty() && cycle > last + 300000) flush();
        if (found && !stop_requested && cycle > last + 40000) {          // 让串口把最后几个字送完
            std::printf("\n停在“%s”：第 %llu 个周期，%llu 条指令\n", until.c_str(), (unsigned long long)last, (unsigned long long)last_insn);
            stop_requested = true;
        }
    }

    bool finish(Vsoc_top&) override {
        flush();
        const bool missed = !until.empty() && !found;
        if (missed) std::printf("没有等到“%s”\n", until.c_str());
        return (!out || std::fclose(out) == 0) && !missed;
    }

private:
    struct Account { uint64_t cycle = 0, insns = 0, traps = 0, irqs = 0, why[8] = {}, event[5] = {}; };
    Account now, first;                          // 此刻的累计数；这一行第一个字符写出去时的累计数
    std::FILE* out = nullptr;
    std::string line, until, tail;
    uint64_t last = 0, last_insn = 0;
    bool dlab = false, found = false;

    void letter(char c) {
        last = now.cycle, last_insn = now.insns;
        if (!until.empty() && !found) {
            tail += c;
            if (tail.size() > until.size()) tail.erase(0, 1);
            found = tail == until;
        }
        if (c == '\n') return flush();
        if (c == '\r') return;
        if (line.empty()) first = now;
        line += c;
    }
    void flush() {
        if (out && !line.empty()) {
            std::fprintf(out, "%llu %llu %llu %llu", (unsigned long long)first.cycle, (unsigned long long)first.insns, (unsigned long long)first.traps,
                         (unsigned long long)first.irqs);
            for (const uint64_t n : first.why) std::fprintf(out, " %llu", (unsigned long long)n);
            for (const uint64_t n : first.event) std::fprintf(out, " %llu", (unsigned long long)n);
            std::fprintf(out, "\t%s\n", line.c_str());
        }
        line.clear();
    }
} timeline;
}  // namespace
