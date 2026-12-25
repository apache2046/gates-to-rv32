// sweep.cpp —— 边在指令集模拟器上运行程序，边同时模拟几十种形状的 cache，最后各报一个 miss 数。
//
//   sweep [--linux] [--isa 名字] [--max N] 程序.elf|linux.bin
//   sweep --who 64K,16,4 [--top N] …      改为报告：这种形状的 D-cache 里，哪几条指令 miss 最多
//
// 和 cachesim.py 是同一个算法（组相联，LRU，写分配），只是用 C++ 写，快上百倍，跑得动启动 Linux 的几千万条指令。
// 小程序上两边的数必须完全相同：make compare 会核对。
// --linux：程序是 tools/setup_linux.py --flat 拼出来的内核镜像，跑到串口打出 “login:” 为止。
// 其余程序只统计 rt_start 和 rt_stop 之间的一段，和 trace.cpp 相同。
//
// 输出一行一种形状：  i|d  容量  行长  路数  访问次数  miss 次数
// 最后几行：  i|d  first  行长  第一次碰到的行数（再大的 cache 也躲不掉的 miss）
#include "rv32.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <memory>

namespace {
constexpr uint32_t START = 0x00102013, STOP = 0x00202013;

[[noreturn]] void die(const std::string& why) {
    std::fprintf(stderr, "sweep：%s\n", why.c_str());
    std::exit(2);
}

// 一种形状的 cache。每组的 tag 按“最近用过”排好，第 0 个是最久没用的
struct Cache {
    uint32_t size, line, ways, sets;
    uint64_t accesses = 0, misses = 0;
    std::vector<uint32_t> tags;                                  // sets × ways，没用到的位置是 EMPTY
    static constexpr uint32_t EMPTY = 0xffffffff;
    Cache(uint32_t size, uint32_t line, uint32_t ways)
        : size(size), line(line), ways(ways), sets(size / line / ways), tags(size_t(sets) * ways, EMPTY) {}
    bool access(uint32_t addr) {                                 // 返回 miss 了没有
        accesses++;
        const uint32_t block = addr / line, set = block % sets, tag = block / sets;
        uint32_t* const s = &tags[size_t(set) * ways];
        uint32_t w = ways - 1;
        while (w > 0 && s[w] != tag) w--;                        // 从最近用过的往回找
        const bool miss = s[w] != tag;
        if (miss) {                                              // 没有：换掉第 0 个
            misses++;
            w = 0;
        }
        for (; w + 1 < ways; w++) s[w] = s[w + 1];               // 它后面的往前挪，它排到最后
        s[ways - 1] = tag;
        return miss;
    }
};

// 一条访存指令执行了几次、miss 了几次
struct Site { uint64_t count = 0, misses = 0; uint32_t insn = 0; };

uint32_t number(const std::string& text) {                       // 十进制，末尾可以带 K
    char* end = nullptr;
    const uint32_t v = uint32_t(std::strtoul(text.c_str(), &end, 0));
    return *end == 'K' ? v << 10 : v;
}

// 一种行长下，哪些行已经碰过
struct Seen {
    uint32_t line;
    uint64_t first = 0;
    std::vector<bool> blocks;
    Seen(uint32_t line, uint32_t ram) : line(line), blocks(ram / line) {}
    void access(uint32_t offset) {
        std::vector<bool>::reference b = blocks[offset / line];
        first += !b;
        b = true;
    }
};

std::vector<Cache> shapes() {
    std::vector<Cache> all;
    for (const uint32_t ways : {1u, 2u, 4u})
        for (uint32_t size = 1024; size <= 65536; size *= 2) all.emplace_back(size, 16, ways);
    for (uint32_t line = 8; line <= 128; line *= 2) all.emplace_back(8192, line, 2);
    // 每行 64 字节：和公开发表的数字对照用
    for (const uint32_t size : {4096u, 32768u}) for (const uint32_t ways : {1u, 2u, 4u}) all.emplace_back(size, 64, ways);
    return all;
}
}  // namespace

int main(int argc, char** argv) {
    Config cfg = Config::platform();
    std::string program;
    bool linux_image = false;
    uint64_t max = ~0ull;
    size_t top = 8;
    std::unique_ptr<Cache> who;
    for (int i = 1; i < argc; i++) {
        const std::string opt = argv[i];
        const auto arg = [&]() -> std::string { if (++i >= argc) die(opt + " 后面缺一个参数"); return argv[i]; };
        if (opt == "--linux") linux_image = true;
        else if (opt == "--max") max = std::strtoull(arg().c_str(), nullptr, 0);
        else if (opt == "--who") {
            const std::string s = arg();
            const size_t a = s.find(','), b = s.rfind(',');
            if (a == b) die("--who 要三个数：容量,行长,路数，例如 64K,16,4");
            who = std::make_unique<Cache>(number(s), number(s.substr(a + 1)), number(s.substr(b + 1)));
        } else if (opt == "--top") top = number(arg());
        else if (opt == "--isa") { if (!cfg.set_isa(arg())) die(std::string("看不懂的指令集名字：") + argv[i]); }
        else program = opt;
    }
    if (program.empty()) die("用法：sweep [--linux] [--isa 名字] [--max N] 程序");
    cfg.ram_size = linux_image ? 64 << 20 : 4 << 20;
    if (linux_image) cfg.reset_pc = 0x80400000;

    Bus bus(cfg);
    Hart hart(cfg, bus);
    std::string error;
    uint32_t entry = cfg.reset_pc;
    if (!bus.load_file(program, cfg.ram_base, entry, error)) die(error);
    hart.pc = linux_image ? cfg.reset_pc : entry;

    std::vector<Cache> icaches = shapes(), dcaches = shapes();
    std::vector<Seen> iseen, dseen;
    for (uint32_t line = 8; line <= 128; line *= 2) iseen.emplace_back(line, cfg.ram_size), dseen.emplace_back(line, cfg.ram_size);
    bool recording = linux_image;
    uint64_t instructions = 0;
    std::string seen;
    std::map<uint32_t, Site> sites;
    while (!bus.finished && !hart.halted && hart.count < max) {
        const Retire& r = hart.step();
        if (recording) {
            instructions++;
            if (who) {
                if ((r.mem_rmask | r.mem_wmask) && r.mem_addr >> 31) {
                    Site& s = sites[r.pc];
                    s.count++, s.misses += who->access(r.mem_addr), s.insn = r.insn;
                }
            } else if (r.pc >> 31) {
                for (Cache& c : icaches) c.access(r.pc);
                for (Seen& s : iseen) s.access(r.pc - cfg.ram_base);
            }
            if (!who && (r.mem_rmask | r.mem_wmask) && r.mem_addr >> 31) {
                for (Cache& c : dcaches) c.access(r.mem_addr);
                for (Seen& s : dseen) s.access(r.mem_addr - cfg.ram_base);
            }
        }
        if (!linux_image) {
            if (r.insn == START) recording = true;
            if (r.insn == STOP) recording = false;
            continue;
        }
        if (hart.waiting && !(bus.mip & hart.mie)) {             // 内核停在 wfi 里等定时器：把时间拨过去
            if (!(hart.mie & MIP_TIMER) || bus.mtimecmp == ~0ull) die("内核停住了，没有中断会来");
            bus.mtime = std::max(bus.mtime, bus.mtimecmp);
            bus.update_irq();
        }
        if (!bus.uart_tx.empty()) {
            seen += bus.uart_tx;
            bus.uart_tx.clear();
            if (seen.find("login:") != std::string::npos) break;
        }
    }
    if (!hart.error.empty()) die(hart.error);
    if (linux_image && seen.find("login:") == std::string::npos) die("还没有等到 login:，就停了");
    if (!linux_image && bus.exit_code) die("程序自己报告失败，代码 " + std::to_string(bus.exit_code));

    std::printf("指令 %llu\n", (unsigned long long)instructions);
    if (who) {
        std::vector<std::pair<uint32_t, Site>> v(sites.begin(), sites.end());
        std::sort(v.begin(), v.end(), [](auto& a, auto& b) { return a.second.misses > b.second.misses; });
        std::printf("读写 %llu 次，miss %llu 次，来自 %zu 条不同的指令；miss 最多的：\n", (unsigned long long)who->accesses,
                    (unsigned long long)who->misses, sites.size());
        uint64_t sum = 0;
        for (size_t i = 0; i < std::min(top, v.size()); i++) {
            sum += v[i].second.misses;
            std::printf("  %08x  %-26s miss %8llu 次，累计 %5.1f%%\n", v[i].first, disasm(v[i].second.insn, v[i].first).c_str(),
                        (unsigned long long)v[i].second.misses, 100.0 * double(sum) / double(who->misses));
        }
        return 0;
    }
    for (const auto* group : {&icaches, &dcaches})
        for (const Cache& c : *group)
            std::printf("%c %u %u %u %llu %llu\n", group == &icaches ? 'i' : 'd', c.size, c.line, c.ways,
                        (unsigned long long)c.accesses, (unsigned long long)c.misses);
    for (const auto* group : {&iseen, &dseen})
        for (const Seen& s : *group)
            std::printf("%c first %u %llu\n", group == &iseen ? 'i' : 'd', s.line, (unsigned long long)s.first);
    return 0;
}
