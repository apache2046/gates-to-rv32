// watch.cpp —— 盯着处理器的旁观者：几件值得注意的事，各在第几个周期发生，记进一个文件。程序不用改，也不会因此变慢。
// 真的芯片上，这件事由追踪单元（trace）或者逻辑分析仪来做。小内核的时间线（kernel/ktool.py）就是用它画的。
//
// 每行是“周期 事件 值”，值是十六进制：
//   1234 irq 7          进了中断的 handler；值是 mcause 的低位
//   1234 trap 8         这条指令引发了异常
//   1234 mret 80001234  从 trap 返回到这个地址
//   1234 wfi 0          做完了一条 wfi，也就是刚刚醒来
//   1234 名字 80001e00  程序往 --word 名字=地址 指定的那个字写了这个数
//   1234 pc 80001234    --pcs 范围里做完的每一条指令
#include <cstdio>

#include "lockstep.h"
#include "model.h"

namespace {
struct Watch : SimModel {
    const char* help() const override {
        return "旁观\n"
               "  --watch 文件     把中断、异常、mret、wfi 和下面两样发生在第几个周期记进文件\n"
               "  --word 名字=地址 程序往这个字写了什么，也记下来（可以给多次）\n"
               "  --pcs N-M        第 N 到第 M 个周期里做完的每条指令，记下它的地址\n";
    }

    bool option(const std::string& name, Args& a) override {
        if (name == "--watch") {
            const std::string path = a.next();
            out = std::fopen(path.c_str(), "w");
            if (!out) die("写不了 " + path);
            return active = true;
        }
        if (name == "--word") {
            const std::string text = a.next();
            const size_t at = text.find('=');
            if (at == std::string::npos) die("写法应当是 --word 名字=地址");
            words.push_back({uint32_t(number(text.substr(at + 1))), text.substr(0, at)});
            return true;
        }
        if (name == "--pcs") {
            const std::string text = a.next();
            const size_t at = text.find('-');
            if (at == std::string::npos) die("写法应当是 --pcs N-M");
            from = number(text.substr(0, at)), to = number(text.substr(at + 1));
            return true;
        }
        return false;
    }

    void before(Vsoc_top& top, uint64_t cycle) override {
        Retire r;
        if (!unpack(top.ret.data(), r)) return;
        const auto note = [&](const char* what, uint32_t value) { std::fprintf(out, "%llu %s %x\n", (unsigned long long)cycle, what, value); };
        if (r.intr) note("irq", (r.trap ? 0 : r.cause) & 31);
        if (cycle >= from && cycle <= to) note("pc", r.pc);
        if (r.trap) return note("trap", r.cause);
        if (r.insn == 0x30200073) note("mret", r.next_pc);
        if (r.insn == 0x10500073) note("wfi", 0);
        if (r.mem_wmask)
            for (const auto& [addr, name] : words)
                if (r.mem_addr == addr) note(name.c_str(), r.mem_wdata);
    }

    bool finish(Vsoc_top&) override { return std::fclose(out) == 0; }

private:
    std::FILE* out = nullptr;
    std::vector<std::pair<uint32_t, std::string>> words;
    uint64_t from = 1, to = 0;
} watch;
}  // namespace
