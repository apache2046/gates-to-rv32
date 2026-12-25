// lab.cpp —— 在指令集模拟器上启动 Linux，边跑边看，也可以故意弄坏一样东西。
// 执行指令的是 iss/ 里的 Hart 和 Bus，这里只管操作串口、记账、剪断中断线、存 checkpoint。
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <map>
#include <memory>
#include <set>

#include "rv32.h"
#include "caches.h"

namespace {
const char* const USAGE = R"(用法：lab [选项] 映像.elf | 映像.bin
  --ram 64M          内存大小             --isa 名字    处理器有哪些扩展（u = 有用户态）
  --script 文件      照剧本操作串口：“< 文字” 等它出现，“> 文字” 敲进去和一个回车
  --load 文件@地址   再往内存里装一个文件，例如换一份设备树
  --max N            最多执行 N 条指令    --until 文字  输出里出现这段文字就停
  --cut 名字         剪断一根中断线：timer、uart 或 soft
  --log 文件         输出的每一行记一条：第几条指令、mtime、文字，用制表符分开
  --first N          打印最先发生的 N 次异常（用户态的 ecall 不算）：哪条指令，为什么
  --count            结束时统计系统调用、trap 和原子指令
  --hot N            花掉指令最多的 N 个函数。内核里没有符号表，只能给地址
  --window N-M       上面两样只统计第 N 到第 M 条指令
  --stale            查一查有没有“改写以后还没有 fence.i 就去执行”的指令
  --cache            顺便模拟各种大小的 cache，结束时打印 miss 率
  --at N             执行到第 N 条就停
  --save 文件        停下时把整台机器存成 checkpoint。有的时刻存不了，会再往前走几条，到能存的地方才停
  --quiet            不把串口的输出打印到屏幕
退出码  0 正常关机、停在了要停的地方；3 没有等到（到了 --max，或者停在 wfi 再也等不到中断）；4 --stale 查出了问题
)";

[[noreturn]] void die(const std::string& why) {
    std::fprintf(stderr, "lab：%s\n", why.c_str());
    std::exit(2);
}

uint64_t number(const std::string& text) {
    char* end = nullptr;
    const uint64_t v = std::strtoull(text.c_str(), &end, 0);
    const int shift = *end == 'K' ? 10 : *end == 'M' ? 20 : 0;
    if (end == text.c_str() || end[shift ? 1 : 0]) die("看不懂的数：" + text);
    return v << shift;
}

// ── 串口的另一头 ──
struct Terminal {
    std::deque<std::pair<char, std::string>> script;
    std::string seen, line, until;               // 剧本还没有用掉的输出；正在收的这一行
    FILE* log = nullptr;
    bool quiet = false, found = false;

    void open(const std::string& path) {
        std::ifstream f(path);
        if (!f) die("打不开 " + path);
        for (std::string s; std::getline(f, s);)
            if (s.size() > 1 && (s[0] == '<' || s[0] == '>')) script.push_back({s[0], s.substr(2)});
    }
    void type(Bus& bus, const std::string& text) {
        bus.uart_rx.insert(bus.uart_rx.end(), text.begin(), text.end());
        bus.update_irq();
    }
    void receive(Bus& bus, uint64_t count) {     // 芯片发出了几个字符
        for (const char c : bus.uart_tx) {
            if (!quiet) std::putchar(c);
            if (!until.empty()) {
                seen_until += c;
                if (seen_until.size() > until.size()) seen_until.erase(0, 1);
                found |= script.empty() && seen_until == until;
            }
            if (c == '\n') flush(bus, count);
            else if (c != '\r') line += c;
        }
        if (!script.empty()) seen += bus.uart_tx;
        bus.uart_tx.clear();
        for (; !script.empty(); script.pop_front()) {
            const auto& [kind, text] = script.front();
            const size_t at = kind == '<' ? seen.find(text) : 0;
            if (at == std::string::npos) break;
            if (kind == '<') seen.erase(0, at + text.size()), flush(bus, count);
            else type(bus, text + "\n");
        }
    }
    void flush(Bus& bus, uint64_t count) {
        if (log && !line.empty())
            std::fprintf(log, "%llu\t%llu\t%s\n", (unsigned long long)count, (unsigned long long)bus.mtime, line.c_str());
        line.clear();
    }

private:
    std::string seen_until;
};

// ── 系统调用的名字：编号来自内核的 include/uapi/asm-generic/unistd.h，只列这个系统会用到的 ──
const std::map<uint32_t, const char*> SYSCALL = {
    {17, "getcwd"}, {23, "dup"}, {24, "dup3"}, {25, "fcntl64"}, {29, "ioctl"}, {33, "mknodat"}, {34, "mkdirat"}, {35, "unlinkat"}, {36, "symlinkat"},
    {37, "linkat"}, {38, "renameat"}, {39, "umount2"}, {40, "mount"}, {43, "statfs64"}, {46, "ftruncate64"}, {48, "faccessat"}, {49, "chdir"},
    {50, "fchdir"}, {52, "fchmod"}, {53, "fchmodat"}, {54, "fchownat"}, {55, "fchown"}, {56, "openat"}, {57, "close"}, {59, "pipe2"},
    {61, "getdents64"}, {62, "llseek"}, {63, "read"}, {64, "write"}, {65, "readv"}, {66, "writev"}, {71, "sendfile64"}, {72, "pselect6"},
    {73, "ppoll"}, {78, "readlinkat"}, {79, "fstatat64"}, {80, "fstat64"}, {81, "sync"}, {82, "fsync"}, {88, "utimensat"}, {93, "exit"},
    {94, "exit_group"}, {96, "set_tid_address"}, {98, "futex"}, {99, "set_robust_list"}, {101, "nanosleep"}, {103, "setitimer"},
    {113, "clock_gettime"}, {115, "clock_nanosleep"}, {116, "syslog"}, {122, "sched_setaffinity"}, {124, "sched_yield"}, {129, "kill"},
    {130, "tkill"}, {133, "rt_sigsuspend"}, {134, "rt_sigaction"}, {135, "rt_sigprocmask"}, {137, "rt_sigtimedwait"}, {139, "rt_sigreturn"},
    {142, "reboot"}, {143, "setregid"}, {144, "setgid"}, {145, "setreuid"}, {146, "setuid"}, {147, "setresuid"}, {149, "setresgid"}, {153, "times"},
    {154, "setpgid"}, {155, "getpgid"}, {156, "getsid"}, {157, "setsid"}, {158, "getgroups"}, {159, "setgroups"}, {160, "uname"},
    {161, "sethostname"}, {163, "getrlimit"}, {165, "getrusage"}, {166, "umask"}, {167, "prctl"}, {169, "gettimeofday"}, {170, "settimeofday"},
    {172, "getpid"}, {173, "getppid"}, {174, "getuid"}, {175, "geteuid"}, {176, "getgid"}, {177, "getegid"}, {178, "gettid"}, {179, "sysinfo"},
    {198, "socket"}, {214, "brk"}, {215, "munmap"}, {216, "mremap"}, {220, "clone"}, {221, "execve"}, {222, "mmap2"}, {226, "mprotect"},
    {260, "wait4"}, {261, "prlimit64"}, {278, "getrandom"}, {291, "statx"}};

// ── 记账 ──
struct Counts {
    std::map<uint32_t, uint64_t> calls;          // 系统调用的编号 → 次数
    std::map<std::string, uint64_t> traps, atomics;
    std::set<uint32_t> tasks;                    // 用户态程序陷入时 mscratch 里是当前进程的指针：有几个不同的
    uint64_t total = 0, user = 0, fence_i = 0, wfi = 0, sc_failed = 0;

    void add(const Hart& h, const Retire& r, uint32_t priv, uint32_t a7) {
        total++;
        user += priv == PRIV_U;
        if (r.intr && !r.trap) traps[cause_name(r.cause)]++;
        if (r.trap) {
            traps[cause_name(r.cause)]++;
            if (r.cause == EXC_ECALL_U) calls[a7]++, tasks.insert(h.mscratch);
        } else if ((r.insn & 0x7f) == OP_AMO) {
            atomics[insn_name(r.insn)]++;
            sc_failed += r.insn >> 27 == 3 && r.rd_data;
        }
        fence_i += (r.insn & 0x707f) == 0x100f;
        wfi += r.insn == 0x10500073;
    }
    static void table(const char* title, std::vector<std::pair<std::string, uint64_t>> rows) {
        std::stable_sort(rows.begin(), rows.end(), [](auto& a, auto& b) { return a.second > b.second; });
        std::printf("%s\n", title);
        for (const auto& [name, n] : rows) std::printf("%10llu  %s\n", (unsigned long long)n, name.c_str());
    }
    void report() const {
        std::printf("── 统计 ──\n%llu 条指令，其中用户态 %.2f%%；fence.i %llu 次，wfi %llu 次；有 %zu 个进程用过系统调用\n",
                    (unsigned long long)total, 100.0 * double(user) / double(total), (unsigned long long)fence_i, (unsigned long long)wfi, tasks.size());
        table("trap", {traps.begin(), traps.end()});
        std::vector<std::pair<std::string, uint64_t>> rows;
        uint64_t all = 0;
        for (const auto& [n, k] : calls) {
            const auto it = SYSCALL.find(n);
            rows.push_back({it == SYSCALL.end() ? "编号 " + std::to_string(n) : std::string(it->second) + "（" + std::to_string(n) + "）", k});
            all += k;
        }
        std::printf("系统调用：%zu 种，%llu 次\n", rows.size(), (unsigned long long)all);
        table("", rows);
        table("原子指令", {atomics.begin(), atomics.end()});
        std::printf("%10llu  其中 sc.w 失败\n", (unsigned long long)sc_failed);
    }
};

// ── 函数：jal ra / jalr ra 的落点就是一个函数的入口；一条指令算在它前面最近的那个入口头上 ──
// 下面几个的名字，是把反汇编和 6.1.14 的源代码逐条对照认出来的（arch/riscv/lib、arch/riscv/kernel/entry.S、lib/crypto/blake2s-generic.c）
const std::map<uint32_t, const char*> KNOWN = {
    {0x8016d55c, "memcpy"}, {0x8016d83c, "memset"}, {0x800e70c4, "blake2s_compress：搅拌随机数"}, {0x80001cbc, "handle_exception：trap 的入口"}};
struct Hot {
    uint32_t base;
    std::vector<uint32_t> count;                 // 每个字被执行了几次
    std::set<uint32_t> entry;
    explicit Hot(const Config& c) : base(c.ram_base), count(c.ram_size / 4) {}
    void add(const Retire& r, bool inside) {
        count[(r.pc - base) >> 2] += inside;
        const uint32_t op = r.insn & 0x7f;
        if ((op == OP_JAL || op == OP_JALR) && r.rd == 1 && !r.trap) entry.insert(r.next_pc);
        if (r.trap || r.intr) entry.insert(r.trap ? r.next_pc : r.pc);
    }
    void report(size_t n, uint64_t total) const {
        std::map<uint32_t, uint64_t> sum;
        uint32_t owner = base;
        for (uint32_t i = 0; i < count.size(); i++) {
            if (entry.count(base + 4 * i)) owner = base + 4 * i;
            if (count[i]) sum[owner] += count[i];
        }
        std::vector<std::pair<uint64_t, uint32_t>> rows;
        for (const auto& [at, k] : sum) rows.push_back({k, at});
        std::sort(rows.rbegin(), rows.rend());
        std::printf("执行过 %zu 个函数，花掉指令最多的 %zu 个：\n", rows.size(), std::min(n, rows.size()));
        for (size_t i = 0; i < std::min(n, rows.size()); i++)
            std::printf("%10llu  %5.1f%%  0x%08x  %s\n", (unsigned long long)rows[i].first, 100.0 * double(rows[i].first) / double(total), rows[i].second,
                        KNOWN.count(rows[i].second) ? KNOWN.at(rows[i].second) : "");
    }
};

// ── 改写过的代码：RAM 里每个字，最后是第几条指令写的、那条指令在哪里；最近一次 fence.i 是第几条 ──
struct Stale {
    struct Write { uint32_t count = 0, pc = 0; };
    uint32_t base, sync = 0;
    std::vector<Write> last;
    uint64_t found = 0;
    explicit Stale(const Config& c) : base(c.ram_base), last(c.ram_size / 4 + 1) {}
    void add(const Hart& h, const Retire& r) {
        const uint32_t now = uint32_t(h.count);
        const Write& w = last[(r.pc - base) >> 2];
        if (w.count > sync && !r.trap && ++found <= 8)
            std::printf("\n[stale] 第 %u 条指令执行 0x%08x 处的 %s。这个字是第 %u 条指令（pc = 0x%08x）写的，之后没有 fence.i，最近一次在第 %u 条\n",
                        now, r.pc, disasm(r.insn, r.pc).c_str(), w.count, w.pc, sync);
        if (r.mem_wmask && h.bus.in_ram(r.mem_addr & ~3u, 4)) last[(r.mem_addr - base) >> 2] = {now, r.pc};
        if ((r.insn & 0x707f) == 0x100f) sync = now;
    }
};

// ── checkpoint：resume.S 编译出来的代码放在 0x80388000，它的表放在 0x80388200 ──
const uint32_t RESUME = 0x80388000, STATE = 0x80388200;
const uint8_t RESUME_CODE[] = {
#include "build/resume.inc"
};
static_assert(sizeof RESUME_CODE == STATE - RESUME + 4 * (42 + 3 * 80), "resume.S 和这里说的位置对不上");

struct Snapshot {
    uint8_t uart_reg[8] = {};                    // 程序写给串口的最后一个值；0、1 号在 DLAB = 1 时是分频系数
    uint8_t divisor[2] = {};
    void watch(const Retire& r) {
        if (!r.mem_wmask || r.mem_addr >> 3 != 0x10000000 >> 3) return;
        const uint32_t reg = r.mem_addr & 7;
        (reg < 2 && (uart_reg[3] & 0x80) ? divisor : uart_reg)[reg] = uint8_t(r.mem_wdata);
    }
    // 只有这样的时刻才能原样恢复：上一次改 mstatus 的是 mret（MPIE = 1，MPP = U），而且没有一件事正做到一半
    static bool possible(const Hart& h) {
        const uint32_t s = h.mstatus;
        return (s & (MSTATUS_MPIE | MSTATUS_MPP | MSTATUS_MPRV | MSTATUS_TW)) == MSTATUS_MPIE && h.bus.uart_rx.empty() && h.bus.uart_tx.empty()
               && !(h.bus.mip & h.mie);
    }
    void save(Bus& bus, const Hart& h, const std::string& path) const {
        std::vector<uint8_t> ram(bus.ram.begin(), bus.ram.begin() + bus.cfg.ram_size);
        const auto put = [&](uint32_t at, uint32_t v) { std::memcpy(&ram[at - bus.cfg.ram_base], &v, 4); };
        std::memcpy(&ram[RESUME - bus.cfg.ram_base], RESUME_CODE, sizeof RESUME_CODE);
        std::vector<uint32_t> t(42);
        std::memcpy(&t[0], &ram[0], 8);
        put(bus.cfg.ram_base, 0x000002b7 | RESUME), put(bus.cfg.ram_base + 4, 0x00028067);       // lui t0, …；jr t0
        // mret 会做：MIE = MPIE，特权级 = MPP，MPIE = 1，MPP = U
        t[2] = (h.mstatus & MSTATUS_MIE ? MSTATUS_MPIE : 0) | (h.priv == PRIV_M ? MSTATUS_MPP : 0);
        t[3] = h.pc, t[4] = h.mie, t[5] = h.mtvec, t[6] = h.mscratch, t[7] = h.mcause, t[8] = h.mtval, t[9] = h.mcounteren;
        for (int i = 1; i < 32; i++) t[10 + i] = h.x[i];
        const auto dev = [&](uint32_t addr, uint32_t v, uint32_t size) { t.insert(t.end(), {addr, v, size}), t[10]++; };
        const Device& plic = *bus.device(0x0c000000);
        for (uint32_t i = 1; i < 32; i++) dev(0x0c000000 + 4 * i, bus.read(plic, 0x0c000000 + 4 * i), 4);
        dev(0x0c002000, bus.read(plic, 0x0c002000), 4), dev(0x0c200000, bus.read(plic, 0x0c200000), 4);
        const uint32_t uart = 0x10000000;
        dev(uart + 3, 0x80, 1), dev(uart, divisor[0], 1), dev(uart + 1, divisor[1], 1), dev(uart + 3, uart_reg[3] & 0x7f, 1);
        dev(uart + 2, uart_reg[2], 1), dev(uart + 4, uart_reg[4], 1), dev(uart + 1, uart_reg[1], 1);
        dev(0x02004004, uint32_t(bus.mtimecmp >> 32), 4), dev(0x02004000, uint32_t(bus.mtimecmp), 4);
        dev(0x0200bffc, uint32_t(bus.mtime >> 32), 4), dev(0x0200bff8, uint32_t(bus.mtime), 4);
        for (size_t i = 0; i < t.size(); i++) put(STATE + uint32_t(4 * i), t[i]);
        std::ofstream(path, std::ios::binary).write(reinterpret_cast<const char*>(ram.data()), std::streamsize(ram.size()));
    }
};
}  // namespace

int main(int argc, char** argv) {
    Config cfg = Config::platform();
    std::string image, save, log, error;
    uint64_t max = 400'000'000, at = 0, from = 0, to = ~0ull;
    uint32_t cut = 0, hot_n = 0, first = 0;
    std::vector<std::string> loads;
    bool count = false, stale = false, cache = false;
    Terminal term;
    for (int i = 1; i < argc; i++) {
        const std::string opt = argv[i];
        const auto arg = [&]() -> std::string { if (++i >= argc) die(opt + " 后面缺一个参数"); return argv[i]; };
        if (opt == "--ram") cfg.ram_size = uint32_t(number(arg()));
        else if (opt == "--isa") { if (!cfg.set_isa(arg())) die(std::string("看不懂的指令集名字：") + argv[i]); }
        else if (opt == "--load") loads.push_back(arg());
        else if (opt == "--first") first = uint32_t(number(arg()));
        else if (opt == "--script") term.open(arg());
        else if (opt == "--max") max = number(arg());
        else if (opt == "--until") term.until = arg();
        else if (opt == "--at") at = number(arg());
        else if (opt == "--cut") {
            const std::string s = arg();
            cut = s == "timer" ? MIP_TIMER : s == "uart" ? MIP_EXT : s == "soft" ? MIP_SOFT : 0;
            if (!cut) die("--cut 只认识 timer、uart、soft");
        } else if (opt == "--log") log = arg();
        else if (opt == "--count") count = true;
        else if (opt == "--hot") hot_n = uint32_t(number(arg()));
        else if (opt == "--window") {
            const std::string s = arg();
            const size_t dash = s.find('-');
            if (dash == std::string::npos) die("写法应当是 --window N-M");
            from = number(s.substr(0, dash)), to = number(s.substr(dash + 1));
        }
        else if (opt == "--stale") stale = true;
        else if (opt == "--cache") cache = true;
        else if (opt == "--save") save = arg();
        else if (opt == "--quiet") term.quiet = true;
        else if (opt == "--help" || opt == "-h") return std::fputs(USAGE, stdout), 0;
        else if (opt[0] == '-') die("不认识的选项 " + opt + "（--help 看用法）");
        else image = opt;
    }
    if (image.empty()) return std::fputs(USAGE, stderr), 2;

    Bus bus(cfg);
    Hart hart(cfg, bus);
    if (!bus.load_file(image, cfg.ram_base, hart.pc, error)) die(error);
    for (const std::string& item : loads) {
        const size_t where = item.rfind('@');
        uint32_t ignored;
        if (where == std::string::npos) die("写法应当是 --load 文件@地址");
        if (!bus.load_file(item.substr(0, where), uint32_t(number(item.substr(where + 1))), ignored, error)) die(error);
    }
    if (!log.empty() && !(term.log = std::fopen(log.c_str(), "w"))) die("写不了 " + log);
    Counts counts;
    Snapshot snap;
    std::unique_ptr<Hot> hot(hot_n ? new Hot(cfg) : nullptr);
    std::unique_ptr<Stale> old(stale ? new Stale(cfg) : nullptr);
    std::unique_ptr<Caches> caches(cache ? new Caches : nullptr);

    const char* why = nullptr;                   // 停下来的原因
    bool there = false;
    const std::clock_t t0 = std::clock();
    while (!bus.finished && !why) {
        bus.mip &= ~cut;
        const uint32_t priv = hart.priv, a7 = hart.x[17];
        const Retire& r = hart.step();
        const bool inside = hart.count >= from && hart.count <= to;
        if (count && inside) counts.add(hart, r, priv, a7);
        if (hot) hot->add(r, inside);
        if (old) old->add(hart, r);
        if (caches) caches->add(r);
        snap.watch(r);
        if (!bus.uart_tx.empty()) term.receive(bus, hart.count);
        if (r.trap && first && r.cause != EXC_ECALL_U) {
            std::printf("\n[异常] 第 %llu 条指令，0x%08x 处的 %s：%s，mtval = 0x%08x\n", (unsigned long long)hart.count, r.pc,
                        r.cause == EXC_FETCH_FAULT ? "取指" : disasm(r.insn, r.pc).c_str(), cause_name(r.cause), hart.mtval);
            first--;
        }
        if (r.trap && r.next_pc == r.pc) why = "死循环：handler 的第一条指令自己又引发异常";
        there |= term.found || (at && hart.count >= at);
        if (there && (save.empty() || Snapshot::possible(hart))) break;
        if (hart.count >= max) why = "到了 --max 规定的条数";
        if (!hart.waiting || (bus.mip & ~cut & hart.mie)) continue;
        // 停在 wfi：没有别的事可做，把时间直接拨到下一次定时器中断
        if ((hart.mie & MIP_TIMER & ~cut) && bus.mtimecmp != ~0ull) bus.mtime = std::max(bus.mtime, bus.mtimecmp), bus.update_irq();
        else why = "停在 wfi：没有任何中断会到来";
    }
    const double secs = double(std::clock() - t0) / CLOCKS_PER_SEC;
    term.flush(bus, hart.count);
    if (term.log) std::fclose(term.log);
    std::fflush(stdout);

    if (bus.finished) std::printf("\n关机，退出码 %d", bus.exit_code);
    else if (there) std::printf("\n停在要停的地方");
    else std::printf("\n%s", why);
    std::printf("：执行了 %llu 条指令，pc = 0x%08x，%s 态，mcause = 0x%08x，处理器时间 %.1f 秒\n", (unsigned long long)hart.count, hart.pc,
                hart.priv == PRIV_M ? "M" : "U", hart.mcause, secs);
    if (!term.script.empty()) std::printf("剧本没有做完，停在 %c %s\n", term.script.front().first, term.script.front().second.c_str());
    if (there && !save.empty()) {
        snap.save(bus, hart, save);
        std::printf("checkpoint 存到 %s\n", save.c_str());
    }
    if (count) counts.report();
    if (hot) hot->report(hot_n, std::min(to, hart.count) - from);
    if (caches) caches->report();
    if (old) {
        std::printf(old->found ? "stale：有 %llu 条指令是改写之后没有 fence.i 就执行的\n" : "stale：没有（%llu 条）\n", (unsigned long long)old->found);
        if (old->found) return 4;
    }
    return bus.finished ? std::min(bus.exit_code, 255) : there ? 0 : 3;
}
